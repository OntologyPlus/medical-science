"""Unified AI call tracing for LLM, workflow, compliance, and triage."""
from sqlalchemy import Column, BigInteger, String, Text, DateTime, Index, Integer, Float
from sqlalchemy.sql import func

from app.database import Base


class AiCallRecord(Base):
    __tablename__ = "ai_call_records"
    __table_args__ = (
        Index("idx_ai_call_run", "run_type", "run_id"),
        Index("idx_ai_call_status_time", "status", "started_at"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_type = Column(String(64), nullable=True)
    run_id = Column(BigInteger, nullable=True)
    session_id = Column(String(64), nullable=True)
    agent_id = Column(String(64), nullable=True)
    workspace_id = Column(String(128), nullable=True)
    skill_id = Column(String(128), nullable=True)
    skill_version = Column(String(64), nullable=True)
    prompt_version = Column(String(64), nullable=True)
    model = Column(String(128), nullable=True)
    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=True)
    cost = Column(Float, nullable=True)
    cost_currency = Column(String(8), nullable=True)
    request_summary = Column(String(1024), nullable=True)
    status = Column(String(32), nullable=True)
    error_message = Column(String(1024), nullable=True)
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    raw_event_log = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    create_time = Column(DateTime, server_default=func.now())
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now())
