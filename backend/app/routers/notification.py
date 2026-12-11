"""
Notification Router.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.services.notification_service import notification_service
from app.routers.auth import _get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("", summary="获取通知列表")
def list_notifications(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    notifs, total = notification_service.get_all(db, user.id, limit, offset)
    return {
        "total": total,
        "items": [
            {
                "id": n.id,
                "type": n.type.value,
                "priority": n.priority.value,
                "title": n.title,
                "message": n.message,
                "link": n.link,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in notifs
        ],
    }


@router.get("/unread", summary="获取未读通知")
def list_unread(
    limit: int = Query(20, ge=1, le=50),
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    notifs = notification_service.get_unread(db, user.id, limit)
    return [
        {
            "id": n.id,
            "type": n.type.value,
            "priority": n.priority.value,
            "title": n.title,
            "message": n.message,
            "link": n.link,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
        for n in notifs
    ]


@router.get("/unread-count", summary="获取未读通知数量")
def unread_count(
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    count = notification_service.get_unread_count(db, user.id)
    return {"count": count}


@router.post("/{notification_id}/read", summary="标记已读")
def mark_read(
    notification_id: int,
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    notif = notification_service.mark_read(db, notification_id, user.id)
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"message": "Marked as read"}


@router.post("/read-all", summary="全部标记已读")
def mark_all_read(
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    count = notification_service.mark_all_read(db, user.id)
    return {"message": f"Marked {count} notifications as read"}
