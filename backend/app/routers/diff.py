"""
Document Diff & Track Changes Router.
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.writing import DocumentType
from app.models.user import User
from app.services.diff_service import diff_service
from app.routers.auth import _get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/diff", tags=["document-diff"])


@router.get(
    "/compare",
    summary="对比两个文档版本",
)
def compare_versions(
    document_type: str = Query(..., description="文档类型: protocol/csr/m25/m273/m274/tfl"),
    document_id: int = Query(..., description="文档 ID"),
    old_version: int = Query(..., description="旧版本号"),
    new_version: int = Query(..., description="新版本号"),
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """对比两个版本的文档内容差异"""
    try:
        doc_type = DocumentType(document_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid document type: {document_type}")

    try:
        result = diff_service.diff_versions(db, doc_type, document_id, old_version, new_version)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post(
    "/track-changes",
    summary="生成 Track Changes HTML",
)
def generate_track_changes(
    body: dict,
    user: User = Depends(_get_current_user),
):
    """生成 Track Changes HTML（插入绿色下划线，删除红色删除线）"""
    old_text = body.get("old_text", "")
    new_text = body.get("new_text", "")

    html = diff_service.generate_track_changes_html(old_text, new_text)
    return {"track_changes_html": html}
