"""Production-grade operation audit logs (ectd sys_operation_log inspired)."""
from sqlalchemy import (
    Column, BigInteger, String, Text, Integer, DateTime, JSON, Index, UniqueConstraint,
)
from sqlalchemy.sql import func

from app.database import Base


class OperationLog(Base):
    __tablename__ = "operation_logs"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_operation_log_idempotency"),
        Index("idx_oplog_user_time", "user_id", "create_time"),
        Index("idx_oplog_submission_time", "submission_id", "create_time"),
        Index("idx_oplog_type_time", "operation_type", "create_time"),
        Index("idx_oplog_target", "target_type", "target_id"),
        Index("idx_oplog_trace", "trace_id"),
        Index("idx_oplog_batch", "batch_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    user_name = Column(String(50), nullable=True)
    operation_type = Column(String(50), nullable=False)
    event_category = Column(String(64), nullable=True)
    event_name = Column(String(128), nullable=True)
    operation_result = Column(String(32), nullable=True)
    target_type = Column(String(64), nullable=True)
    target_id = Column(BigInteger, nullable=True)
    target_name = Column(String(512), nullable=True)
    target_path = Column(String(2048), nullable=True)
    target_version_id = Column(BigInteger, nullable=True)
    source_module = Column(String(64), nullable=True)
    source_page = Column(String(128), nullable=True)
    operation_mode = Column(String(32), nullable=True)
    batch_id = Column(String(64), nullable=True)
    total_count = Column(Integer, nullable=True)
    success_count = Column(Integer, nullable=True)
    failed_count = Column(Integer, nullable=True)
    cancelled_count = Column(Integer, nullable=True)
    task_id = Column(BigInteger, nullable=True)
    process_instance_id = Column(String(128), nullable=True)
    business_history_id = Column(BigInteger, nullable=True)
    before_data = Column(JSON, nullable=True)
    after_data = Column(JSON, nullable=True)
    change_summary = Column(String(2000), nullable=True)
    error_code = Column(String(128), nullable=True)
    error_message = Column(String(2000), nullable=True)
    trace_id = Column(String(128), nullable=True)
    idempotency_key = Column(String(255), nullable=True)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    retry_of_log_id = Column(BigInteger, nullable=True)
    operator_role = Column(String(255), nullable=True)
    operator_dept = Column(String(255), nullable=True)
    channel = Column(String(32), nullable=True, default="USER")
    operation_desc = Column(String(500), nullable=True)
    ip_address = Column(String(50), nullable=True)
    project_id = Column(BigInteger, nullable=True, index=True)
    submission_id = Column(BigInteger, nullable=True, index=True)
    file_id = Column(BigInteger, nullable=True, index=True)
    notebook_id = Column(BigInteger, nullable=True, index=True)
    operation_params = Column(JSON, nullable=True)
    cost_time = Column(Integer, nullable=True)
    create_by = Column(BigInteger, nullable=True)
    create_time = Column(DateTime, server_default=func.now())
    update_by = Column(BigInteger, nullable=True)
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Hash chain for tamper detection: record_hash covers this row's own
    # content, prev_hash links to the previous row's record_hash. Recomputing
    # the chain and comparing against stored hashes reveals whether any row
    # was altered or deleted out of band after being written.
    prev_hash = Column(String(64), nullable=True)
    record_hash = Column(String(64), nullable=True)


class OperationLogItem(Base):
    __tablename__ = "operation_log_items"
    __table_args__ = (
        UniqueConstraint("log_id", "item_no", name="uq_oplog_item_log_no"),
        Index("idx_oplog_item_log_result", "log_id", "operation_result"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    log_id = Column(BigInteger, nullable=False, index=True)
    item_no = Column(Integer, nullable=False)
    target_type = Column(String(64), nullable=False)
    target_id = Column(BigInteger, nullable=True)
    target_name = Column(String(512), nullable=True)
    target_path = Column(String(2048), nullable=True)
    operation_result = Column(String(32), nullable=False)
    before_data = Column(JSON, nullable=True)
    after_data = Column(JSON, nullable=True)
    error_code = Column(String(128), nullable=True)
    error_message = Column(String(2000), nullable=True)
    business_ref_type = Column(String(64), nullable=True)
    business_ref_id = Column(BigInteger, nullable=True)
    deleted = Column(Integer, default=0)
    create_time = Column(DateTime, server_default=func.now())
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now())
