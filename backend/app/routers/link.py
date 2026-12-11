from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.link_service import LinkService


router = APIRouter(prefix="/api/links", tags=["links"])


class CreateLinkRequest(BaseModel):
    link_type: str
    source_type: str
    source_id: int
    target_type: str
    target_id: int
    properties: Optional[Dict[str, Any]] = None


class BulkCreateLinksRequest(BaseModel):
    links: List[CreateLinkRequest]


@router.on_event("startup")
def on_startup():
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        service = LinkService(db)
        service.ensure_default_link_types()
    finally:
        db.close()


@router.get("/types")
def list_link_types(db: Session = Depends(get_db)):
    service = LinkService(db)
    return service.list_link_types()


@router.post("")
def create_link(
    req: CreateLinkRequest,
    db: Session = Depends(get_db),
):
    service = LinkService(db)
    try:
        link = service.create_link(
            type_name=req.link_type,
            source_type=req.source_type,
            source_id=req.source_id,
            target_type=req.target_type,
            target_id=req.target_id,
            properties=req.properties,
        )
        return {"id": link.id, "link_type": req.link_type}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/bulk")
def bulk_create_links(
    req: BulkCreateLinksRequest,
    db: Session = Depends(get_db),
):
    service = LinkService(db)
    try:
        links = service.bulk_create_links(
            [l.dict() for l in req.links],
        )
        return {"created": len(links)}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{link_id}")
def delete_link(link_id: int, db: Session = Depends(get_db)):
    service = LinkService(db)
    if not service.delete_link(link_id):
        raise HTTPException(status_code=404, detail="Link not found")
    return {"ok": True}


@router.get("/{object_type}/{object_id}")
def get_object_links(
    object_type: str,
    object_id: int,
    direction: str = "both",
    link_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    service = LinkService(db)
    return service.get_links(object_type, object_id, direction, link_type)


@router.get("/{object_type}/{object_id}/connected")
def get_connected_objects(
    object_type: str,
    object_id: int,
    link_type: Optional[str] = None,
    direction: str = "both",
    db: Session = Depends(get_db),
):
    service = LinkService(db)
    return service.get_linked_objects(object_type, object_id, link_type, direction)
