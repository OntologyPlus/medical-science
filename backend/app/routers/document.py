from typing import Optional
import os

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.audit_context import audit_context_from_request
from app.models.user import User
from app.routers.auth import _get_optional_user
from app.schemas.document import (
    DocumentResponse,
    DocumentUploadResponse,
    DocumentChunkResponse,
)
from app.services.document_service import DocumentService, SourceType
from app.services.notebook_service import notebook_service
from app.services.audit_service import audit_service
from app.services.operation_log_service import operation_log_service
from app.models.notebook import MemberRole

router = APIRouter(prefix="/api/notebooks/{notebook_id}/documents", tags=["documents"])

document_service = DocumentService()


@router.post("", response_model=DocumentUploadResponse, status_code=201, summary="上传文档")
def upload_documents(
    notebook_id: int,
    request: Request,
    files: list[UploadFile] = File(...),
    doc_category: Optional[str] = None,
    db: Session = Depends(get_db),
    user: User | None = Depends(_get_optional_user),
):
    """上传一个或多个文档文件"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    if not files:
        raise HTTPException(status_code=400, detail="No files provided")

    # 上传第一个文件（批量上传场景下逐个处理）
    first_file = files[0]
    file_content = first_file.file.read()

    try:
        document = document_service.upload_document(
            db,
            notebook_id=notebook_id,
            filename=first_file.filename or "unknown",
            file_content=file_content,
            source_type=SourceType.internal,
            doc_category=doc_category,
        )
        ctx = audit_context_from_request(request, user)
        user_id = ctx.user_id or 2
        audit_service.log_action(db, user_id=user_id, notebook_id=notebook_id,
                                 action="upload", resource_type="document",
                                 resource_id=document.id, ip_address=ctx.ip_address)
        operation_log_service.log_simple(
            db, ctx, "UPLOAD", resource_type="document", resource_id=document.id,
            notebook_id=notebook_id, change_summary=f"Uploaded {document.filename}",
        )
        db.commit()
        return DocumentUploadResponse(
            document_id=document.id,
            filename=document.filename,
            status="completed" if document.summary is None or "Processing failed" not in (document.summary or "") else "failed",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.get("", response_model=list[DocumentResponse], summary="列出文档")
def list_documents(
    notebook_id: int,
    doc_category: Optional[str] = None,
    source_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """获取笔记本下的文档列表"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    st = SourceType(source_type) if source_type else None
    documents, _ = document_service.list_documents(
        db, notebook_id=notebook_id, doc_category=doc_category,
        source_type=st, page=page, page_size=page_size,
    )
    return documents


@router.get("/approved-study-docs", summary="定位批准版方案/SAP")
def find_approved_study_docs(
    notebook_id: int,
    kinds: Optional[str] = Query("protocol,sap", description="逗号分隔：protocol,sap"),
    quote: Optional[str] = Query(None, description="可选原文片段，用于定位页码"),
    study_id: Optional[int] = Query(None),
    approved_only: bool = Query(True),
    db: Session = Depends(get_db),
):
    """按分类与批准标记查找当前可用的方案/SAP，并可核对原文定位。"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")
    doc_kinds = [k.strip() for k in (kinds or "").split(",") if k.strip()]
    return document_service.find_approved_study_docs(
        db,
        notebook_id=notebook_id,
        doc_kinds=doc_kinds or None,
        quote=quote,
        study_id=study_id,
        approved_only=approved_only,
    )


@router.get("/{doc_id}", response_model=DocumentResponse, summary="获取文档详情")
def get_document(
    notebook_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
):
    """获取单个文档的详细信息"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    document = document_service.get_document(db, doc_id)
    if not document or document.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.get("/{doc_id}/content",
    response_model=list[DocumentChunkResponse],
    summary="获取文档内容分块",
)
def get_document_content(
    notebook_id: int,
    doc_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """获取文档的分块内容（从 ES 检索）"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    document = document_service.get_document(db, doc_id)
    if not document or document.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Document not found")

    chunks = document_service.get_chunks(doc_id, page=page, page_size=page_size)
    return [
        DocumentChunkResponse(
            chunk_index=chunk.get("chunk_index", 0),
            page_number=chunk.get("page_number"),
            section_title=chunk.get("section_title"),
            content=chunk.get("content", ""),
        )
        for chunk in chunks
    ]


@router.get("/{doc_id}/file", summary="下载文档文件")
def download_document_file(
    notebook_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
):
    """下载文档的物理文件"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    document = document_service.get_document(db, doc_id)
    if not document or document.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = document.file_path or ""
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")

    return FileResponse(
        path=file_path,
        media_type="application/octet-stream",
        filename=document.filename,
    )


@router.delete("/{doc_id}", status_code=204, summary="删除文档")
def delete_document(
    notebook_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
):
    """删除文档，同时清理 ES 索引和物理文件"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    document = document_service.get_document(db, doc_id)
    if not document or document.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Document not found")

    document_service.delete_document(db, doc_id)
    audit_service.log_action(db, user_id=2, notebook_id=notebook_id,
                             action="delete", resource_type="document",
                             resource_id=doc_id)
