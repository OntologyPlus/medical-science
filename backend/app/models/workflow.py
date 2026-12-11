"""
Workflow Engine Data Models.

Provides SQLAlchemy ORM models for the workflow engine:
- Workflow: 工作流定义表
- WorkflowRevision: 工作流版本表
- WorkflowRun: 工作流运行实例
- WorkflowStepRun: 步骤运行记录
- WorkflowPayload: 大 payload 暂存表
"""
from __future__ import annotations

import enum
import uuid as _uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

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
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, relationship
from sqlalchemy.sql import func as sql_func

from app.database import Base


# ──────────────────────────────────────────────
# Enums
# ──────────────────────────────────────────────

class WorkflowStatus(str, enum.Enum):
    """工作流定义状态。"""
    draft = "draft"
    published = "published"
    archived = "archived"
    deleted = "deleted"


class RunStatus(str, enum.Enum):
    """工作流运行实例状态。"""
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"
    paused = "paused"


class StepStatus(str, enum.Enum):
    """步骤运行状态。"""
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    skipped = "skipped"
    collecting = "collecting"


class StepMode(str, enum.Enum):
    """步骤执行模式。"""
    sequential = "sequential"
    conditional = "conditional"
    fan_out = "fan_out"
    collect = "collect"
    action = "action"


# ──────────────────────────────────────────────
# Models
# ──────────────────────────────────────────────

class Workflow(Base):
    """
    工作流定义表。

    存储工作流的元数据和当前版本的 DSL 定义。
    每次发布新版本时会同步创建 WorkflowRevision 记录。
    """

    __tablename__ = "workflows"
    __table_args__ = (
        Index("idx_workflow_status", "status"),
        Index("idx_workflow_created_by", "created_by"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    version = Column(Integer, default=1, nullable=False)
    status = Column(SAEnum(WorkflowStatus), default=WorkflowStatus.draft, nullable=False)
    definition = Column(LONGTEXT, nullable=True)  # JSON DSL 定义
    created_by = Column(String(255), nullable=True, index=True)
    created_at = Column(DateTime, server_default=sql_func.now())
    updated_at = Column(DateTime, server_default=sql_func.now(), onupdate=sql_func.now())

    revisions: Mapped[List["WorkflowRevision"]] = relationship(
        "WorkflowRevision", back_populates="workflow", lazy="select"
    )
    runs: Mapped[List["WorkflowRun"]] = relationship(
        "WorkflowRun", back_populates="workflow", lazy="select"
    )

    def __repr__(self) -> str:
        return f"<Workflow(id={self.id}, name='{self.name}', version={self.version}, status={self.status})>"


class WorkflowRevision(Base):
    """
    工作流版本表。

    保留每次发布的 DSL 定义快照，支持版本回滚和审计追溯。
    """

    __tablename__ = "workflow_revisions"
    __table_args__ = (
        UniqueConstraint("workflow_id", "version", name="uq_revision_workflow_version"),
        Index("idx_revision_workflow_id", "workflow_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    workflow_id = Column(BigInteger, ForeignKey("workflows.id"), nullable=False)
    version = Column(Integer, nullable=False)
    definition = Column(LONGTEXT, nullable=False)  # JSON DSL 定义快照
    created_at = Column(DateTime, server_default=sql_func.now())
    created_by = Column(String(255), nullable=True)

    workflow: Mapped["Workflow"] = relationship("Workflow", back_populates="revisions")

    def __repr__(self) -> str:
        return f"<WorkflowRevision(id={self.id}, workflow_id={self.workflow_id}, version={self.version})>"


class WorkflowRun(Base):
    """
    工作流运行实例。

    每次执行工作流时创建一条记录，跟踪整体运行状态和上下文 payload。
    """

    __tablename__ = "workflow_runs"
    __table_args__ = (
        Index("idx_run_workflow_id", "workflow_id"),
        Index("idx_run_status", "status"),
        Index("idx_run_started_at", "started_at"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    workflow_id = Column(BigInteger, ForeignKey("workflows.id"), nullable=False)
    revision_id = Column(BigInteger, ForeignKey("workflow_revisions.id"), nullable=True)
    status = Column(SAEnum(RunStatus), default=RunStatus.pending, nullable=False)
    payload = Column(LONGTEXT, nullable=True)  # JSON 上下文数据
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=sql_func.now())
    created_by = Column(String(255), nullable=True)
    error_message = Column(Text, nullable=True)

    workflow: Mapped["Workflow"] = relationship("Workflow", back_populates="runs")
    step_runs: Mapped[List["WorkflowStepRun"]] = relationship(
        "WorkflowStepRun", back_populates="run", lazy="select", cascade="all, delete-orphan"
    )
    payloads: Mapped[List["WorkflowPayload"]] = relationship(
        "WorkflowPayload", back_populates="run", lazy="select", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<WorkflowRun(id={self.id}, workflow_id={self.workflow_id}, status={self.status})>"

    @property
    def duration_seconds(self) -> Optional[float]:
        """计算运行持续时间（秒）。"""
        if self.started_at and self.completed_at:
            delta = self.completed_at - self.started_at
            return delta.total_seconds()
        return None


class WorkflowStepRun(Base):
    """
    步骤运行记录。

    记录工作流中每个步骤的执行情况，包括输入/输出、状态、耗时等。
    支持步骤级别的重放。
    """

    __tablename__ = "workflow_step_runs"
    __table_args__ = (
        Index("idx_step_run_run_id", "run_id"),
        Index("idx_step_run_step_index", "run_id", "step_index", unique=True),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, ForeignKey("workflow_runs.id"), nullable=False)
    step_index = Column(Integer, nullable=False)
    step_name = Column(String(255), nullable=True)
    step_mode = Column(SAEnum(StepMode), default=StepMode.sequential, nullable=False)
    status = Column(SAEnum(StepStatus), default=StepStatus.pending, nullable=False)
    input_data = Column(LONGTEXT, nullable=True)   # JSON 输入
    output_data = Column(LONGTEXT, nullable=True)  # JSON 输出
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=0, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=sql_func.now())

    run: Mapped["WorkflowRun"] = relationship("WorkflowRun", back_populates="step_runs")

    def __repr__(self) -> str:
        return f"<WorkflowStepRun(id={self.id}, run_id={self.run_id}, step_index={self.step_index}, status={self.status})>"

    @property
    def duration_seconds(self) -> Optional[float]:
        """计算步骤执行持续时间（秒）。"""
        if self.started_at and self.completed_at:
            delta = self.completed_at - self.started_at
            return delta.total_seconds()
        return None


class WorkflowPayload(Base):
    """
    大 payload 暂存表。

    当步骤的输入/输出数据过大时，溢出到本表存储，
    避免单次查询加载过多数据。支持自动过期清理。
    """

    __tablename__ = "workflow_payloads"
    __table_args__ = (
        Index("idx_payload_run_id", "run_id"),
        Index("idx_payload_run_key", "run_id", "key"),
        Index("idx_payload_expires_at", "expires_at"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, ForeignKey("workflow_runs.id"), nullable=False)
    key = Column(String(255), nullable=False)
    value = Column(LONGTEXT, nullable=False)  # JSON 值
    size_bytes = Column(BigInteger, default=0, nullable=False)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=sql_func.now())

    run: Mapped["WorkflowRun"] = relationship("WorkflowRun", back_populates="payloads")

    def __repr__(self) -> str:
        return f"<WorkflowPayload(id={self.id}, run_id={self.run_id}, key='{self.key}')>"

    def is_expired(self) -> bool:
        """检查 payload 是否已过期。"""
        if self.expires_at is None:
            return False
        return datetime.utcnow() > self.expires_at
