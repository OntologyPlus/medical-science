"""Audit specifications and AI extraction tasks."""
from sqlalchemy import Column, BigInteger, String, Text, Integer, DateTime, JSON, Index, UniqueConstraint
from sqlalchemy.sql import func

from app.database import Base


class AuditSpecification(Base):
    __tablename__ = "audit_specifications"
    __table_args__ = (
        Index("idx_audit_spec_module", "module"),
        Index("idx_audit_spec_status", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    reference_file_id = Column(BigInteger, nullable=True)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    module = Column(String(10), nullable=False)
    directory_path = Column(String(500), nullable=True)
    file_key = Column(String(255), nullable=True)
    version = Column(String(50), nullable=False, default="v1.0.0")
    status = Column(String(50), default="draft")
    creator = Column(BigInteger, nullable=False)
    creator_name = Column(String(100), nullable=False)
    updater = Column(BigInteger, nullable=True)
    updater_name = Column(String(100), nullable=True)
    effective_time = Column(DateTime, nullable=True)
    source_reference_file_ids = Column(JSON, nullable=True)
    usage_count = Column(Integer, default=0)
    global_key = Column(String(500), nullable=False)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class AuditSpecificationVersion(Base):
    __tablename__ = "audit_specification_versions"
    __table_args__ = (
        UniqueConstraint("specification_id", "version", name="uq_audit_spec_version"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    specification_id = Column(BigInteger, nullable=False, index=True)
    version = Column(String(50), nullable=False)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    status = Column(String(50), nullable=False)
    change_note = Column(String(1000), nullable=True)
    creator = Column(BigInteger, nullable=False)
    creator_name = Column(String(100), nullable=False)
    effective_time = Column(DateTime, nullable=True)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class ExtractTask(Base):
    __tablename__ = "extract_tasks"
    __table_args__ = (
        Index("idx_extract_task_status", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    reference_file_id = Column(BigInteger, nullable=True)
    reference_file_ids = Column(Text, nullable=True)
    mode = Column(String(50), nullable=False, default="single")
    status = Column(String(50), default="PENDING")
    module = Column(String(10), nullable=False)
    directory_path = Column(String(500), nullable=True)
    requested_specification_name = Column(String(255), nullable=False)
    note = Column(String(1000), nullable=True)
    result_specification_id = Column(BigInteger, nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    max_retry_count = Column(Integer, default=3)
    ai_call_record_id = Column(BigInteger, nullable=True)
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    creator = Column(BigInteger, nullable=False)
    creator_name = Column(String(100), nullable=True)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ExtractTaskLog(Base):
    __tablename__ = "extract_task_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    task_id = Column(BigInteger, nullable=False, index=True)
    action = Column(String(100), nullable=False)
    actor = Column(String(100), nullable=False)
    result = Column(String(50), nullable=True)
    detail = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
