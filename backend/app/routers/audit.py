from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.audit_context import audit_context_from_request
from app.models.audit import AuditLog
from app.models.operation_log import OperationLog, OperationLogItem
from app.models.user import User, RoleEnum
from app.routers.auth import _get_current_user, _require_admin
from app.services.audit_service import audit_service
from app.services.operation_log_service import operation_log_service

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("/operations/verify-chain", summary="校验审计日志哈希链完整性（管理员）")
def verify_operation_log_chain(
    limit: Optional[int] = Query(None, ge=1, le=200000, description="仅校验最近 N 条，留空校验全部"),
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    return operation_log_service.verify_chain(db, limit=limit)


# ====================================================================
# Legacy audit log endpoints (read-only compatibility)
# ====================================================================

@router.get("/logs", summary="审计日志列表（旧表）")
def list_logs(
    notebook_id: Optional[int] = Query(None),
    resource_type: Optional[str] = Query(None),
    user_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    logs, total = audit_service.get_logs(
        db, notebook_id=notebook_id, resource_type=resource_type,
        user_id=user_id, page=page, page_size=page_size,
    )
    items = [
        {
            "id": log.id, "user_id": log.user_id, "notebook_id": log.notebook_id,
            "action": log.action, "resource_type": log.resource_type,
            "resource_id": log.resource_id, "detail": log.detail,
            "ip_address": log.ip_address, "created_at": log.created_at,
        }
        for log in logs
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/logs/{log_id}", summary="日志详情（旧表）")
def get_log_detail(log_id: int, db: Session = Depends(get_db)):
    log = db.query(AuditLog).filter(AuditLog.id == log_id).first()
    if not log:
        raise HTTPException(status_code=404, detail="Log not found")
    return {
        "id": log.id, "user_id": log.user_id, "notebook_id": log.notebook_id,
        "action": log.action, "resource_type": log.resource_type,
        "resource_id": log.resource_id, "detail": log.detail,
        "ip_address": log.ip_address, "created_at": log.created_at,
    }


# ====================================================================
# Operation logs (new production-grade audit)
# ====================================================================

@router.get("/operations", summary="操作审计日志列表")
def list_operation_logs(
    user_id: Optional[int] = Query(None),
    submission_id: Optional[int] = Query(None),
    notebook_id: Optional[int] = Query(None),
    operation_type: Optional[str] = Query(None),
    target_type: Optional[str] = Query(None),
    trace_id: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _admin: User = Depends(_require_admin),
):
    logs, total = operation_log_service.get_logs(
        db, user_id=user_id, submission_id=submission_id, notebook_id=notebook_id,
        operation_type=operation_type, target_type=target_type, trace_id=trace_id,
        page=page, page_size=page_size,
    )
    items = [
        {
            "id": log.id, "user_id": log.user_id, "user_name": log.user_name,
            "operation_type": log.operation_type, "operation_result": log.operation_result,
            "target_type": log.target_type, "target_id": log.target_id,
            "target_name": log.target_name, "change_summary": log.change_summary,
            "trace_id": log.trace_id, "submission_id": log.submission_id,
            "notebook_id": log.notebook_id, "cost_time": log.cost_time,
            "create_time": log.create_time,
        }
        for log in logs
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/operations/{log_id}", summary="操作审计详情")
def get_operation_log_detail(log_id: int, db: Session = Depends(get_db), _admin: User = Depends(_require_admin)):
    log, items = operation_log_service.get_log_with_items(db, log_id)
    if not log:
        raise HTTPException(status_code=404, detail="Operation log not found")
    return {
        "log": {
            "id": log.id, "user_id": log.user_id, "operation_type": log.operation_type,
            "operation_result": log.operation_result, "before_data": log.before_data,
            "after_data": log.after_data, "change_summary": log.change_summary,
            "trace_id": log.trace_id, "create_time": log.create_time,
        },
        "items": [
            {
                "id": i.id, "item_no": i.item_no, "target_type": i.target_type,
                "target_id": i.target_id, "operation_result": i.operation_result,
                "error_message": i.error_message,
            }
            for i in items
        ],
    }


class OperationLogCreate(BaseModel):
    operation_type: str
    resource_type: str
    resource_id: Optional[int] = None
    notebook_id: Optional[int] = None
    submission_id: Optional[int] = None
    detail: Optional[dict] = None
    change_summary: Optional[str] = None


@router.post("/operations", summary="记录操作审计", status_code=201)
def create_operation_log(
    data: OperationLogCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    ctx = audit_context_from_request(request, user)
    log = operation_log_service.log_simple(
        db, ctx, data.operation_type,
        resource_type=data.resource_type, resource_id=data.resource_id,
        notebook_id=data.notebook_id, submission_id=data.submission_id,
        detail=data.detail, change_summary=data.change_summary,
    )
    return {"id": log.id, "operation_type": data.operation_type, "create_time": log.create_time}


class AuditLogCreate(BaseModel):
    notebook_id: Optional[int] = None
    action: str
    resource_type: str
    resource_id: Optional[int] = None
    detail: Optional[dict] = None


class AuditLogChangeCreate(BaseModel):
    notebook_id: Optional[int] = None
    action: str
    resource_type: str
    resource_id: Optional[int] = None
    old_value: Optional[dict] = None
    new_value: Optional[dict] = None


@router.post("/logs", summary="记录审计日志（旧表，兼容）", status_code=201)
def create_audit_log(
    data: AuditLogCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    ctx = audit_context_from_request(request, user)
    operation_log_service.log_simple(
        db, ctx, data.action, resource_type=data.resource_type,
        resource_id=data.resource_id, notebook_id=data.notebook_id, detail=data.detail,
    )
    log = audit_service.log_action(
        db, user_id=ctx.user_id, notebook_id=data.notebook_id or 0,
        action=data.action, resource_type=data.resource_type,
        resource_id=data.resource_id, detail=data.detail, ip_address=ctx.ip_address,
    )
    return {"id": log.id, "action": data.action, "created_at": log.created_at}


@router.post("/logs/data-change", summary="记录数据变更日志", status_code=201)
def create_data_change_log(
    data: AuditLogChangeCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    ctx = audit_context_from_request(request, user)
    operation_log_service.log_simple(
        db, ctx, data.action, resource_type=data.resource_type,
        resource_id=data.resource_id, notebook_id=data.notebook_id,
        detail={"old_value": data.old_value, "new_value": data.new_value},
    )
    log = audit_service.log_data_change(
        db, user_id=ctx.user_id, notebook_id=data.notebook_id or 0,
        action=data.action, resource_type=data.resource_type,
        resource_id=data.resource_id, old_value=data.old_value,
        new_value=data.new_value, ip_address=ctx.ip_address,
    )
    return {"id": log.id, "action": data.action, "created_at": log.created_at}
