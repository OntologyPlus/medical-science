"""Reusable RBAC dependencies (notebook-style: auth + permission floor + object checks)."""

from __future__ import annotations

from typing import Optional

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.monitoring import Study
from app.models.pharmacovigilance import ICSRCase
from app.models.user import RoleEnum, User
from app.routers.auth import _get_current_user


def require_permission(permission: str):
    """Return a FastAPI dependency that requires a logged-in user with `permission`."""

    def _check(user: User = Depends(_get_current_user)) -> User:
        if not user.has_permission(permission):
            raise HTTPException(status_code=403, detail=f"缺少权限: {permission}")
        return user

    _check.__name__ = f"require_{permission.replace(':', '_')}"
    return _check


def _can_mutate_all_studies(user: User) -> bool:
    return user.role in (RoleEnum.admin, RoleEnum.medical_monitor)


def assert_owner_or_privileged(
    user: User,
    created_by: Optional[int],
    *,
    entity: str,
) -> None:
    """Admin / medical monitor may mutate any record; others only their own."""
    if _can_mutate_all_studies(user):
        return
    if created_by is not None and created_by != user.id:
        raise HTTPException(status_code=403, detail=f"不能修改他人创建的{entity}")


def require_study_exists(
    study_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("study:read")),
) -> Study:
    study = db.query(Study).filter(Study.id == study_id).first()
    if not study:
        raise HTTPException(status_code=404, detail="Study not found")
    return study


def require_study_write(
    study_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("study:write")),
) -> Study:
    study = db.query(Study).filter(Study.id == study_id).first()
    if not study:
        raise HTTPException(status_code=404, detail="Study not found")
    assert_owner_or_privileged(user, study.created_by, entity="研究")
    return study


def require_icsr_write(
    case_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("safety:write")),
) -> ICSRCase:
    case = db.query(ICSRCase).filter(ICSRCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="ICSR case not found")
    assert_owner_or_privileged(user, case.created_by, entity="ICSR")
    return case
