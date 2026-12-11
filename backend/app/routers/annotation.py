from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.annotation import (
    AnnotationCreate,
    AnnotationResponse,
)
from app.models.annotation import Annotation
from app.models.document import Document
from app.services.notebook_service import notebook_service
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(
    prefix="/api/notebooks/{notebook_id}/documents/{doc_id}/annotations",
    tags=["annotations"],
)


def _verify_document(db: Session, notebook_id: int, doc_id: int) -> Document:
    """验证文档存在且属于指定笔记本"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    document = db.query(Document).filter(
        Document.id == doc_id,
        Document.notebook_id == notebook_id,
    ).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.post("", response_model=AnnotationResponse, status_code=201, summary="创建批注")
def create_annotation(
    notebook_id: int,
    doc_id: int,
    data: AnnotationCreate,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """为文档创建批注（高亮/笔记）"""
    _verify_document(db, notebook_id, doc_id)

    user_id = user.id
    annotation = Annotation(
        document_id=doc_id,
        user_id=user_id,
        page_number=data.page_number,
        highlighted_text=data.highlighted_text,
        note=data.note,
    )
    db.add(annotation)
    db.commit()
    db.refresh(annotation)
    return annotation


@router.get("", response_model=list[AnnotationResponse], summary="列出批注")
def list_annotations(
    notebook_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
):
    """获取文档的所有批注列表"""
    _verify_document(db, notebook_id, doc_id)

    annotations = (
        db.query(Annotation)
        .filter(Annotation.document_id == doc_id)
        .order_by(Annotation.created_at)
        .all()
    )
    return annotations


@router.delete(
    "/{annotation_id}",
    status_code=204,
    summary="删除批注",
)
def delete_annotation(
    notebook_id: int,
    doc_id: int,
    annotation_id: int,
    db: Session = Depends(get_db),
):
    """删除指定的批注"""
    _verify_document(db, notebook_id, doc_id)

    annotation = (
        db.query(Annotation)
        .filter(Annotation.id == annotation_id, Annotation.document_id == doc_id)
        .first()
    )
    if not annotation:
        raise HTTPException(status_code=404, detail="Annotation not found")

    db.delete(annotation)
    db.commit()
