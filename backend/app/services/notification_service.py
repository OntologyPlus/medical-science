"""
Notification Service.
"""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import and_, desc
from sqlalchemy.orm import Session

from app.models.notification import Notification, NotificationType, NotificationPriority

logger = logging.getLogger(__name__)


class NotificationService:
    """通知服务"""

    def create(
        self,
        db: Session,
        user_id: int,
        type: NotificationType,
        title: str,
        message: Optional[str] = None,
        link: Optional[str] = None,
        priority: NotificationPriority = NotificationPriority.medium,
    ) -> Notification:
        notif = Notification(
            user_id=user_id,
            type=type,
            priority=priority,
            title=title,
            message=message,
            link=link,
        )
        db.add(notif)
        db.flush()
        return notif

    def create_broadcast(
        self,
        db: Session,
        type: NotificationType,
        title: str,
        message: Optional[str] = None,
        link: Optional[str] = None,
        priority: NotificationPriority = NotificationPriority.medium,
        user_ids: Optional[list[int]] = None,
    ) -> int:
        """向多个用户广播通知"""
        if not user_ids:
            return 0

        count = 0
        for uid in user_ids:
            self.create(db, uid, type, title, message, link, priority)
            count += 1

        db.flush()
        return count

    def get_unread(self, db: Session, user_id: int, limit: int = 20) -> list[Notification]:
        return (
            db.query(Notification)
            .filter(and_(Notification.user_id == user_id, Notification.is_read == False))
            .order_by(desc(Notification.created_at))
            .limit(limit)
            .all()
        )

    def get_all(self, db: Session, user_id: int, limit: int = 50, offset: int = 0) -> tuple[list[Notification], int]:
        query = db.query(Notification).filter(Notification.user_id == user_id)
        total = query.count()
        notifs = query.order_by(desc(Notification.created_at)).offset(offset).limit(limit).all()
        return notifs, total

    def mark_read(self, db: Session, notification_id: int, user_id: int) -> Optional[Notification]:
        notif = db.query(Notification).filter(
            and_(Notification.id == notification_id, Notification.user_id == user_id)
        ).first()
        if notif and not notif.is_read:
            notif.is_read = True
            notif.read_at = func.now()
            db.flush()
        return notif

    def mark_all_read(self, db: Session, user_id: int) -> int:
        result = db.query(Notification).filter(
            and_(Notification.user_id == user_id, Notification.is_read == False)
        ).update({"is_read": True})
        db.flush()
        return result

    def get_unread_count(self, db: Session, user_id: int) -> int:
        return db.query(Notification).filter(
            and_(Notification.user_id == user_id, Notification.is_read == False)
        ).count()


notification_service = NotificationService()
