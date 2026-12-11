"""
Notification Model & Service.

Provides:
- In-app notifications
- Email notification (placeholder)
- Notification preferences
"""
from __future__ import annotations

import enum
from sqlalchemy import Column, BigInteger, String, DateTime, Enum as SAEnum, Text, Boolean, ForeignKey, Index
from sqlalchemy.sql import func

from app.database import Base


class NotificationType(str, enum.Enum):
    safety_alert = "safety_alert"
    enrollment_update = "enrollment_update"
    document_ready = "document_ready"
    review_required = "review_required"
    system = "system"
    monthly_report = "monthly_report"


class NotificationPriority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    urgent = "urgent"


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("idx_notif_user", "user_id", "is_read"),
        Index("idx_notif_type", "type"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    type = Column(SAEnum(NotificationType), nullable=False)
    priority = Column(SAEnum(NotificationPriority), default=NotificationPriority.medium, nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=True)
    link = Column(String(500), nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    read_at = Column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<Notification(id={self.id}, user={self.user_id}, type={self.type.value}, read={self.is_read})>"
