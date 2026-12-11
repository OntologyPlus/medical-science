from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.ontology_registry import ontology_registry
from app.services.link_service import LinkService

router = APIRouter(prefix="/api/ontology", tags=["ontology"])


@router.on_event("startup")
def on_startup():
    ontology_registry.initialize()


@router.get("/types")
def list_object_types() -> List[Dict[str, Any]]:
    types = ontology_registry.list_types()
    return [
        {
            "name": t.name,
            "display_name": t.display_name,
            "icon": t.icon,
            "key_fields": t.key_fields,
            "searchable_fields": t.searchable_fields,
            "api_prefix": t.api_prefix,
            "description": t.description,
        }
        for t in types
    ]


@router.get("/types/{type_name}")
def get_object_type(type_name: str) -> Dict[str, Any]:
    type_def = ontology_registry.get(type_name)
    if not type_def:
        raise HTTPException(status_code=404, detail=f"Object type '{type_name}' not found")
    return {
        "name": type_def.name,
        "display_name": type_def.display_name,
        "icon": type_def.icon,
        "key_fields": type_def.key_fields,
        "searchable_fields": type_def.searchable_fields,
        "api_prefix": type_def.api_prefix,
        "description": type_def.description,
    }


@router.get("/types/{type_name}/{object_id}/links")
def get_object_links(
    type_name: str,
    object_id: int,
    direction: str = "both",
    link_type: Optional[str] = None,
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    type_def = ontology_registry.get(type_name)
    if not type_def:
        raise HTTPException(status_code=404, detail=f"Object type '{type_name}' not found")
    service = LinkService(db)
    return service.get_links(type_name, object_id, direction, link_type)


@router.get("/types/{type_name}/{object_id}/linked-objects")
def get_linked_objects(
    type_name: str,
    object_id: int,
    link_type: Optional[str] = None,
    direction: str = "both",
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    type_def = ontology_registry.get(type_name)
    if not type_def:
        raise HTTPException(status_code=404, detail=f"Object type '{type_name}' not found")
    service = LinkService(db)
    return service.get_linked_objects(type_name, object_id, link_type, direction)
