"""P2: AI check, review process, triage workflow tables

Revision ID: a1ectd003p2
Revises: a1ectd002p1
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd003p2"
down_revision: Union[str, None] = "a1ectd002p1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ai_check_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=True),
        sa.Column("file_id", sa.BigInteger(), nullable=True),
        sa.Column("file_name", sa.String(255), nullable=True),
        sa.Column("version_seq", sa.Integer(), nullable=True),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("check_mode", sa.String(32), nullable=True),
        sa.Column("check_content", sa.Text(), nullable=True),
        sa.Column("ai_model", sa.String(32), nullable=True),
        sa.Column("remarks", sa.String(512), nullable=True),
        sa.Column("check_result", sa.String(80), nullable=True),
        sa.Column("issues", sa.Text(), nullable=True),
        sa.Column("check_status", sa.String(32), server_default="pending", nullable=True),
        sa.Column("check_scope", sa.String(20), server_default="single", nullable=True),
        sa.Column("composite_folder_id", sa.BigInteger(), nullable=True),
        sa.Column("composite_files_json", sa.Text(), nullable=True),
        sa.Column("composite_signature", sa.String(512), nullable=True),
        sa.Column("ai_call_record_id", sa.BigInteger(), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ai_check_submission", "ai_check_records", ["submission_id", "check_status"])
    op.create_index("idx_ai_check_file", "ai_check_records", ["file_id"])
    op.create_index("ix_ai_check_records_submission_id", "ai_check_records", ["submission_id"])

    op.create_table(
        "ai_check_record_edit_histories",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.BigInteger(), nullable=True),
        sa.Column("submission_id", sa.BigInteger(), nullable=True),
        sa.Column("ai_check_record_id", sa.BigInteger(), nullable=False),
        sa.Column("issues_before", sa.Text(), nullable=True),
        sa.Column("issues_after", sa.Text(), nullable=True),
        sa.Column("reason", sa.String(200), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ai_check_edit_record", "ai_check_record_edit_histories", ["ai_check_record_id", "created_at"])
    op.create_index("ix_ai_check_record_edit_histories_ai_check_record_id", "ai_check_record_edit_histories", ["ai_check_record_id"])

    op.create_table(
        "review_processes",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("project_id", sa.BigInteger(), nullable=True),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("module", sa.String(10), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("risk_resource_id", sa.BigInteger(), nullable=True),
        sa.Column("review_stage", sa.String(50), nullable=False),
        sa.Column("stage_status", sa.Integer(), server_default="0", nullable=True),
        sa.Column("status", sa.Integer(), server_default="0", nullable=True),
        sa.Column("submit_times", sa.Integer(), server_default="0", nullable=True),
        sa.Column("latest_review_time", sa.DateTime(), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_review_processes_submission_id", "review_processes", ["submission_id"])

    op.create_table(
        "review_process_reviewers",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("process_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("reviewer_id", sa.BigInteger(), nullable=False),
        sa.Column("reviewer_name", sa.String(100), nullable=True),
        sa.Column("review_stage", sa.String(50), nullable=False),
        sa.Column("level", sa.Integer(), server_default="1", nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_review_reviewer", "review_process_reviewers", ["reviewer_id", "review_stage"])
    op.create_index("ix_review_process_reviewers_process_id", "review_process_reviewers", ["process_id"])
    op.create_index("ix_review_process_reviewers_submission_id", "review_process_reviewers", ["submission_id"])

    op.create_table(
        "review_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("process_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("review_stage", sa.String(20), nullable=False),
        sa.Column("reviewer_id", sa.BigInteger(), nullable=True),
        sa.Column("reviewer_name", sa.String(50), nullable=True),
        sa.Column("review_result", sa.String(20), nullable=True),
        sa.Column("status", sa.Integer(), nullable=True),
        sa.Column("review_comment", sa.Text(), nullable=True),
        sa.Column("review_time", sa.DateTime(), nullable=True),
        sa.Column("review_details", sa.Text(), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_review_records_process_id", "review_records", ["process_id"])
    op.create_index("ix_review_records_submission_id", "review_records", ["submission_id"])

    op.create_table(
        "file_review_details",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("process_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("file_id", sa.BigInteger(), nullable=False),
        sa.Column("review_status", sa.Integer(), server_default="0", nullable=True),
        sa.Column("reviewer_id", sa.BigInteger(), nullable=True),
        sa.Column("reviewer_name", sa.String(20), nullable=True),
        sa.Column("review_comment", sa.Text(), nullable=True),
        sa.Column("valid", sa.Integer(), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_file_review_file", "file_review_details", ["file_id", "deleted"])
    op.create_index("ix_file_review_details_process_id", "file_review_details", ["process_id"])
    op.create_index("ix_file_review_details_submission_id", "file_review_details", ["submission_id"])

    op.create_table(
        "triage_runs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_no", sa.String(64), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("project_name_snapshot", sa.String(256), nullable=False),
        sa.Column("scope_type", sa.String(32), server_default="DIRECTORY", nullable=True),
        sa.Column("directory_id", sa.BigInteger(), nullable=False),
        sa.Column("directory_name_snapshot", sa.String(512), nullable=False),
        sa.Column("directory_path_snapshot", sa.String(2048), nullable=False),
        sa.Column("module_code", sa.String(32), nullable=False),
        sa.Column("scope_mode", sa.String(32), nullable=False),
        sa.Column("version_no", sa.Integer(), server_default="1", nullable=False),
        sa.Column("change_type", sa.String(32), server_default="INITIAL", nullable=True),
        sa.Column("parent_run_id", sa.BigInteger(), nullable=True),
        sa.Column("source_compliance_run_id", sa.BigInteger(), nullable=True),
        sa.Column("specification_id", sa.BigInteger(), nullable=True),
        sa.Column("specification_version", sa.String(64), nullable=True),
        sa.Column("status", sa.String(32), server_default="DRAFT", nullable=True),
        sa.Column("initiator_id", sa.BigInteger(), nullable=False),
        sa.Column("initiator_name_snapshot", sa.String(128), nullable=False),
        sa.Column("initiated_at", sa.DateTime(), nullable=True),
        sa.Column("closed_by", sa.BigInteger(), nullable=True),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("close_reason", sa.Text(), nullable=True),
        sa.Column("issue_total", sa.Integer(), server_default="0", nullable=True),
        sa.Column("open_issue_count", sa.Integer(), server_default="0", nullable=True),
        sa.Column("high_risk_open_count", sa.Integer(), server_default="0", nullable=True),
        sa.Column("lock_version", sa.Integer(), server_default="0", nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_no", name="uk_triage_run_no"),
    )
    op.create_index("idx_triage_run_submission", "triage_runs", ["submission_id", "status"])
    op.create_index("ix_triage_runs_submission_id", "triage_runs", ["submission_id"])

    op.create_table(
        "triage_scope_items",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("item_type", sa.String(32), nullable=False),
        sa.Column("core_file_id", sa.BigInteger(), nullable=True),
        sa.Column("file_version_id", sa.BigInteger(), nullable=True),
        sa.Column("file_version_seq", sa.Integer(), nullable=True),
        sa.Column("item_name_snapshot", sa.String(512), nullable=False),
        sa.Column("item_path_snapshot", sa.String(2048), nullable=False),
        sa.Column("file_name_snapshot", sa.String(512), nullable=True),
        sa.Column("content_hash_snapshot", sa.String(128), nullable=True),
        sa.Column("included", sa.Boolean(), server_default=sa.text("1"), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_triage_scope_run", "triage_scope_items", ["run_id"])
    op.create_index("ix_triage_scope_items_run_id", "triage_scope_items", ["run_id"])

    op.create_table(
        "triage_issues",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("directory_id", sa.BigInteger(), nullable=False),
        sa.Column("module_code", sa.String(32), nullable=False),
        sa.Column("issue_no", sa.String(64), nullable=True),
        sa.Column("external_key", sa.String(64), nullable=True),
        sa.Column("ab_category", sa.String(16), nullable=True),
        sa.Column("stable_source_key", sa.String(512), nullable=True),
        sa.Column("stable_source_hash", sa.String(64), nullable=True),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("professional_domain", sa.String(32), nullable=False),
        sa.Column("ctd_chapter", sa.String(128), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False),
        sa.Column("risk_level_p", sa.String(8), nullable=True),
        sa.Column("include_in_gap", sa.Boolean(), nullable=True),
        sa.Column("risk_reason", sa.Text(), nullable=False),
        sa.Column("ai_confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("ai_model", sa.String(128), nullable=True),
        sa.Column("ai_skill_id", sa.String(128), nullable=True),
        sa.Column("triage_type", sa.String(16), nullable=True),
        sa.Column("triage_reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), server_default="PENDING_CONFIRM", nullable=True),
        sa.Column("current_handler_id", sa.BigInteger(), nullable=True),
        sa.Column("current_handler_name", sa.String(128), nullable=True),
        sa.Column("meeting_required", sa.Boolean(), server_default=sa.text("0"), nullable=True),
        sa.Column("confirmed_by", sa.BigInteger(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.Column("closed_by", sa.BigInteger(), nullable=True),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("close_reason", sa.Text(), nullable=True),
        sa.Column("reopen_count", sa.Integer(), server_default="0", nullable=True),
        sa.Column("lock_version", sa.Integer(), server_default="0", nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("issue_no", name="uk_triage_issue_no"),
    )
    op.create_index("idx_triage_issue_submission", "triage_issues", ["submission_id", "status"])
    op.create_index("ix_triage_issues_run_id", "triage_issues", ["run_id"])
    op.create_index("ix_triage_issues_submission_id", "triage_issues", ["submission_id"])

    op.create_table(
        "triage_issue_files",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("issue_id", sa.BigInteger(), nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("relation_type", sa.String(32), nullable=False),
        sa.Column("core_file_id", sa.BigInteger(), nullable=True),
        sa.Column("file_version_id", sa.BigInteger(), nullable=True),
        sa.Column("file_name_snapshot", sa.String(512), nullable=False),
        sa.Column("file_path_snapshot", sa.String(2048), nullable=False),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("0"), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_triage_issue_files_issue_id", "triage_issue_files", ["issue_id"])

    op.create_table(
        "triage_issue_relations",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("source_issue_id", sa.BigInteger(), nullable=False),
        sa.Column("target_issue_id", sa.BigInteger(), nullable=False),
        sa.Column("relation_type", sa.String(32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("confirmed_by", sa.BigInteger(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=False),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_issue_id", "target_issue_id", "relation_type", name="uk_triage_issue_relation"),
    )

    op.create_table(
        "triage_tasks",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("directory_id", sa.BigInteger(), nullable=False),
        sa.Column("issue_id", sa.BigInteger(), nullable=False),
        sa.Column("task_no", sa.String(64), nullable=False),
        sa.Column("task_name", sa.String(512), nullable=False),
        sa.Column("triage_type_snapshot", sa.String(16), nullable=False),
        sa.Column("professional_domain", sa.String(32), nullable=False),
        sa.Column("treatment_requirement", sa.Text(), nullable=False),
        sa.Column("deliverable_requirement", sa.Text(), nullable=False),
        sa.Column("acceptance_criteria", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), server_default="PENDING", nullable=True),
        sa.Column("current_handler_id", sa.BigInteger(), nullable=True),
        sa.Column("lock_version", sa.Integer(), server_default="0", nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_triage_task_issue", "triage_tasks", ["issue_id"])

    op.create_table(
        "triage_task_actors",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("task_id", sa.BigInteger(), nullable=False),
        sa.Column("actor_id", sa.BigInteger(), nullable=False),
        sa.Column("actor_name", sa.String(128), nullable=True),
        sa.Column("actor_role", sa.String(64), nullable=True),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("0"), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_triage_task_actors_task_id", "triage_task_actors", ["task_id"])

    op.create_table(
        "triage_histories",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("issue_id", sa.BigInteger(), nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("from_status", sa.String(32), nullable=True),
        sa.Column("to_status", sa.String(32), nullable=True),
        sa.Column("operator_id", sa.BigInteger(), nullable=False),
        sa.Column("operator_name", sa.String(128), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("payload_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_triage_history_issue", "triage_histories", ["issue_id"])
    op.create_index("ix_triage_histories_issue_id", "triage_histories", ["issue_id"])

    op.create_table(
        "triage_evidences",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("issue_id", sa.BigInteger(), nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("evidence_type", sa.String(32), nullable=False),
        sa.Column("title", sa.String(512), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("file_version_id", sa.BigInteger(), nullable=True),
        sa.Column("resource_path", sa.String(1024), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_triage_evidences_issue_id", "triage_evidences", ["issue_id"])

    op.create_table(
        "triage_directory_findings",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("directory_id", sa.BigInteger(), nullable=False),
        sa.Column("stable_finding_key", sa.String(512), nullable=False),
        sa.Column("finding_type", sa.String(32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=True),
        sa.Column("ai_confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("promoted_issue_id", sa.BigInteger(), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_triage_finding_run", "triage_directory_findings", ["run_id"])

    op.create_table(
        "triage_gate_checks",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("gate_code", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), server_default="PENDING", nullable=True),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("checked_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_triage_gate_checks_run_id", "triage_gate_checks", ["run_id"])

    op.create_table(
        "triage_ai_jobs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("job_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), server_default="PENDING", nullable=True),
        sa.Column("ai_call_record_id", sa.BigInteger(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_triage_ai_jobs_run_id", "triage_ai_jobs", ["run_id"])

    op.create_table(
        "triage_ai_node_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("job_id", sa.BigInteger(), nullable=False),
        sa.Column("node_key", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=True),
        sa.Column("input_summary", sa.Text(), nullable=True),
        sa.Column("output_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_triage_ai_node_records_job_id", "triage_ai_node_records", ["job_id"])

    op.create_table(
        "triage_meeting_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("meeting_no", sa.String(64), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("meeting_type", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), server_default="DRAFT", nullable=True),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("held_at", sa.DateTime(), nullable=True),
        sa.Column("host_name", sa.String(128), nullable=True),
        sa.Column("scope_level", sa.String(16), nullable=True),
        sa.Column("module_codes_json", sa.Text(), nullable=True),
        sa.Column("decision_code", sa.String(64), nullable=True),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("confirmed_by", sa.BigInteger(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.Column("compliance_audit_run_id", sa.BigInteger(), nullable=True),
        sa.Column("material_frozen_at", sa.DateTime(), nullable=True),
        sa.Column("lock_version", sa.Integer(), server_default="0", nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("meeting_no", name="uk_triage_meeting_no"),
    )
    op.create_index("ix_triage_meeting_records_submission_id", "triage_meeting_records", ["submission_id"])

    op.create_table(
        "triage_meeting_issues",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("meeting_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("issue_id", sa.BigInteger(), nullable=False),
        sa.Column("primary_issue", sa.Boolean(), server_default=sa.text("0"), nullable=True),
        sa.Column("issue_no_snapshot", sa.String(64), nullable=False),
        sa.Column("risk_level_snapshot", sa.String(16), nullable=True),
        sa.Column("run_id_snapshot", sa.BigInteger(), nullable=False),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("meeting_id", "issue_id", name="uk_triage_meeting_issue"),
    )
    op.create_index("ix_triage_meeting_issues_meeting_id", "triage_meeting_issues", ["meeting_id"])

    op.create_table(
        "triage_meeting_actions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("meeting_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("action_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), server_default="PENDING", nullable=True),
        sa.Column("target_type", sa.String(32), nullable=True),
        sa.Column("target_id", sa.BigInteger(), nullable=True),
        sa.Column("payload_json", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(191), nullable=False),
        sa.Column("executed_at", sa.DateTime(), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", "action_type", name="uk_triage_meeting_action_idem"),
    )
    op.create_index("ix_triage_meeting_actions_meeting_id", "triage_meeting_actions", ["meeting_id"])

    op.create_table(
        "triage_meeting_revise_todos",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("meeting_id", sa.BigInteger(), nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("issue_id", sa.BigInteger(), nullable=True),
        sa.Column("todo_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), server_default="pending", nullable=True),
        sa.Column("assignee_id", sa.BigInteger(), nullable=True),
        sa.Column("assignee_name", sa.String(128), nullable=True),
        sa.Column("content", sa.String(1024), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_triage_meeting_revise_todos_meeting_id", "triage_meeting_revise_todos", ["meeting_id"])

    op.create_table(
        "triage_reports",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=True),
        sa.Column("meeting_id", sa.BigInteger(), nullable=True),
        sa.Column("report_type", sa.String(32), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("status", sa.String(32), server_default="DRAFT", nullable=True),
        sa.Column("content_json", sa.Text(), nullable=True),
        sa.Column("markdown_content", sa.Text(), nullable=True),
        sa.Column("deleted", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_triage_reports_submission_id", "triage_reports", ["submission_id"])

    op.create_table(
        "triage_report_scope_items",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("report_id", sa.BigInteger(), nullable=False),
        sa.Column("item_type", sa.String(32), nullable=False),
        sa.Column("item_id", sa.BigInteger(), nullable=True),
        sa.Column("item_name_snapshot", sa.String(512), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_triage_report_scope_items_report_id", "triage_report_scope_items", ["report_id"])

    op.create_table(
        "triage_report_signs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("report_id", sa.BigInteger(), nullable=False),
        sa.Column("signer_id", sa.BigInteger(), nullable=False),
        sa.Column("signer_name", sa.String(128), nullable=True),
        sa.Column("sign_role", sa.String(64), nullable=True),
        sa.Column("signed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_triage_report_signs_report_id", "triage_report_signs", ["report_id"])


def downgrade() -> None:
    for t in [
        "triage_report_signs",
        "triage_report_scope_items",
        "triage_reports",
        "triage_meeting_revise_todos",
        "triage_meeting_actions",
        "triage_meeting_issues",
        "triage_meeting_records",
        "triage_ai_node_records",
        "triage_ai_jobs",
        "triage_gate_checks",
        "triage_directory_findings",
        "triage_evidences",
        "triage_histories",
        "triage_task_actors",
        "triage_tasks",
        "triage_issue_relations",
        "triage_issue_files",
        "triage_issues",
        "triage_scope_items",
        "triage_runs",
        "file_review_details",
        "review_records",
        "review_process_reviewers",
        "review_processes",
        "ai_check_record_edit_histories",
        "ai_check_records",
    ]:
        op.drop_table(t)
