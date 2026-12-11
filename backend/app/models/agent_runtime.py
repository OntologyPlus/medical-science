"""Durable task envelope, evidence and review records for controlled workflows."""
from datetime import datetime
import uuid
from sqlalchemy import Column, String, Integer, BigInteger, DateTime, JSON, Text, UniqueConstraint, Boolean
from app.database import Base


class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (UniqueConstraint("actor_id", "idempotency_key", name="uq_agent_actor_key"),)
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    actor_id = Column(BigInteger, nullable=False, index=True)
    idempotency_key = Column(String(128), nullable=False)
    request_hash = Column(String(64), nullable=False)
    kind = Column(String(40), nullable=False)
    scope_type = Column(String(16), nullable=False)
    scope_id = Column(BigInteger, nullable=False)
    workflow_run_id = Column(BigInteger, nullable=True)
    status = Column(String(24), default="QUEUED", nullable=False, index=True)
    input = Column(JSON, nullable=False)
    context = Column(JSON, nullable=False)
    checkpoint = Column(JSON, nullable=False, default=dict)
    output = Column(JSON, nullable=True)
    error = Column(String(500), nullable=True)
    lease_owner = Column(String(36), nullable=True)
    lease_until = Column(DateTime, nullable=True, index=True)
    deadline = Column(DateTime, nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class AgentEvent(Base):
    __tablename__ = "agent_events"
    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(36), nullable=False, index=True)
    type = Column(String(40), nullable=False)
    data = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ToolInvocation(Base):
    __tablename__ = "agent_tool_invocations"
    __table_args__ = (UniqueConstraint("run_id", "step_key", name="uq_agent_tool_step"),)
    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(36), nullable=False, index=True)
    step_key = Column(String(100), nullable=False)
    tool = Column(String(100), nullable=False)
    version = Column(String(32), nullable=False)
    arguments_hash = Column(String(64), nullable=False)
    status = Column(String(24), nullable=False)
    result = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class AgentReview(Base):
    __tablename__ = "agent_reviews"
    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(36), nullable=False, index=True)
    reviewer_id = Column(BigInteger, nullable=False)
    outcome = Column(String(32), nullable=False)
    reason = Column(Text, nullable=False)
    output_hash = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ClinicalRulePackage(Base):
    __tablename__ = "clinical_rule_packages"
    __table_args__ = (UniqueConstraint("study_id", "version", name="uq_rule_study_version"),)
    id = Column(Integer, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, nullable=False, index=True)
    version = Column(String(64), nullable=False)
    definition = Column(JSON, nullable=False)
    author_id = Column(BigInteger, nullable=False)
    approved_by = Column(BigInteger, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    active = Column(Boolean, default=False, nullable=False)


class CompetitorSnapshot(Base):
    __tablename__ = "competitor_snapshots"
    __table_args__ = (UniqueConstraint("source", "source_key", "content_hash", name="uq_competitor_snapshot"),)
    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String(40), nullable=False)
    source_key = Column(String(100), nullable=False)
    content_hash = Column(String(64), nullable=False)
    content = Column(JSON, nullable=False)
    source_url = Column(String(1000), nullable=False)
    observed_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class AgentSchedule(Base):
    __tablename__ = "agent_schedules"
    id = Column(Integer, primary_key=True, autoincrement=True)
    actor_id = Column(BigInteger, nullable=False)
    kind = Column(String(40), nullable=False)
    scope_type = Column(String(16), nullable=False)
    scope_id = Column(BigInteger, nullable=False)
    input = Column(JSON, nullable=False)
    interval_hours = Column(Integer, nullable=False)
    next_due = Column(DateTime, nullable=False, index=True)
    enabled = Column(Boolean, default=True, nullable=False)
