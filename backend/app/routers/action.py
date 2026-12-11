from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.action_registry import ActionRegistry

router = APIRouter(prefix="/api/actions", tags=["actions"])


@router.on_event("startup")
def on_startup():
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        registry = ActionRegistry(db)
        registry.ensure_default_action_types()
    finally:
        db.close()


@router.get("/types")
def list_action_types(
    target_object_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    registry = ActionRegistry(db)
    return registry.list_action_types(target_object_type)


@router.get("/types/{name}")
def get_action_type(name: str, db: Session = Depends(get_db)):
    registry = ActionRegistry(db)
    result = registry.get_action_type(name)
    if not result:
        raise HTTPException(status_code=404, detail=f"Action type '{name}' not found")
    return result


@router.get("/for-object/{object_type}")
def get_actions_for_object(
    object_type: str,
    ai_only: bool = False,
    db: Session = Depends(get_db),
):
    registry = ActionRegistry(db)
    return registry.get_actions_for_object(object_type, ai_only)
