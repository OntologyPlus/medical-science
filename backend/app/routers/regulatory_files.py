"""Regulatory file tree API."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.audit_context import audit_context_from_request
from app.models.user import User
from app.routers.auth import _get_optional_user
from app.services.operation_log_service import operation_log_service
from app.services.regulatory_file_service import regulatory_file_service

router = APIRouter(prefix="/api/regulatory", tags=["Regulatory Files"])


class CreateFileNodeRequest(BaseModel):
    name: str
    object_type: str = "folder"
    parent_id: int = 0
    ctd_module: Optional[str] = None


@router.get("/submissions/{submission_id}/files/tree")
def get_file_tree(submission_id: int, db: Session = Depends(get_db)):
    nodes = regulatory_file_service.get_tree(db, submission_id)
    return [
        {
            "id": n.id,
            "parent_id": n.parent_id,
            "name": n.name,
            "path": n.path,
            "object_type": n.object_type,
            "ctd_module": n.ctd_module,
            "status": n.status,
        }
        for n in nodes
    ]


@router.post("/submissions/{submission_id}/files/tree", status_code=201)
def create_file_node(
    submission_id: int,
    data: CreateFileNodeRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    ctx = audit_context_from_request(request, user)
    try:
        node = regulatory_file_service.create_node(
            db, submission_id, data.name, data.object_type,
            parent_id=data.parent_id, ctd_module=data.ctd_module,
            created_by=ctx.user_id or None,
        )
        operation_log_service.log_simple(
            db, ctx, "CREATE", resource_type="reg_core_file", resource_id=node.id,
            submission_id=submission_id, change_summary=f"Created {data.object_type}: {data.name}",
        )
        db.commit()
        db.refresh(node)
        return {"id": node.id, "path": node.path, "name": node.name}
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/submissions/{submission_id}/files/{file_id}/versions", status_code=201)
async def upload_file_version(
    submission_id: int,
    file_id: int,
    request: Request,
    file: UploadFile = File(...),
    change_type: str = "UPDATE",
    description: Optional[str] = None,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    ctx = audit_context_from_request(request, user)
    content = await file.read()
    try:
        version = regulatory_file_service.upload_version(
            db, file_id, content, file.filename or "upload.bin",
            change_type=change_type, description=description, created_by=ctx.user_id or None,
        )
        operation_log_service.log_simple(
            db, ctx, "UPLOAD", resource_type="reg_file_version", resource_id=version.id,
            submission_id=submission_id, file_id=file_id,
            change_summary=f"Uploaded version {version.version_seq}",
        )
        db.commit()
        db.refresh(version)
        return {
            "id": version.id,
            "version_seq": version.version_seq,
            "content_hash": version.content_hash,
            "file_name": version.file_name,
        }
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/submissions/{submission_id}/files/{file_id}/versions")
def list_file_versions(submission_id: int, file_id: int, db: Session = Depends(get_db)):
    versions = regulatory_file_service.list_versions(db, file_id)
    return [
        {
            "id": v.id,
            "version_seq": v.version_seq,
            "file_name": v.file_name,
            "change_type": v.change_type,
            "content_hash": v.content_hash,
            "is_current_version": v.is_current_version,
            "created_at": v.created_at,
        }
        for v in versions
    ]


@router.post("/submissions/{submission_id}/files/migrate-modules")
def migrate_ectd_modules(submission_id: int, db: Session = Depends(get_db)):
    count = regulatory_file_service.migrate_ectd_modules(db, submission_id)
    db.commit()
    return {"migrated_count": count}
