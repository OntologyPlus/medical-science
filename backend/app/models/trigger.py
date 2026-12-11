"""
Trigger Engine Data Models.

Provides SQLAlchemy ORM models for the trigger engine:
- Trigger: 触发器定义表
- TriggerEvent: 触发事件记录表
"""
from __future__ import annotations

import enum
from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, relationship
from sqlalchemy.sql import func as sql_func

from app.database import Base


# ──────────────────────────────────────────────
# Enums
# ──────────────────────────────────────────────


class PatternType(str, enum.Enum):
    """
    触发器模式类型。

    - cron: 定时触发（Cron 表达式）
    - webhook: HTTP 事件触发
    - content_match: 内容匹配触发
    - timer: 定时器触发（倒计时）
    - scheduled: 计划任务触发（指定时间）
    - manual: 手动触发
    """
    cron = "cron"
    webhook = "webhook"
    content_match = "content_match"
    timer = "timer"
    scheduled = "scheduled"
    manual = "manual"


class EventStatus(str, enum.Enum):
    """
    触发事件状态。

    - pending: 等待处理
    - processing: 处理中
    - completed: 处理完成
    - failed: 处理失败
    - skipped: 已跳过（被治理策略过滤）
    """
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"
    skipped = "skipped"


# ──────────────────────────────────────────────
# Models
# ──────────────────────────────────────────────


class Trigger(Base):
    """
    触发器定义表。

    存储触发器的元数据和匹配规则。
    当触发器被激活时，会触发指定的工作流或 Agent。

    支持的 pattern_type:
    - cron: pattern_config 包含 {"expression": "0 */2 * * *", "timezone": "Asia/Shanghai"}
    - webhook: pattern_config 包含 {"path": "/hooks/notify", "secret": "optional_secret", "allowed_methods": ["POST"]}
    - content_match: pattern_config 包含 {"field": "title", "pattern": "regex", "case_sensitive": false}
    - timer: pattern_config 包含 {"delay_seconds": 3600}
    - scheduled: pattern_config 包含 {"run_at": "2024-12-01T10:00:00Z"}
    - manual: pattern_config 为空或包含 {"description": "手动触发说明"}
    """

    __tablename__ = "triggers"
    __table_args__ = (
        Index("idx_trigger_pattern_type", "pattern_type"),
        Index("idx_trigger_enabled", "enabled"),
        Index("idx_trigger_created_at", "created_at"),
        Index("idx_trigger_workflow_id", "target_workflow_id"),
        Index("idx_trigger_agent_id", "target_agent_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)

    pattern_type = Column(SAEnum(PatternType), nullable=False)
    pattern_config = Column(LONGTEXT, nullable=False)  # JSON 配置

    target_workflow_id = Column(BigInteger, ForeignKey("workflows.id"), nullable=True)
    target_agent_id = Column(String(255), nullable=True)

    enabled = Column(Boolean, default=True, nullable=False)

    created_at = Column(DateTime, server_default=sql_func.now())
    updated_at = Column(DateTime, server_default=sql_func.now(), onupdate=sql_func.now())

    events: Mapped[List["TriggerEvent"]] = relationship(
        "TriggerEvent", back_populates="trigger", lazy="select", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<Trigger(id={self.id}, name='{self.name}', "
            f"pattern_type={self.pattern_type}, enabled={self.enabled})>"
        )


class TriggerEvent(Base):
    """
    触发事件记录表。

    记录每次触发器被激活的事件，包括事件类型、payload、处理状态和错误信息。
    支持事件治理（去重、限速、递归保护）。
    """

    __tablename__ = "trigger_events"
    __table_args__ = (
        Index("idx_event_trigger_id", "trigger_id"),
        Index("idx_event_status", "status"),
        Index("idx_event_created_at", "created_at"),
        Index("idx_event_processed_at", "processed_at"),
        Index("idx_event_idempotency", "event_type", "idempotency_key"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    trigger_id = Column(BigInteger, ForeignKey("triggers.id"), nullable=False)

    event_type = Column(String(128), nullable=False, index=True)
    idempotency_key = Column(String(255), nullable=True, index=True)

    payload = Column(LONGTEXT, nullable=True)  # JSON payload
    status = Column(SAEnum(EventStatus), default=EventStatus.pending, nullable=False)

    processed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime, server_default=sql_func.now())

    trigger: Mapped["Trigger"] = relationship("Trigger", back_populates="events")

    def __repr__(self) -> str:
        return (
            f"<TriggerEvent(id={self.id}, trigger_id={self.trigger_id}, "
            f"event_type='{self.event_type}', status={self.status})>"
        )

    @property
    def duration_seconds(self) -> Optional[float]:
        """计算事件处理持续时间（秒）。"""
        if self.created_at and self.processed_at:
            delta = self.processed_at - self.created_at
            return delta.total_seconds()
        return None
