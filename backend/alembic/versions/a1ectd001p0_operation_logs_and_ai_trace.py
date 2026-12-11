"""P0: operation_logs, operation_log_items, ai_call_records

Revision ID: a1ectd001p0
Revises: 37c2b47f6ad3
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd001p0"
down_revision: Union[str, None] = "37c2b47f6ad3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "operation_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("user_name", sa.String(50), nullable=True),
        sa.Column("operation_type", sa.String(50), nullable=False),
        sa.Column("event_category", sa.String(64), nullable=True),
        sa.Column("event_name", sa.String(128), nullable=True),
        sa.Column("operation_result", sa.String(32), nullable=True),
        sa.Column("target_type", sa.String(64), nullable=True),
        sa.Column("target_id", sa.BigInteger(), nullable=True),
        sa.Column("target_name", sa.String(512), nullable=True),
        sa.Column("target_path", sa.String(2048), nullable=True),
        sa.Column("target_version_id", sa.BigInteger(), nullable=True),
        sa.Column("source_module", sa.String(64), nullable=True),
        sa.Column("source_page", sa.String(128), nullable=True),
        sa.Column("operation_mode", sa.String(32), nullable=True),
        sa.Column("batch_id", sa.String(64), nullable=True),
        sa.Column("total_count", sa.Integer(), nullable=True),
        sa.Column("success_count", sa.Integer(), nullable=True),
        sa.Column("failed_count", sa.Integer(), nullable=True),
        sa.Column("cancelled_count", sa.Integer(), nullable=True),
        sa.Column("task_id", sa.BigInteger(), nullable=True),
        sa.Column("process_instance_id", sa.String(128), nullable=True),
        sa.Column("business_history_id", sa.BigInteger(), nullable=True),
        sa.Column("before_data", sa.JSON(), nullable=True),
        sa.Column("after_data", sa.JSON(), nullable=True),
        sa.Column("change_summary", sa.String(2000), nullable=True),
        sa.Column("error_code", sa.String(128), nullable=True),
        sa.Column("error_message", sa.String(2000), nullable=True),
        sa.Column("trace_id", sa.String(128), nullable=True),
        sa.Column("idempotency_key", sa.String(255), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("retry_of_log_id", sa.BigInteger(), nullable=True),
        sa.Column("operator_role", sa.String(255), nullable=True),
        sa.Column("operator_dept", sa.String(255), nullable=True),
        sa.Column("channel", sa.String(32), nullable=True),
        sa.Column("operation_desc", sa.String(500), nullable=True),
        sa.Column("ip_address", sa.String(50), nullable=True),
        sa.Column("project_id", sa.BigInteger(), nullable=True),
        sa.Column("submission_id", sa.BigInteger(), nullable=True),
        sa.Column("file_id", sa.BigInteger(), nullable=True),
        sa.Column("notebook_id", sa.BigInteger(), nullable=True),
        sa.Column("operation_params", sa.JSON(), nullable=True),
        sa.Column("cost_time", sa.Integer(), nullable=True),
        sa.Column("create_by", sa.BigInteger(), nullable=True),
        sa.Column("create_time", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("update_by", sa.BigInteger(), nullable=True),
        sa.Column("update_time", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_operation_log_idempotency"),
    )
    op.create_index("idx_oplog_user_time", "operation_logs", ["user_id", "create_time"])
    op.create_index("idx_oplog_submission_time", "operation_logs", ["submission_id", "create_time"])
    op.create_index("idx_oplog_type_time", "operation_logs", ["operation_type", "create_time"])
    op.create_index("idx_oplog_target", "operation_logs", ["target_type", "target_id"])
    op.create_index("idx_oplog_trace", "operation_logs", ["trace_id"])
    op.create_index("idx_oplog_batch", "operation_logs", ["batch_id"])
    op.create_index("ix_operation_logs_user_id", "operation_logs", ["user_id"])
    op.create_index("ix_operation_logs_project_id", "operation_logs", ["project_id"])
    op.create_index("ix_operation_logs_submission_id", "operation_logs", ["submission_id"])
    op.create_index("ix_operation_logs_file_id", "operation_logs", ["file_id"])
    op.create_index("ix_operation_logs_notebook_id", "operation_logs", ["notebook_id"])

    op.create_table(
        "operation_log_items",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("log_id", sa.BigInteger(), nullable=False),
        sa.Column("item_no", sa.Integer(), nullable=False),
        sa.Column("target_type", sa.String(64), nullable=False),
        sa.Column("target_id", sa.BigInteger(), nullable=True),
        sa.Column("target_name", sa.String(512), nullable=True),
        sa.Column("target_path", sa.String(2048), nullable=True),
        sa.Column("operation_result", sa.String(32), nullable=False),
        sa.Column("before_data", sa.JSON(), nullable=True),
        sa.Column("after_data", sa.JSON(), nullable=True),
        sa.Column("error_code", sa.String(128), nullable=True),
        sa.Column("error_message", sa.String(2000), nullable=True),
        sa.Column("business_ref_type", sa.String(64), nullable=True),
        sa.Column("business_ref_id", sa.BigInteger(), nullable=True),
        sa.Column("deleted", sa.Integer(), nullable=True),
        sa.Column("create_time", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("update_time", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("log_id", "item_no", name="uq_oplog_item_log_no"),
    )
    op.create_index("idx_oplog_item_log_result", "operation_log_items", ["log_id", "operation_result"])
    op.create_index("ix_operation_log_items_log_id", "operation_log_items", ["log_id"])

    op.create_table(
        "ai_call_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_type", sa.String(64), nullable=True),
        sa.Column("run_id", sa.BigInteger(), nullable=True),
        sa.Column("session_id", sa.String(64), nullable=True),
        sa.Column("agent_id", sa.String(64), nullable=True),
        sa.Column("workspace_id", sa.String(128), nullable=True),
        sa.Column("skill_id", sa.String(128), nullable=True),
        sa.Column("skill_version", sa.String(64), nullable=True),
        sa.Column("prompt_version", sa.String(64), nullable=True),
        sa.Column("model", sa.String(128), nullable=True),
        sa.Column("request_summary", sa.String(1024), nullable=True),
        sa.Column("status", sa.String(32), nullable=True),
        sa.Column("error_message", sa.String(1024), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("raw_event_log", sa.Text(), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("create_time", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("update_time", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ai_call_run", "ai_call_records", ["run_type", "run_id"])
    op.create_index("idx_ai_call_status_time", "ai_call_records", ["status", "started_at"])


def downgrade() -> None:
    op.drop_table("ai_call_records")
    op.drop_table("operation_log_items")
    op.drop_table("operation_logs")
