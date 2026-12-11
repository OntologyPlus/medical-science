import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.notebook_service import notebook_service
from app.services.completeness_service import completeness_service

router = APIRouter(prefix="/api/notebooks/{notebook_id}/completeness", tags=["completeness"])

logger = logging.getLogger(__name__)


@router.get(
    "",
    summary="获取笔记本文件完整性报告",
)
def get_notebook_completeness(
    notebook_id: int,
    db: Session = Depends(get_db),
):
    """获取笔记本整体文件完整性报告，包含各文档评分和类别覆盖情况"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    result = completeness_service.check_notebook_completeness(db, notebook_id)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return result


@router.get(
    "/documents/{doc_id}",
    summary="获取单文档完整性",
)
def get_document_completeness(
    notebook_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
):
    """获取单个文档的完整性检查详情"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    result = completeness_service.check_document_completeness(db, doc_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])

    return result


@router.post(
    "/check",
    summary="触发重新检查",
    status_code=200,
)
def recheck_completeness(
    notebook_id: int,
    db: Session = Depends(get_db),
):
    """重新触发笔记本完整性检查"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    result = completeness_service.check_notebook_completeness(db, notebook_id)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return result
