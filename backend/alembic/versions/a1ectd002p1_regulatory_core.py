"""P1: regulatory file tree, audit specifications, compliance audit

Revision ID: a1ectd002p1
Revises: a1ectd001p0
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd002p1"
down_revision: Union[str, None] = "a1ectd001p0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# MySQL utf8mb4: index key max 3072 bytes → prefix long VARCHAR columns
_PATH_INDEX_PREFIX = 191


def _has_table(name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(name)


def _has_index(table: str, index_name: str) -> bool:
    return any(i["name"] == index_name for i in sa.inspect(op.get_bind()).get_indexes(table))


def _create_index_if_missing(table: str, index_name: str, columns: list, **kw) -> None:
    if not _has_index(table, index_name):
        op.create_index(index_name, table, columns, **kw)


def upgrade() -> None:
    if not _has_table("reg_core_files"):
        op.create_table(
            "reg_core_files",
            sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
            sa.Column("submission_id", sa.BigInteger(), nullable=False),
            sa.Column("parent_id", sa.BigInteger(), nullable=False, server_default="0"),
            sa.Column("name", sa.String(255), nullable=False),
            sa.Column("path", sa.String(1000), nullable=False),
            sa.Column("object_type", sa.String(20), nullable=False),
            sa.Column("label", sa.String(50), nullable=True),
            sa.Column("ctd_module", sa.String(10), nullable=True),
            sa.Column("original_name", sa.String(255), nullable=True),
            sa.Column("description", sa.String(1024), nullable=True),
            sa.Column("order_num", sa.Integer(), nullable=True),
            sa.Column("template_file_id", sa.BigInteger(), nullable=True),
            sa.Column("status", sa.Integer(), nullable=True),
            sa.Column("ignored", sa.Boolean(), nullable=True),
            sa.Column("is_virtual", sa.Boolean(), nullable=True),
            sa.Column("task_status", sa.Integer(), nullable=True),
            sa.Column("ai_ctd_section", sa.String(64), nullable=True),
            sa.Column("ai_classification_json", sa.Text(), nullable=True),
            sa.Column("ai_classification_status", sa.String(32), nullable=True),
            sa.Column("ai_classification_at", sa.DateTime(), nullable=True),
            sa.Column("ai_classification_source", sa.String(64), nullable=True),
            sa.Column("deleted", sa.Boolean(), nullable=True),
            sa.Column("created_by", sa.BigInteger(), nullable=True),
            sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
            sa.ForeignKeyConstraint(["submission_id"], ["regulatory_submissions.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("reg_core_files", "idx_reg_file_submission_parent", ["submission_id", "parent_id"])
    _create_index_if_missing(
        "reg_core_files",
        "idx_reg_file_path",
        ["submission_id", "path"],
        mysql_length={"path": _PATH_INDEX_PREFIX},
    )
    _create_index_if_missing("reg_core_files", "ix_reg_core_files_submission_id", ["submission_id"])

    if not _has_table("reg_file_versions"):
        op.create_table(
            "reg_file_versions",
            sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
            sa.Column("submission_id", sa.BigInteger(), nullable=False),
            sa.Column("file_id", sa.BigInteger(), nullable=False),
            sa.Column("version_seq", sa.Integer(), nullable=False),
            sa.Column("version_name", sa.String(100), nullable=True),
            sa.Column("label", sa.String(255), nullable=True),
            sa.Column("change_type", sa.String(20), nullable=True),
            sa.Column("resource_path", sa.String(1000), nullable=False),
            sa.Column("file_size", sa.BigInteger(), nullable=True),
            sa.Column("file_type", sa.String(80), nullable=True),
            sa.Column("content_hash", sa.String(64), nullable=True),
            sa.Column("file_name", sa.String(255), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("is_current_version", sa.Boolean(), nullable=True),
            sa.Column("deleted", sa.Boolean(), nullable=True),
            sa.Column("created_by", sa.BigInteger(), nullable=True),
            sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
            sa.ForeignKeyConstraint(["submission_id"], ["regulatory_submissions.id"]),
            sa.ForeignKeyConstraint(["file_id"], ["reg_core_files.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("reg_file_versions", "idx_reg_file_ver_file_seq", ["file_id", "version_seq"])

    for table_name, cols in [
        ("audit_specifications", [
            sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
            sa.Column("reference_file_id", sa.BigInteger(), nullable=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("module", sa.String(10), nullable=False),
            sa.Column("directory_path", sa.String(500), nullable=True),
            sa.Column("file_key", sa.String(255), nullable=True),
            sa.Column("version", sa.String(50), nullable=False),
            sa.Column("status", sa.String(50), nullable=True),
            sa.Column("creator", sa.BigInteger(), nullable=False),
            sa.Column("creator_name", sa.String(100), nullable=False),
            sa.Column("updater", sa.BigInteger(), nullable=True),
            sa.Column("updater_name", sa.String(100), nullable=True),
            sa.Column("effective_time", sa.DateTime(), nullable=True),
            sa.Column("source_reference_file_ids", sa.JSON(), nullable=True),
            sa.Column("usage_count", sa.Integer(), nullable=True),
            sa.Column("global_key", sa.String(500), nullable=False),
            sa.Column("deleted", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        ]),
    ]:
        if not _has_table(table_name):
            op.create_table(table_name, *cols, sa.PrimaryKeyConstraint("id"))

    if _has_table("ectd_modules"):
        insp = sa.inspect(op.get_bind())
        ectd_cols = {c["name"] for c in insp.get_columns("ectd_modules")}
        if "migrated_file_id" not in ectd_cols:
            op.add_column("ectd_modules", sa.Column("migrated_file_id", sa.BigInteger(), nullable=True))
            op.create_foreign_key(
                "fk_ectd_modules_migrated_file", "ectd_modules", "reg_core_files",
                ["migrated_file_id"], ["id"],
            )

    if not _has_table("audit_specification_versions"):
        op.create_table(
            "audit_specification_versions",
            sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("specification_id", sa.BigInteger(), nullable=False),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("change_note", sa.String(1000), nullable=True),
        sa.Column("creator", sa.BigInteger(), nullable=False),
        sa.Column("creator_name", sa.String(100), nullable=False),
        sa.Column("effective_time", sa.DateTime(), nullable=True),
        sa.Column("deleted", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("specification_id", "version", name="uq_audit_spec_version"),
        )

    if not _has_table("extract_tasks"):
        op.create_table(
            "extract_tasks",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("reference_file_id", sa.BigInteger(), nullable=True),
        sa.Column("reference_file_ids", sa.Text(), nullable=True),
        sa.Column("mode", sa.String(50), nullable=False),
        sa.Column("status", sa.String(50), nullable=True),
        sa.Column("module", sa.String(10), nullable=False),
        sa.Column("directory_path", sa.String(500), nullable=True),
        sa.Column("requested_specification_name", sa.String(255), nullable=False),
        sa.Column("note", sa.String(1000), nullable=True),
        sa.Column("result_specification_id", sa.BigInteger(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=True),
        sa.Column("max_retry_count", sa.Integer(), nullable=True),
        sa.Column("ai_call_record_id", sa.BigInteger(), nullable=True),
        sa.Column("start_time", sa.DateTime(), nullable=True),
        sa.Column("end_time", sa.DateTime(), nullable=True),
        sa.Column("creator", sa.BigInteger(), nullable=False),
        sa.Column("creator_name", sa.String(100), nullable=True),
        sa.Column("deleted", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        )

    if not _has_table("extract_task_logs"):
        op.create_table(
            "extract_task_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("task_id", sa.BigInteger(), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("actor", sa.String(100), nullable=False),
        sa.Column("result", sa.String(50), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        )

    if not _has_table("compliance_audit_runs"):
        op.create_table(
            "compliance_audit_runs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("specification_id", sa.BigInteger(), nullable=True),
        sa.Column("specification_version", sa.String(64), nullable=True),
        sa.Column("scope_directory_id", sa.BigInteger(), nullable=True),
        sa.Column("status", sa.String(32), nullable=True),
        sa.Column("initiated_by", sa.BigInteger(), nullable=False),
        sa.Column("initiator_name", sa.String(128), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("issue_count", sa.Integer(), nullable=True),
        sa.Column("high_risk_count", sa.Integer(), nullable=True),
        sa.Column("ai_call_record_id", sa.BigInteger(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("deleted", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        )

    if not _has_table("compliance_audit_report_versions"):
        op.create_table(
            "compliance_audit_report_versions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=True),
        sa.Column("title", sa.String(512), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        )

    if not _has_table("compliance_audit_report_sections"):
        op.create_table(
            "compliance_audit_report_sections",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("version_id", sa.BigInteger(), nullable=False),
        sa.Column("section_key", sa.String(64), nullable=False),
        sa.Column("section_title", sa.String(256), nullable=True),
        sa.Column("content_json", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        )

    if not _has_table("gap_report_records"):
        op.create_table(
            "gap_report_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("ctd_module", sa.String(10), nullable=False),
        sa.Column("status", sa.String(20), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("markdown_url", sa.String(512), nullable=True),
        sa.Column("word_url", sa.String(512), nullable=True),
        sa.Column("markdown_content", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("ai_call_record_id", sa.BigInteger(), nullable=True),
        sa.Column("deleted", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )


def downgrade() -> None:
    for t in [
        "gap_report_records", "compliance_audit_report_sections",
        "compliance_audit_report_versions", "compliance_audit_runs",
        "extract_task_logs", "extract_tasks", "audit_specification_versions",
        "audit_specifications", "reg_file_versions", "reg_core_files",
    ]:
        op.drop_table(t)
    try:
        op.drop_constraint("fk_ectd_modules_migrated_file", "ectd_modules", type_="foreignkey")
        op.drop_column("ectd_modules", "migrated_file_id")
    except Exception:
        pass
