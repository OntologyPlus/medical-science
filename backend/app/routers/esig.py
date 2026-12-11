"""
Electronic Signature Router — 21 CFR Part 11 Compliance.

Endpoints:
- POST /api/esig/request — 请求签名
- POST /api/esig/{id}/sign — 执行签名
- POST /api/esig/{id}/reject — 拒绝签名
- GET /api/esig/document/{type}/{id} — 获取文档签名历史
- GET /api/esig/document/{type}/{id}/verify — 验证签名链
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Header, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.electronic_signature import SignatureType
from app.services.esig_service import esig_service
from app.services.operation_log_service import operation_log_service
from app.dependencies.audit_context import audit_context_from_request
from app.routers.auth import _get_current_user
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/esig", tags=["electronic-signature"])


class SignRequestRequest(BaseModel):
    document_type: str
    document_id: int
    version_id: Optional[int] = None
    signature_type: SignatureType
    reason: str
    meaning: Optional[str] = None


class SignExecuteRequest(BaseModel):
    password: str
    reason: Optional[str] = None


class RejectRequest(BaseModel):
    reason: str


@router.post("/request", summary="请求签名")
def request_signature(
    body: SignRequestRequest,
    request: Request,
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """创建待签记录（需要 author/reviewer/approver 签名）"""
    try:
        sig = esig_service.request_signature(
            db=db,
            document_type=body.document_type,
            document_id=body.document_id,
            version_id=body.version_id,
            user_id=user.id,
            username=user.username,
            signature_type=body.signature_type,
            reason=body.reason,
            meaning=body.meaning,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )
        db.commit()
        return {
            "id": sig.id,
            "status": sig.status.value,
            "message": "签名请求已创建",
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{signature_id}/sign", summary="执行签名")
def execute_signature(
    signature_id: int,
    body: SignExecuteRequest,
    request: Request,
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """执行签名（签名后不可撤销，时间戳具有法律效力）"""
    try:
        sig = esig_service.sign(
            db=db,
            signature_id=signature_id,
            user_id=user.id,
            password=body.password,
            reason=body.reason,
            ip_address=request.client.host if request.client else None,
        )
        ctx = audit_context_from_request(request, user)
        operation_log_service.log_simple(
            db, ctx, "SIGN", resource_type="electronic_signature", resource_id=sig.id,
            change_summary=f"Signed document {sig.document_type}:{sig.document_id}",
        )
        db.commit()
        return {
            "id": sig.id,
            "status": sig.status.value,
            "signed_at": sig.signed_at.isoformat() if sig.signed_at else None,
            "document_hash": sig.document_hash,
            "signature_hash": sig.signature_hash,
            "locked": sig.locked,
            "message": "签名成功",
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{signature_id}/reject", summary="拒绝签名")
def reject_signature(
    signature_id: int,
    body: RejectRequest,
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """拒绝签名（审核不通过）"""
    try:
        sig = esig_service.reject(
            db=db,
            signature_id=signature_id,
            user_id=user.id,
            reason=body.reason,
        )
        db.commit()
        return {
            "id": sig.id,
            "status": sig.status.value,
            "message": "已拒绝",
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/document/{document_type}/{document_id}", summary="获取文档签名历史")
def get_signature_history(
    document_type: str,
    document_id: int,
    version_id: Optional[int] = None,
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """获取文档的签名历史（不可删除，审计追溯）"""
    sigs = esig_service.get_signatures(
        db=db,
        document_type=document_type,
        document_id=document_id,
        version_id=version_id,
    )
    return [
        {
            "id": s.id,
            "username": s.username,
            "signature_type": s.signature_type.value,
            "status": s.status.value,
            "reason": s.reason,
            "meaning": s.meaning,
            "ip_address": s.ip_address,
            "signed_at": s.signed_at.isoformat() if s.signed_at else None,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in sigs
    ]


@router.get("/document/{document_type}/{document_id}/verify", summary="验证签名链")
def verify_signature_chain(
    document_type: str,
    document_id: int,
    version_id: Optional[int] = None,
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """验证文档签名链是否完整（author+reviewer+approver 全部签名）"""
    return esig_service.verify_signature_chain(
        db=db,
        document_type=document_type,
        document_id=document_id,
        version_id=version_id,
    )
