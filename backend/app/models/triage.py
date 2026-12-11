"""Triage (三分流) subsystem — runs, issues, tasks, meetings, reports."""
from sqlalchemy import (
    Column, BigInteger, String, Text, Integer, Boolean, DateTime, Numeric, Index, UniqueConstraint,
)
from sqlalchemy.sql import func

from app.database import Base


class TriageRun(Base):
    __tablename__ = "triage_runs"
    __table_args__ = (
        UniqueConstraint("run_no", name="uk_triage_run_no"),
        Index("idx_triage_run_submission", "submission_id", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_no = Column(String(64), nullable=False)
    submission_id = Column(BigInteger, nullable=False, index=True)
    project_name_snapshot = Column(String(256), nullable=False)
    scope_type = Column(String(32), default="DIRECTORY")
    directory_id = Column(BigInteger, nullable=False)
    directory_name_snapshot = Column(String(512), nullable=False)
    directory_path_snapshot = Column(String(2048), nullable=False)
    module_code = Column(String(32), nullable=False)
    scope_mode = Column(String(32), nullable=False)
    version_no = Column(Integer, nullable=False, default=1)
    change_type = Column(String(32), default="INITIAL")
    parent_run_id = Column(BigInteger, nullable=True)
    source_compliance_run_id = Column(BigInteger, nullable=True)
    specification_id = Column(BigInteger, nullable=True)
    specification_version = Column(String(64), nullable=True)
    status = Column(String(32), default="DRAFT")
    initiator_id = Column(BigInteger, nullable=False)
    initiator_name_snapshot = Column(String(128), nullable=False)
    initiated_at = Column(DateTime, nullable=True)
    closed_by = Column(BigInteger, nullable=True)
    closed_at = Column(DateTime, nullable=True)
    close_reason = Column(Text, nullable=True)
    issue_total = Column(Integer, default=0)
    open_issue_count = Column(Integer, default=0)
    high_risk_open_count = Column(Integer, default=0)
    lock_version = Column(Integer, default=0)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class TriageScopeItem(Base):
    __tablename__ = "triage_scope_items"
    __table_args__ = (Index("idx_triage_scope_run", "run_id"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, nullable=False, index=True)
    submission_id = Column(BigInteger, nullable=False)
    item_type = Column(String(32), nullable=False)
    core_file_id = Column(BigInteger, nullable=True)
    file_version_id = Column(BigInteger, nullable=True)
    file_version_seq = Column(Integer, nullable=True)
    item_name_snapshot = Column(String(512), nullable=False)
    item_path_snapshot = Column(String(2048), nullable=False)
    file_name_snapshot = Column(String(512), nullable=True)
    content_hash_snapshot = Column(String(128), nullable=True)
    included = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class TriageIssue(Base):
    __tablename__ = "triage_issues"
    __table_args__ = (
        UniqueConstraint("issue_no", name="uk_triage_issue_no"),
        Index("idx_triage_issue_submission", "submission_id", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, nullable=False, index=True)
    submission_id = Column(BigInteger, nullable=False, index=True)
    directory_id = Column(BigInteger, nullable=False)
    module_code = Column(String(32), nullable=False)
    issue_no = Column(String(64), nullable=True)
    external_key = Column(String(64), nullable=True)
    ab_category = Column(String(16), nullable=True)
    stable_source_key = Column(String(512), nullable=True)
    stable_source_hash = Column(String(64), nullable=True)
    source_type = Column(String(32), nullable=False)
    professional_domain = Column(String(32), nullable=False)
    ctd_chapter = Column(String(128), nullable=True)
    description = Column(Text, nullable=False)
    risk_level = Column(String(16), nullable=False)
    risk_level_p = Column(String(8), nullable=True)
    include_in_gap = Column(Boolean, nullable=True)
    risk_reason = Column(Text, nullable=False)
    ai_confidence = Column(Numeric(5, 4), nullable=True)
    ai_model = Column(String(128), nullable=True)
    ai_skill_id = Column(String(128), nullable=True)
    triage_type = Column(String(16), nullable=True)
    triage_reason = Column(Text, nullable=True)
    status = Column(String(32), default="PENDING_CONFIRM")
    current_handler_id = Column(BigInteger, nullable=True)
    current_handler_name = Column(String(128), nullable=True)
    meeting_required = Column(Boolean, default=False)
    confirmed_by = Column(BigInteger, nullable=True)
    confirmed_at = Column(DateTime, nullable=True)
    closed_by = Column(BigInteger, nullable=True)
    closed_at = Column(DateTime, nullable=True)
    close_reason = Column(Text, nullable=True)
    reopen_count = Column(Integer, default=0)
    lock_version = Column(Integer, default=0)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class TriageIssueFile(Base):
    __tablename__ = "triage_issue_files"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    issue_id = Column(BigInteger, nullable=False, index=True)
    run_id = Column(BigInteger, nullable=False)
    submission_id = Column(BigInteger, nullable=False)
    relation_type = Column(String(32), nullable=False)
    core_file_id = Column(BigInteger, nullable=True)
    file_version_id = Column(BigInteger, nullable=True)
    file_name_snapshot = Column(String(512), nullable=False)
    file_path_snapshot = Column(String(2048), nullable=False)
    is_primary = Column(Boolean, default=False)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class TriageIssueRelation(Base):
    __tablename__ = "triage_issue_relations"
    __table_args__ = (
        UniqueConstraint("source_issue_id", "target_issue_id", "relation_type", name="uk_triage_issue_relation"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, nullable=False)
    submission_id = Column(BigInteger, nullable=False)
    source_issue_id = Column(BigInteger, nullable=False)
    target_issue_id = Column(BigInteger, nullable=False)
    relation_type = Column(String(32), nullable=False)
    reason = Column(Text, nullable=False)
    confirmed_by = Column(BigInteger, nullable=False)
    confirmed_at = Column(DateTime, nullable=False)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class TriageTask(Base):
    __tablename__ = "triage_tasks"
    __table_args__ = (Index("idx_triage_task_issue", "issue_id"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, nullable=False)
    submission_id = Column(BigInteger, nullable=False)
    directory_id = Column(BigInteger, nullable=False)
    issue_id = Column(BigInteger, nullable=False)
    task_no = Column(String(64), nullable=False)
    task_name = Column(String(512), nullable=False)
    triage_type_snapshot = Column(String(16), nullable=False)
    professional_domain = Column(String(32), nullable=False)
    treatment_requirement = Column(Text, nullable=False)
    deliverable_requirement = Column(Text, nullable=False)
    acceptance_criteria = Column(Text, nullable=False)
    status = Column(String(32), default="PENDING")
    current_handler_id = Column(BigInteger, nullable=True)
    lock_version = Column(Integer, default=0)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class TriageTaskActor(Base):
    __tablename__ = "triage_task_actors"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    task_id = Column(BigInteger, nullable=False, index=True)
    actor_id = Column(BigInteger, nullable=False)
    actor_name = Column(String(128), nullable=True)
    actor_role = Column(String(64), nullable=True)
    is_primary = Column(Boolean, default=False)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class TriageHistory(Base):
    __tablename__ = "triage_histories"
    __table_args__ = (Index("idx_triage_history_issue", "issue_id"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    issue_id = Column(BigInteger, nullable=False, index=True)
    run_id = Column(BigInteger, nullable=False)
    action = Column(String(64), nullable=False)
    from_status = Column(String(32), nullable=True)
    to_status = Column(String(32), nullable=True)
    operator_id = Column(BigInteger, nullable=False)
    operator_name = Column(String(128), nullable=True)
    reason = Column(Text, nullable=True)
    payload_json = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class TriageEvidence(Base):
    __tablename__ = "triage_evidences"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    issue_id = Column(BigInteger, nullable=False, index=True)
    run_id = Column(BigInteger, nullable=False)
    evidence_type = Column(String(32), nullable=False)
    title = Column(String(512), nullable=True)
    content = Column(Text, nullable=True)
    file_version_id = Column(BigInteger, nullable=True)
    resource_path = Column(String(1024), nullable=True)
    deleted = Column(Integer, default=0)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class TriageDirectoryFinding(Base):
    __tablename__ = "triage_directory_findings"
    __table_args__ = (Index("idx_triage_finding_run", "run_id"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, nullable=False)
    directory_id = Column(BigInteger, nullable=False)
    stable_finding_key = Column(String(512), nullable=False)
    finding_type = Column(String(32), nullable=False)
    description = Column(Text, nullable=False)
    risk_level = Column(String(16), nullable=True)
    ai_confidence = Column(Numeric(5, 4), nullable=True)
    promoted_issue_id = Column(BigInteger, nullable=True)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class TriageGateCheck(Base):
    __tablename__ = "triage_gate_checks"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, nullable=False, index=True)
    gate_code = Column(String(64), nullable=False)
    status = Column(String(32), default="PENDING")
    result_json = Column(Text, nullable=True)
    checked_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class TriageAiJob(Base):
    __tablename__ = "triage_ai_jobs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, nullable=False, index=True)
    job_type = Column(String(64), nullable=False)
    status = Column(String(32), default="PENDING")
    ai_call_record_id = Column(BigInteger, nullable=True)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class TriageAiNodeRecord(Base):
    __tablename__ = "triage_ai_node_records"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    job_id = Column(BigInteger, nullable=False, index=True)
    node_key = Column(String(64), nullable=False)
    status = Column(String(32), nullable=True)
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class TriageMeetingRecord(Base):
    __tablename__ = "triage_meeting_records"
    __table_args__ = (UniqueConstraint("meeting_no", name="uk_triage_meeting_no"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    meeting_no = Column(String(64), nullable=False)
    submission_id = Column(BigInteger, nullable=False, index=True)
    meeting_type = Column(String(16), nullable=False)
    status = Column(String(16), default="DRAFT")
    title = Column(String(512), nullable=False)
    held_at = Column(DateTime, nullable=True)
    host_name = Column(String(128), nullable=True)
    scope_level = Column(String(16), nullable=True)
    module_codes_json = Column(Text, nullable=True)
    decision_code = Column(String(64), nullable=True)
    decision_reason = Column(Text, nullable=True)
    confirmed_by = Column(BigInteger, nullable=True)
    confirmed_at = Column(DateTime, nullable=True)
    compliance_audit_run_id = Column(BigInteger, nullable=True)
    material_frozen_at = Column(DateTime, nullable=True)
    lock_version = Column(Integer, default=0)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class TriageMeetingIssue(Base):
    __tablename__ = "triage_meeting_issues"
    __table_args__ = (UniqueConstraint("meeting_id", "issue_id", name="uk_triage_meeting_issue"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    meeting_id = Column(BigInteger, nullable=False, index=True)
    submission_id = Column(BigInteger, nullable=False)
    issue_id = Column(BigInteger, nullable=False)
    primary_issue = Column(Boolean, default=False)
    issue_no_snapshot = Column(String(64), nullable=False)
    risk_level_snapshot = Column(String(16), nullable=True)
    run_id_snapshot = Column(BigInteger, nullable=False)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class TriageMeetingAction(Base):
    __tablename__ = "triage_meeting_actions"
    __table_args__ = (UniqueConstraint("idempotency_key", "action_type", name="uk_triage_meeting_action_idem"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    meeting_id = Column(BigInteger, nullable=False, index=True)
    submission_id = Column(BigInteger, nullable=False)
    action_type = Column(String(64), nullable=False)
    status = Column(String(16), default="PENDING")
    target_type = Column(String(32), nullable=True)
    target_id = Column(BigInteger, nullable=True)
    payload_json = Column(Text, nullable=True)
    idempotency_key = Column(String(191), nullable=False)
    executed_at = Column(DateTime, nullable=True)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class TriageMeetingReviseTodo(Base):
    __tablename__ = "triage_meeting_revise_todos"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    meeting_id = Column(BigInteger, nullable=False, index=True)
    submission_id = Column(BigInteger, nullable=False)
    issue_id = Column(BigInteger, nullable=True)
    todo_type = Column(String(64), nullable=False)
    status = Column(String(32), default="pending")
    assignee_id = Column(BigInteger, nullable=True)
    assignee_name = Column(String(128), nullable=True)
    content = Column(String(1024), nullable=True)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class TriageReport(Base):
    __tablename__ = "triage_reports"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, nullable=False, index=True)
    run_id = Column(BigInteger, nullable=True)
    meeting_id = Column(BigInteger, nullable=True)
    report_type = Column(String(32), nullable=False)
    title = Column(String(512), nullable=False)
    status = Column(String(32), default="DRAFT")
    content_json = Column(Text, nullable=True)
    markdown_content = Column(Text, nullable=True)
    deleted = Column(Integer, default=0)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class TriageReportScopeItem(Base):
    __tablename__ = "triage_report_scope_items"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    report_id = Column(BigInteger, nullable=False, index=True)
    item_type = Column(String(32), nullable=False)
    item_id = Column(BigInteger, nullable=True)
    item_name_snapshot = Column(String(512), nullable=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class TriageReportSign(Base):
    __tablename__ = "triage_report_signs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    report_id = Column(BigInteger, nullable=False, index=True)
    signer_id = Column(BigInteger, nullable=False)
    signer_name = Column(String(128), nullable=True)
    sign_role = Column(String(64), nullable=True)
    signed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
