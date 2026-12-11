import os
import logging
import tempfile
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.writing import Protocol, CSR, TFLDocument, DocumentVersion, DocumentType, DocumentStatus, ReviewStatus, TFLType
from app.services.tfl_parser import tfl_parser, map_tfl_to_csr, annotate_csr_with_tfl
from app.schemas.writing import (
    ProtocolOutlineResponse,
    ProtocolOutlineRequest,
    ProtocolGenerateRequest,
    ProtocolResponse,
    ProtocolExportRequest,
    ProtocolDraftBody,
    TFLParseResponse,
    TFLUploadResponse,
    TFLParseRequest,
    CSRGenerateRequest,
    CSRResponse,
    CSRValidateRequest,
    CSRValidateResponse,
    CSRChapterWorkspaceRequest,
    CSRChapterWorkspaceResponse,
    TFLReferenceValidateResponse,
    ECTDGenerateRequest,
    ECTDResponse,
    ConsistencyCheckResult,
    DraftUpdate,
)
from app.services.protocol_writer import protocol_writer
from app.services.security_scope import assert_scope_object, require_scope
from app.services.csr_writer import CSR_CHAPTERS, csr_writer
from app.services.iss_aggregator import iss_tables
from app.services.protocol_framework import protocol_framework, ICH_M11_STRUCTURE
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/writing", tags=["writing"])


@router.get("/templates/virtual", summary="虚拟公司 Word 模板列表")
def list_virtual_company_templates():
    from app.services.virtual_sources import VIRTUAL_TEMPLATE_NOTICE
    return {
        "virtual": True,
        "notice": VIRTUAL_TEMPLATE_NOTICE,
        "items": [
            {"kind": "csr", "name": "CSR（ICH E3）"},
            {"kind": "protocol", "name": "方案（ICH M11）"},
            {"kind": "m25", "name": "M2.5"},
            {"kind": "m273", "name": "M2.7.3"},
            {"kind": "m274", "name": "M2.7.4"},
        ],
    }


@router.get("/templates/virtual/{kind}", summary="下载虚拟公司 Word 模板")
def download_virtual_company_template(kind: str):
    from app.services.virtual_sources import ensure_virtual_word_template
    path = ensure_virtual_word_template(kind)
    return FileResponse(
        path,
        filename=os.path.basename(path),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )

logger = logging.getLogger(__name__)


@router.get("/iss/from-studies", summary="从监察库汇总 ISS 表")
def iss_from_studies(
    disease_area: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    return iss_tables(db, disease_area)


# ──────────────────── Protocol Endpoints ────────────────────


@router.get(
    "/protocol/list",
    summary="获取方案列表",
)
def list_protocols(
    notebook_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """获取方案列表"""
    query = db.query(Protocol)
    if notebook_id:
        query = query.filter(Protocol.notebook_id == notebook_id)
    if status:
        query = query.filter(Protocol.status == status)
    protocols = query.order_by(Protocol.generated_at.desc()).all()
    return [
        {
            "id": p.id,
            "title": p.title,
            "status": p.status.value if p.status else "draft",
            "created_at": p.generated_at.isoformat() if p.generated_at else None,
        }
        for p in protocols
    ]


@router.post(
    "/protocol/generate-outline",
    response_model=ProtocolOutlineResponse,
    summary="生成方案大纲",
)
def generate_protocol_outline(
    data: ProtocolOutlineRequest,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """基于研究概要生成 ICH M11 结构大纲"""
    user_id = user.id
    try:
        outline = protocol_writer.generate_outline(data.synopsis_text)
        return ProtocolOutlineResponse(chapters=outline)
    except Exception as e:
        logger.error(f"Failed to generate protocol outline: {e}")
        raise HTTPException(status_code=500, detail=f"生成方案大纲失败: {str(e)}")


@router.post(
    "/protocol/generate",
    response_model=ProtocolResponse,
    summary="生成完整方案",
)
def generate_protocol(
    data: ProtocolGenerateRequest,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """生成完整的临床试验方案"""
    user_id = user.id
    try:
        result = protocol_writer.generate_protocol(
            db=db,
            notebook_id=data.notebook_id,
            synopsis_text=data.synopsis_text,
            ib_text=data.ib_text,
        )
        protocol = Protocol(
            notebook_id=data.notebook_id,
            title=data.synopsis_text.strip().splitlines()[0][:160],
            synopsis=data.synopsis_text,
            status=DocumentStatus.draft,
        )
        db.add(protocol)
        db.flush()
        content = "\n\n".join(
            f"## {chapter['title']}\n\n{chapter['content']}" for chapter in result["chapters"]
        )
        db.add(DocumentVersion(
            document_type=DocumentType.protocol, document_id=protocol.id,
            version_number=1, content=content,
        ))
        db.commit()
        result["id"] = protocol.id
        return ProtocolResponse(**result)
    except Exception as e:
        logger.error(f"Failed to generate protocol: {e}")
        raise HTTPException(status_code=500, detail=f"生成方案失败: {str(e)}")


@router.post(
    "/protocol/{protocol_id}/export-word",
    summary="导出方案为 Word",
)
def export_protocol_word(
    protocol_id: int,
    data: Optional[ProtocolExportRequest] = None,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """将方案导出为 Word 文档"""
    user_id = user.id
    # 实际中应从 db 获取 protocol 数据
    protocol_data = {
        "notebook_id": protocol_id,
        "outline": [],
        "chapters": [],
        "generated_at": "",
    }

    output_path = data.output_path if data else None
    if not output_path:
        output_path = os.path.join(
            tempfile.gettempdir(),
            f"protocol_{protocol_id}.docx",
        )

    try:
        result_path = protocol_writer.export_to_word(protocol_data, output_path)
        return {"message": "Protocol exported successfully", "file_path": result_path}
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to export protocol: {e}")
        raise HTTPException(status_code=500, detail=f"导出方案失败: {str(e)}")


# ──────────────────── CSR Endpoints ────────────────────


@router.get(
    "/csr/list",
    summary="获取 CSR 列表",
)
def list_csrs(
    notebook_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """获取 CSR 列表"""
    query = db.query(CSR)
    if notebook_id:
        query = query.filter(CSR.notebook_id == notebook_id)
    if status:
        query = query.filter(CSR.status == status)
    csrs = query.order_by(CSR.generated_at.desc()).all()
    return [
        {
            "id": c.id,
            "title": c.title,
            "status": c.status.value if c.status else "draft",
            "created_at": c.generated_at.isoformat() if c.generated_at else None,
        }
        for c in csrs
    ]


@router.post(
    "/csr/parse-tfl",
    summary="上传并解析 TFL 文件",
)
def parse_tfl(
    files: Optional[list[UploadFile]] = File(None),
    file: Optional[UploadFile] = File(None),
    tfl_type: str = Query("table", description="TFL 类型"),
    notebook_id: int = Query(1),
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """上传 Excel/CSV TFL，落库并返回前端表格所需字段。"""
    from app.config import settings
    import uuid

    uploads = list(files or [])
    if file is not None:
        uploads.append(file)
    if not uploads:
        raise HTTPException(status_code=400, detail="请上传 TFL 文件")

    dest_dir = os.path.join(settings.upload_dir, "tfl")
    os.makedirs(dest_dir, exist_ok=True)
    items = []

    for upload in uploads:
        suffix = os.path.splitext(upload.filename or "")[1] or ".xlsx"
        stored = os.path.join(dest_dir, f"{uuid.uuid4().hex}{suffix}")
        with open(stored, "wb") as fh:
            fh.write(upload.file.read())
        try:
            guessed = tfl_type
            name_l = (upload.filename or "").lower()
            if "fig" in name_l or "figure" in name_l or "图" in (upload.filename or ""):
                guessed = "figure"
            elif "list" in name_l or "listing" in name_l or "列表" in (upload.filename or ""):
                guessed = "listing"
            parsed = tfl_parser.parse_file(stored, tfl_type=guessed)
            mapping = map_tfl_to_csr(parsed)
            try:
                enum_type = TFLType(guessed)
            except ValueError:
                enum_type = TFLType.table
            doc = TFLDocument(
                notebook_id=notebook_id,
                tfl_number=(parsed.get("tfl_number") or upload.filename or "TFL")[:50],
                tfl_type=enum_type,
                file_path=stored,
                parsed_json=parsed,
                csr_chapter_ref=mapping.get("csr_chapter"),
            )
            db.add(doc)
            db.flush()
            items.append({
                "id": doc.id,
                "name": upload.filename,
                "type": enum_type.value,
                "title": parsed.get("title") or parsed.get("tfl_number") or upload.filename,
                "mappingStatus": "已映射" if mapping.get("mapped") else "未映射",
                "tfl_number": parsed.get("tfl_number"),
                "csr_chapter": mapping.get("csr_chapter"),
                "csr_title": mapping.get("csr_title"),
            })
        except Exception as e:
            logger.error(f"Failed to parse TFL: {e}")
            raise HTTPException(status_code=400, detail=f"TFL 解析失败: {str(e)}")

    db.commit()
    return items


@router.post(
    "/csr/generate",
    response_model=CSRResponse,
    summary="生成 CSR",
)
def generate_csr(
    data: CSRGenerateRequest,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """生成临床研究报告（CSR）初稿并落库"""
    try:
        tfl_ids = data.tfl_ids or data.tflIds
        result = csr_writer.generate_csr(
            db=db,
            notebook_id=data.notebook_id,
            synopsis_text=data.synopsis_text,
            tfl_ids=tfl_ids,
            extra_tfls=data.tfl_data,
            study_title=data.studyTitle,
        )
        csr = CSR(
            notebook_id=data.notebook_id,
            title=(result.get("title") or "CSR 初稿")[:500],
            status=DocumentStatus.draft,
        )
        db.add(csr)
        db.flush()
        db.add(DocumentVersion(
            document_type=DocumentType.csr,
            document_id=csr.id,
            version_number=1,
            content=result.get("full_content") or "",
        ))
        db.commit()
        result["id"] = csr.id
        result["notebook_id"] = data.notebook_id
        return CSRResponse(**{k: result.get(k) for k in (
            "id", "notebook_id", "title", "synopsis", "chapters", "full_content", "status", "generated_at", "template_note"
        )})
    except Exception as e:
        logger.error(f"Failed to generate CSR: {e}")
        raise HTTPException(status_code=500, detail=f"生成 CSR 失败: {str(e)}")


@router.post(
    "/csr/validate",
    response_model=CSRValidateResponse,
    summary="验证 CSR 数据一致性",
)
def validate_csr(
    data: CSRValidateRequest,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """验证 CSR 文本中的数据与 TFL 数据是否一致"""
    tfl_data = data.tfl_data
    if data.tfl_ids:
        records = db.query(TFLDocument).filter(
            TFLDocument.id.in_(data.tfl_ids), TFLDocument.notebook_id == data.notebook_id,
        ).all()
        if len(records) != len(set(data.tfl_ids)):
            raise HTTPException(404, "部分 TFL 无法读取")
        tfl_data = [record.parsed_json for record in records]
    try:
        result = csr_writer.validate_data_consistency(
            csr_text=data.csr_text,
            tfl_data=tfl_data,
        )
        return CSRValidateResponse(
            is_consistent=result.get("is_consistent", True),
            mismatches=result.get("mismatches", []),
            citations=result.get("citations", []),
            checked_numbers=result.get("checked_numbers", 0),
        )
    except Exception as e:
        logger.error(f"Failed to validate CSR: {e}")
        raise HTTPException(status_code=500, detail=f"验证 CSR 失败: {str(e)}")


@router.get(
    "/csr/chapters",
    summary="ICH E3 CSR 章节列表",
)
def list_csr_chapters(user: User = Depends(_get_current_user)):
    return {"chapters": CSR_CHAPTERS, "total": len(CSR_CHAPTERS)}


@router.post(
    "/csr/chapter-workspace",
    response_model=CSRChapterWorkspaceResponse,
    summary="CSR 单章节数字核查工作台",
)
def csr_chapter_workspace(
    data: CSRChapterWorkspaceRequest,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    """按章节列出映射 TFL，并将正文数字追溯到表号/行/列。"""
    try:
        result = csr_writer.chapter_workspace(
            db,
            notebook_id=data.notebook_id,
            chapter=data.chapter,
            csr_text=data.csr_text,
            tfl_ids=data.tfl_ids or None,
        )
        return CSRChapterWorkspaceResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to build CSR chapter workspace: {e}")
        raise HTTPException(status_code=500, detail=f"章节工作台失败: {str(e)}")


@router.post(
    "/csr/validate-references",
    response_model=TFLReferenceValidateResponse,
    summary="验证 TFL 引用",
)
def validate_tfl_refs(
    csr_text: str,
    tfl_numbers: list[str] = Query([], description="可用的 TFL 编号列表"),
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """验证 CSR 中对 TFL 编号的引用是否有效"""
    user_id = user.id
    try:
        available_tfls = [{"tfl_number": n} for n in tfl_numbers]
        result = csr_writer.validate_tfl_references(
            csr_text=csr_text,
            available_tfls=available_tfls,
        )
        return TFLReferenceValidateResponse(**result)
    except Exception as e:
        logger.error(f"Failed to validate TFL references: {e}")
        raise HTTPException(status_code=500, detail=f"验证 TFL 引用失败: {str(e)}")


@router.post(
    "/csr/map-tfl",
    summary="TFL 编号映射到 CSR 章节",
)
def map_tfl_to_csr_endpoint(
    tfl_data: dict,
    db: Session = Depends(get_db),
):
    """将 TFL 编号映射到对应的 CSR 章节"""
    try:
        mapping = map_tfl_to_csr(tfl_data)
        return {"message": "映射成功", "mapping": mapping}
    except Exception as e:
        logger.error(f"Failed to map TFL to CSR: {e}")
        raise HTTPException(status_code=500, detail=f"映射失败: {str(e)}")


@router.post(
    "/csr/validate-data-consistency",
    summary="CSR 数据一致性校验",
)
def validate_csr_data_consistency(
    csr_text: str,
    tfl_data: dict,
    db: Session = Depends(get_db),
):
    """验证 CSR 文本中的数字与 TFL 数据是否一致（附单元格定位）。"""
    try:
        report = annotate_csr_with_tfl([tfl_data], csr_text)
        return {
            "message": "校验完成",
            "is_consistent": report["is_consistent"],
            "mismatches": report["mismatches"],
            "citations": report.get("citations", []),
            "checked_count": report.get("checked_numbers", 0),
        }
    except Exception as e:
        logger.error(f"Failed to validate CSR data consistency: {e}")
        raise HTTPException(status_code=500, detail=f"校验失败: {str(e)}")


@router.get(
    "/protocol/ich-m11-structure",
    summary="获取 ICH M11 标准章节结构",
)
def get_ich_m11_structure():
    """返回 ICH M11 标准章节结构"""
    return {
        "structure": ICH_M11_STRUCTURE,
        "total_chapters": len(ICH_M11_STRUCTURE),
    }


@router.post(
    "/protocol/generate-framework",
    summary="基于 synopsis 生成 ICH M11 框架",
)
def generate_protocol_framework_endpoint(
    synopsis_text: str,
    db: Session = Depends(get_db),
):
    """基于研究概要生成完整的 ICH M11 方案框架"""
    try:
        framework = protocol_framework.generate_protocol_framework(synopsis_text)
        return {"message": "框架生成成功", "framework": framework}
    except Exception as e:
        logger.error(f"Failed to generate protocol framework: {e}")
        raise HTTPException(status_code=500, detail=f"生成框架失败: {str(e)}")


@router.post(
    "/protocol/check-ib-consistency",
    summary="IB 一致性检查",
)
def check_ib_consistency_endpoint(
    data: ProtocolDraftBody,
    db: Session = Depends(get_db),
):
    """检查方案草案与研究者手册的一致性"""
    try:
        draft = data.protocol_draft or {
            "synopsis": data.synopsis or data.synopsis_text or "",
        }
        ib = data.ib_data or ({"text": data.ib_text} if data.ib_text else None)
        issues = protocol_framework.check_ib_consistency(draft, ib)
        return {
            "message": "检查完成",
            "is_consistent": len(issues) == 0,
            "issues": issues,
        }
    except Exception as e:
        logger.error(f"Failed to check IB consistency: {e}")
        raise HTTPException(status_code=500, detail=f"一致性检查失败: {str(e)}")


@router.post(
    "/protocol/detect-missing-sections",
    summary="检测缺失章节",
)
def detect_missing_sections_endpoint(
    data: ProtocolDraftBody,
    db: Session = Depends(get_db),
):
    """检测方案草案中缺失的必填章节"""
    try:
        draft = data.protocol_draft or {"chapters": {}, "synopsis": data.synopsis or data.synopsis_text or ""}
        missing = protocol_framework.detect_missing_sections(draft)
        return {
            "message": "检测完成",
            "has_missing": len(missing) > 0,
            "missing_sections": missing,
        }
    except Exception as e:
        logger.error(f"Failed to detect missing sections: {e}")
        raise HTTPException(status_code=500, detail=f"检测失败: {str(e)}")


@router.get(
    "/csr/{csr_id}/export-word",
    summary="导出 CSR 为 Word",
)
@router.post(
    "/csr/{csr_id}/export-word",
    summary="导出 CSR 为 Word",
)
def export_csr_word(
    csr_id: int,
    data: Optional[dict] = None,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """将已落库 CSR 导出为 Word（ICH E3 通用结构）。"""
    csr = db.query(CSR).filter(CSR.id == csr_id).first()
    if not csr:
        raise HTTPException(status_code=404, detail="CSR 不存在")

    version = (
        db.query(DocumentVersion)
        .filter(
            DocumentVersion.document_type == DocumentType.csr,
            DocumentVersion.document_id == csr_id,
        )
        .order_by(DocumentVersion.version_number.desc())
        .first()
    )
    full_content = version.content if version else ""
    chapters = csr_writer._parse_csr_chapters(full_content) if full_content else []
    csr_data = {
        "notebook_id": csr.notebook_id,
        "title": csr.title,
        "chapters": chapters,
        "full_content": full_content,
        "generated_at": csr.generated_at.isoformat() if csr.generated_at else "",
    }

    template_path = None
    output_path = None
    if data:
        template_path = data.get("template_path")
        output_path = data.get("output_path")

    if not output_path:
        output_path = os.path.join(tempfile.gettempdir(), f"csr_{csr_id}.docx")

    try:
        result_path = csr_writer.export_to_word(
            csr_data,
            template_path=template_path,
            output_path=output_path,
        )
        return FileResponse(
            result_path,
            filename=f"csr_{csr_id}.docx",
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    except Exception as e:
        logger.error(f"Failed to export CSR: {e}")
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to export CSR: {e}")
        raise HTTPException(status_code=500, detail=f"导出 CSR 失败: {str(e)}")


# ──────────────────── eCTD Endpoints ────────────────────


@router.get(
    "/ectd/m25/list",
    summary="获取 M2.5 列表",
)
def list_m25(
    notebook_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    """获取 M2.5 临床综述列表"""
    query = db.query(DocumentVersion).filter(
        DocumentVersion.document_type == DocumentType.m25
    )
    if notebook_id:
        query = query.filter(DocumentVersion.document_id == notebook_id)
    docs = query.order_by(DocumentVersion.created_at.desc()).all()
    return [
        {
            "id": d.id,
            "title": f"M2.5 临床综述 v{d.version_number or 1}",
            "status": d.review_status.value if d.review_status else "pending",
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in docs
    ]


@router.get(
    "/ectd/m273/list",
    summary="获取 M2.7.3 列表",
)
def list_m273(
    notebook_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    """获取 M2.7.3 临床有效性总结列表"""
    query = db.query(DocumentVersion).filter(
        DocumentVersion.document_type == DocumentType.m273
    )
    if notebook_id:
        query = query.filter(DocumentVersion.document_id == notebook_id)
    docs = query.order_by(DocumentVersion.created_at.desc()).all()
    return [
        {
            "id": d.id,
            "title": f"M2.7.3 临床有效性总结 v{d.version_number or 1}",
            "status": d.review_status.value if d.review_status else "pending",
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in docs
    ]


@router.get(
    "/ectd/m274/list",
    summary="获取 M2.7.4 列表",
)
def list_m274(
    notebook_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    """获取 M2.7.4 临床安全性总结列表"""
    query = db.query(DocumentVersion).filter(
        DocumentVersion.document_type == DocumentType.m274
    )
    if notebook_id:
        query = query.filter(DocumentVersion.document_id == notebook_id)
    docs = query.order_by(DocumentVersion.created_at.desc()).all()
    return [
        {
            "id": d.id,
            "title": f"M2.7.4 临床安全性总结 v{d.version_number or 1}",
            "status": d.review_status.value if d.review_status else "pending",
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in docs
    ]


@router.post(
    "/ectd/m25/{doc_id}/export-word",
    summary="导出 M2.5 为 Word",
)
def export_m25_word(
    doc_id: int,
    data: Optional[dict] = None,
    db: Session = Depends(get_db),
):
    """将 M2.5 临床综述导出为 Word"""
    doc = db.query(DocumentVersion).filter(
        DocumentVersion.document_type == DocumentType.m25,
        DocumentVersion.id == doc_id,
    ).first()
    ectd_data = {
        "module_type": "m25",
        "notebook_id": doc.document_id if doc else doc_id,
        "content": doc.content if doc else "",
        "generated_at": doc.created_at.isoformat() if doc and doc.created_at else "",
    }
    output_path = None
    if data:
        output_path = data.get("output_path")
    if not output_path:
        output_path = os.path.join(tempfile.gettempdir(), f"ectd_m25_{doc_id}.docx")
    try:
        result_path = ectd_writer.export_to_word(ectd_data, module_type="m25", output_path=output_path)
        return {"message": "M2.5 exported successfully", "file_path": result_path}
    except Exception as e:
        logger.error(f"Failed to export M2.5: {e}")
        raise HTTPException(status_code=500, detail=f"导出 M2.5 失败: {str(e)}")


@router.post(
    "/ectd/m273/{doc_id}/export-word",
    summary="导出 M2.7.3 为 Word",
)
def export_m273_word(
    doc_id: int,
    data: Optional[dict] = None,
    db: Session = Depends(get_db),
):
    """将 M2.7.3 临床有效性总结导出为 Word"""
    doc = db.query(DocumentVersion).filter(
        DocumentVersion.document_type == DocumentType.m273,
        DocumentVersion.id == doc_id,
    ).first()
    ectd_data = {
        "module_type": "m273",
        "notebook_id": doc.document_id if doc else doc_id,
        "content": doc.content if doc else "",
        "generated_at": doc.created_at.isoformat() if doc and doc.created_at else "",
    }
    output_path = None
    if data:
        output_path = data.get("output_path")
    if not output_path:
        output_path = os.path.join(tempfile.gettempdir(), f"ectd_m273_{doc_id}.docx")
    try:
        result_path = ectd_writer.export_to_word(ectd_data, module_type="m273", output_path=output_path)
        return {"message": "M2.7.3 exported successfully", "file_path": result_path}
    except Exception as e:
        logger.error(f"Failed to export M2.7.3: {e}")
        raise HTTPException(status_code=500, detail=f"导出 M2.7.3 失败: {str(e)}")


@router.post(
    "/ectd/m274/{doc_id}/export-word",
    summary="导出 M2.7.4 为 Word",
)
def export_m274_word(
    doc_id: int,
    data: Optional[dict] = None,
    db: Session = Depends(get_db),
):
    """将 M2.7.4 临床安全性总结导出为 Word"""
    doc = db.query(DocumentVersion).filter(
        DocumentVersion.document_type == DocumentType.m274,
        DocumentVersion.id == doc_id,
    ).first()
    ectd_data = {
        "module_type": "m274",
        "notebook_id": doc.document_id if doc else doc_id,
        "content": doc.content if doc else "",
        "generated_at": doc.created_at.isoformat() if doc and doc.created_at else "",
    }
    output_path = None
    if data:
        output_path = data.get("output_path")
    if not output_path:
        output_path = os.path.join(tempfile.gettempdir(), f"ectd_m274_{doc_id}.docx")
    try:
        result_path = ectd_writer.export_to_word(ectd_data, module_type="m274", output_path=output_path)
        return {"message": "M2.7.4 exported successfully", "file_path": result_path}
    except Exception as e:
        logger.error(f"Failed to export M2.7.4: {e}")
        raise HTTPException(status_code=500, detail=f"导出 M2.7.4 失败: {str(e)}")


def _persist_ectd_result(db: Session, data: ECTDGenerateRequest, result: dict, module_key: str) -> dict:
    if not result.get("content"):
        return result
    doc_type = _DRAFT_TYPES[module_key]
    latest = db.query(DocumentVersion).filter_by(
        document_type=doc_type, document_id=data.notebook_id,
    ).order_by(DocumentVersion.version_number.desc()).first()
    version = DocumentVersion(
        document_type=doc_type,
        document_id=data.notebook_id,
        version_number=(latest.version_number or 0) + 1 if latest else 1,
        content=result["content"],
    )
    db.add(version)
    db.flush()
    result["id"] = version.id
    if data.submission_id:
        saved = ectd_writer.save_to_submission(
            db, data.submission_id, module_key, result["content"], created_by=require_scope().user_id,
        )
        result.update(saved)
        result["submission_id"] = data.submission_id
    db.commit()
    return result


@router.post(
    "/ectd/m25/generate",
    response_model=ECTDResponse,
    summary="生成 M2.5 临床综述",
)
def generate_m25(
    data: ECTDGenerateRequest,
    db: Session = Depends(get_db),
):
    """生成 eCTD Module 2.5 临床综述"""
    try:
        result = ectd_writer.generate_m25(db=db, notebook_id=data.notebook_id)
        result = _persist_ectd_result(db, data, result, "m25")
        return ECTDResponse(**result)
    except Exception as e:
        logger.error(f"Failed to generate M2.5: {e}")
        raise HTTPException(status_code=500, detail=f"生成 M2.5 失败: {str(e)}")


@router.post(
    "/ectd/m273/generate",
    response_model=ECTDResponse,
    summary="生成 M2.7.3 临床有效性总结",
)
def generate_m273(
    data: ECTDGenerateRequest,
    db: Session = Depends(get_db),
):
    """生成 eCTD Module 2.7.3 临床有效性总结"""
    try:
        result = ectd_writer.generate_m273(db=db, notebook_id=data.notebook_id)
        result = _persist_ectd_result(db, data, result, "m273")
        return ECTDResponse(**result)
    except Exception as e:
        logger.error(f"Failed to generate M2.7.3: {e}")
        raise HTTPException(status_code=500, detail=f"生成 M2.7.3 失败: {str(e)}")


@router.post(
    "/ectd/m274/generate",
    response_model=ECTDResponse,
    summary="生成 M2.7.4 临床安全性总结",
)
def generate_m274(
    data: ECTDGenerateRequest,
    db: Session = Depends(get_db),
):
    """生成 eCTD Module 2.7.4 临床安全性总结"""
    try:
        result = ectd_writer.generate_m274(db=db, notebook_id=data.notebook_id)
        result = _persist_ectd_result(db, data, result, "m274")
        return ECTDResponse(**result)
    except Exception as e:
        logger.error(f"Failed to generate M2.7.4: {e}")
        raise HTTPException(status_code=500, detail=f"生成 M2.7.4 失败: {str(e)}")


@router.post(
    "/ectd/{module_type}/{doc_id}/export-word",
    summary="导出 eCTD 文档为 Word",
)
def export_ectd_word(
    module_type: str,
    doc_id: int,
    data: Optional[dict] = None,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """将 eCTD 文档导出为 Word"""
    user_id = user.id

    ectd_data = {
        "module_type": module_type,
        "notebook_id": doc_id,
        "content": "",
        "generated_at": "",
    }

    output_path = None
    if data:
        output_path = data.get("output_path")

    if not output_path:
        output_path = os.path.join(
            tempfile.gettempdir(),
            f"ectd_{module_type}_{doc_id}.docx",
        )

    try:
        result_path = ectd_writer.export_to_word(
            ectd_data,
            module_type=module_type,
            output_path=output_path,
        )
        return {"message": "eCTD exported successfully", "file_path": result_path}
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to export eCTD: {e}")
        raise HTTPException(status_code=500, detail=f"导出 eCTD 文档失败: {str(e)}")


DraftKind = Literal["protocol", "csr", "m25", "m273", "m274"]
_DRAFT_TYPES = {
    "protocol": DocumentType.protocol,
    "csr": DocumentType.csr,
    "m25": DocumentType.m25,
    "m273": DocumentType.m273,
    "m274": DocumentType.m274,
}


def _load_draft(db: Session, kind: DraftKind, draft_id: int):
    query = db.query(DocumentVersion).filter_by(document_type=_DRAFT_TYPES[kind])
    if kind in ("protocol", "csr"):
        model = Protocol if kind == "protocol" else CSR
        draft = db.query(model).filter_by(id=draft_id).first()
        if not draft:
            raise HTTPException(404, "草稿不存在")
        version = query.filter_by(document_id=draft_id).order_by(
            DocumentVersion.version_number.desc(), DocumentVersion.id.desc(),
        ).first()
        return draft.notebook_id, version, draft.status == DocumentStatus.draft
    version = query.filter_by(id=draft_id).first()
    if not version:
        raise HTTPException(404, "草稿不存在")
    return version.document_id, version, True


def _can_edit_draft(notebook_id, version, draft_status):
    scope = require_scope()
    return (draft_status and notebook_id in scope.writable_notebooks
            and "writing:write" in scope.permissions
            and (version is None or (version.review_status == ReviewStatus.pending and not version.electronic_signature)))


@router.get("/drafts/{kind}/{draft_id}", summary="预览撰写草稿")
def read_draft(kind: DraftKind, draft_id: int, db: Session = Depends(get_db)):
    notebook_id, version, is_draft = _load_draft(db, kind, draft_id)
    assert_scope_object("notebook", notebook_id)
    return {"id": draft_id, "content": version.content or "" if version else "",
            "editable": _can_edit_draft(notebook_id, version, is_draft)}


@router.put("/drafts/{kind}/{draft_id}", summary="保存待审草稿")
def update_draft(kind: DraftKind, draft_id: int, data: DraftUpdate, db: Session = Depends(get_db)):
    notebook_id, version, is_draft = _load_draft(db, kind, draft_id)
    assert_scope_object("notebook", notebook_id, write=True)
    if not _can_edit_draft(notebook_id, version, is_draft):
        raise HTTPException(409, "草稿已进入审阅或签批流程")
    if version is None:
        version = DocumentVersion(document_type=_DRAFT_TYPES[kind], document_id=draft_id, version_number=1)
        db.add(version)
    version.content = data.content
    db.commit()
    return {"id": draft_id, "content": data.content, "editable": True}


@router.get("/drafts/{kind}/{draft_id}/word", summary="下载草稿 Word")
def download_draft(kind: DraftKind, draft_id: int, db: Session = Depends(get_db)):
    notebook_id, version, _ = _load_draft(db, kind, draft_id)
    assert_scope_object("notebook", notebook_id)
    if version is None or not version.content:
        raise HTTPException(404, "暂无可导出的正文")
    directory = tempfile.TemporaryDirectory()
    filename = f"{kind}_{draft_id}.docx"
    path = os.path.join(directory.name, filename)
    content = version.content
    generated_at = version.created_at.isoformat() if version.created_at else ""
    try:
        if kind == "protocol":
            protocol_writer.export_to_word({
                "notebook_id": notebook_id, "generated_at": generated_at, "outline": [],
                "chapters": [{"chapter_number": 1, "title": "方案正文", "content": content}],
            }, path)
        elif kind == "csr":
            csr_writer.export_to_word({
                "title": "临床研究报告", "notebook_id": notebook_id, "generated_at": generated_at,
                "chapters": csr_writer._parse_csr_chapters(content), "full_content": content,
            }, output_path=path)
        else:
            ectd_writer.export_to_word({
                "module_type": kind, "notebook_id": notebook_id, "content": content, "generated_at": generated_at,
            }, module_type=kind, output_path=path)
    except Exception:
        directory.cleanup()
        raise
    return FileResponse(path, filename=filename,
                        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        background=BackgroundTask(directory.cleanup))
