"""Triage (三分流) service."""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.compliance_audit import ComplianceAuditRun
from app.models.triage import (
    TriageRun, TriageScopeItem, TriageIssue, TriageTask, TriageHistory,
    TriageMeetingRecord, TriageMeetingIssue, TriageDirectoryFinding,
    TriageEvidence, TriageGateCheck, TriageMeetingAction, TriageMeetingReviseTodo,
    TriageReport, TriageIssueFile,
)
from app.models.regulatory_files import RegCoreFile, RegFileVersion
from app.services.regulatory_file_service import regulatory_file_service


class TriageService:
    def _run_no(self) -> str:
        return f"TR-{uuid.uuid4().hex[:12].upper()}"

    def _issue_no(self, submission_id: int, module: str) -> str:
        return f"ISS-{submission_id}-{module}-{uuid.uuid4().hex[:6].upper()}"

    def create_run_from_compliance(
        self,
        db: Session,
        compliance_run_id: int,
        directory_id: int,
        initiator_id: int,
        initiator_name: str,
    ) -> TriageRun:
        comp_run = db.query(ComplianceAuditRun).filter(ComplianceAuditRun.id == compliance_run_id).first()
        if not comp_run:
            raise ValueError("Compliance run not found")
        directory = db.query(RegCoreFile).filter(RegCoreFile.id == directory_id).first()
        if not directory:
            raise ValueError("Directory not found")

        last = (
            db.query(TriageRun)
            .filter(TriageRun.submission_id == comp_run.submission_id, TriageRun.directory_id == directory_id)
            .order_by(TriageRun.version_no.desc())
            .first()
        )
        version_no = (last.version_no + 1) if last else 1

        run = TriageRun(
            run_no=self._run_no(),
            submission_id=comp_run.submission_id,
            project_name_snapshot=f"Submission {comp_run.submission_id}",
            directory_id=directory_id,
            directory_name_snapshot=directory.name,
            directory_path_snapshot=directory.path,
            module_code=directory.ctd_module or "M3",
            scope_mode="FULL",
            version_no=version_no,
            source_compliance_run_id=compliance_run_id,
            specification_id=comp_run.specification_id,
            specification_version=comp_run.specification_version,
            status="ACTIVE",
            initiator_id=initiator_id,
            initiator_name_snapshot=initiator_name,
            initiated_at=datetime.utcnow(),
        )
        db.add(run)
        db.flush()

        files = regulatory_file_service.get_tree(db, comp_run.submission_id)
        for i, f in enumerate(files):
            if f.path.startswith(directory.path):
                ver = (
                    db.query(RegFileVersion)
                    .filter(RegFileVersion.file_id == f.id, RegFileVersion.is_current_version == True)
                    .first()
                )
                db.add(TriageScopeItem(
                    run_id=run.id,
                    submission_id=comp_run.submission_id,
                    item_type=f.object_type,
                    core_file_id=f.id,
                    file_version_id=ver.id if ver else None,
                    file_version_seq=ver.version_seq if ver else None,
                    item_name_snapshot=f.name,
                    item_path_snapshot=f.path,
                    content_hash_snapshot=ver.content_hash if ver else None,
                    sort_order=i,
                ))
        db.flush()
        return run

    def create_issue_from_finding(
        self,
        db: Session,
        run_id: int,
        description: str,
        risk_level: str,
        risk_reason: str,
        source_type: str = "AI",
        professional_domain: str = "REGULATORY",
    ) -> TriageIssue:
        run = db.query(TriageRun).filter(TriageRun.id == run_id).first()
        if not run:
            raise ValueError("Run not found")
        stable_key = f"{run_id}:{description[:100]}"
        stable_hash = hashlib.sha256(stable_key.encode()).hexdigest()

        existing = db.query(TriageIssue).filter(
            TriageIssue.run_id == run_id,
            TriageIssue.stable_source_hash == stable_hash,
            TriageIssue.deleted == 0,
        ).first()
        if existing:
            return existing

        issue = TriageIssue(
            run_id=run_id,
            submission_id=run.submission_id,
            directory_id=run.directory_id,
            module_code=run.module_code,
            issue_no=self._issue_no(run.submission_id, run.module_code),
            stable_source_key=stable_key,
            stable_source_hash=stable_hash,
            source_type=source_type,
            professional_domain=professional_domain,
            description=description,
            risk_level=risk_level,
            risk_level_p="P1" if risk_level == "HIGH" else "P2",
            risk_reason=risk_reason,
            status="PENDING_CONFIRM",
        )
        db.add(issue)
        db.flush()
        run.issue_total = (run.issue_total or 0) + 1
        run.open_issue_count = (run.open_issue_count or 0) + 1
        if risk_level == "HIGH":
            run.high_risk_open_count = (run.high_risk_open_count or 0) + 1
        db.flush()
        return issue

    def confirm_issue(self, db: Session, issue_id: int, user_id: int, user_name: str) -> TriageIssue:
        issue = db.query(TriageIssue).filter(TriageIssue.id == issue_id).first()
        if not issue:
            raise ValueError("Issue not found")
        old_status = issue.status
        issue.status = "CONFIRMED"
        issue.confirmed_by = user_id
        issue.confirmed_at = datetime.utcnow()
        db.add(TriageHistory(
            issue_id=issue.id, run_id=issue.run_id, action="CONFIRM",
            from_status=old_status, to_status="CONFIRMED",
            operator_id=user_id, operator_name=user_name,
        ))
        db.flush()
        return issue

    def close_issue(self, db: Session, issue_id: int, user_id: int, user_name: str, reason: str) -> TriageIssue:
        issue = db.query(TriageIssue).filter(TriageIssue.id == issue_id).first()
        if not issue:
            raise ValueError("Issue not found")
        old_status = issue.status
        issue.status = "CLOSED"
        issue.closed_by = user_id
        issue.closed_at = datetime.utcnow()
        issue.close_reason = reason
        run = db.query(TriageRun).filter(TriageRun.id == issue.run_id).first()
        if run and run.open_issue_count:
            run.open_issue_count -= 1
        db.add(TriageHistory(
            issue_id=issue.id, run_id=issue.run_id, action="CLOSE",
            from_status=old_status, to_status="CLOSED",
            operator_id=user_id, operator_name=user_name, reason=reason,
        ))
        db.flush()
        return issue

    def create_task(
        self,
        db: Session,
        issue_id: int,
        task_name: str,
        treatment: str,
        deliverable: str,
        acceptance: str,
    ) -> TriageTask:
        issue = db.query(TriageIssue).filter(TriageIssue.id == issue_id).first()
        if not issue:
            raise ValueError("Issue not found")
        task = TriageTask(
            run_id=issue.run_id,
            submission_id=issue.submission_id,
            directory_id=issue.directory_id,
            issue_id=issue_id,
            task_no=f"TSK-{uuid.uuid4().hex[:8].upper()}",
            task_name=task_name,
            triage_type_snapshot=issue.triage_type or "STANDARD",
            professional_domain=issue.professional_domain,
            treatment_requirement=treatment,
            deliverable_requirement=deliverable,
            acceptance_criteria=acceptance,
        )
        db.add(task)
        db.flush()
        return task

    def create_meeting(
        self,
        db: Session,
        submission_id: int,
        meeting_type: str,
        title: str,
        issue_ids: list[int],
    ) -> TriageMeetingRecord:
        meeting = TriageMeetingRecord(
            meeting_no=f"MTG-{uuid.uuid4().hex[:8].upper()}",
            submission_id=submission_id,
            meeting_type=meeting_type,
            title=title,
            status="DRAFT",
        )
        db.add(meeting)
        db.flush()
        for issue_id in issue_ids:
            issue = db.query(TriageIssue).filter(TriageIssue.id == issue_id).first()
            if issue:
                db.add(TriageMeetingIssue(
                    meeting_id=meeting.id,
                    submission_id=submission_id,
                    issue_id=issue_id,
                    issue_no_snapshot=issue.issue_no or str(issue.id),
                    risk_level_snapshot=issue.risk_level,
                    run_id_snapshot=issue.run_id,
                ))
        db.flush()
        return meeting

    def add_directory_finding(
        self,
        db: Session,
        run_id: int,
        directory_id: int,
        finding_type: str,
        description: str,
        risk_level: str = "MEDIUM",
    ) -> TriageDirectoryFinding:
        stable_key = f"{run_id}:{directory_id}:{description[:80]}"
        finding = TriageDirectoryFinding(
            run_id=run_id,
            directory_id=directory_id,
            stable_finding_key=stable_key,
            finding_type=finding_type,
            description=description,
            risk_level=risk_level,
        )
        db.add(finding)
        db.flush()
        return finding

    STREAMS = {
        "A": "会上决策",
        "B": "专业整改",
        "C": "备案观察",
    }

    def issue_dict(self, issue: TriageIssue) -> dict:
        return {
            "id": issue.id,
            "run_id": issue.run_id,
            "issue_no": issue.issue_no,
            "description": issue.description,
            "risk_level": issue.risk_level,
            "risk_reason": issue.risk_reason,
            "status": issue.status,
            "triage_type": issue.triage_type,
            "triage_label": self.STREAMS.get(issue.triage_type or "", "未分流"),
            "triage_reason": issue.triage_reason,
            "module_code": issue.module_code,
            "ctd_chapter": issue.ctd_chapter,
            "professional_domain": issue.professional_domain,
            "source_type": issue.source_type,
            "current_handler_name": issue.current_handler_name,
            "meeting_required": bool(issue.meeting_required),
            "confirmed_at": issue.confirmed_at.isoformat() if issue.confirmed_at else None,
            "closed_at": issue.closed_at.isoformat() if issue.closed_at else None,
            "close_reason": issue.close_reason,
        }

    def classify_issue(
        self,
        db: Session,
        issue_id: int,
        triage_type: str,
        reason: str,
        user_id: int,
        user_name: str,
    ) -> TriageIssue:
        if triage_type not in self.STREAMS:
            raise ValueError("分流类型须为 A（会上决策）、B（专业整改）或 C（备案观察）")
        issue = db.query(TriageIssue).filter(TriageIssue.id == issue_id, TriageIssue.deleted == 0).first()
        if not issue:
            raise ValueError("Issue not found")
        old = issue.triage_type
        issue.triage_type = triage_type
        issue.triage_reason = reason or f"分流至{self.STREAMS[triage_type]}"
        issue.meeting_required = triage_type == "A"
        db.add(TriageHistory(
            issue_id=issue.id, run_id=issue.run_id, action="CLASSIFY",
            from_status=old, to_status=triage_type,
            operator_id=user_id, operator_name=user_name, reason=issue.triage_reason,
        ))
        db.flush()
        return issue

    def get_issue_bundle(self, db: Session, issue_id: int) -> dict:
        issue = db.query(TriageIssue).filter(TriageIssue.id == issue_id, TriageIssue.deleted == 0).first()
        if not issue:
            raise ValueError("Issue not found")
        tasks = db.query(TriageTask).filter(TriageTask.issue_id == issue_id, TriageTask.deleted == 0).all()
        evidence = db.query(TriageEvidence).filter(TriageEvidence.issue_id == issue_id, TriageEvidence.deleted == 0).all()
        history = (
            db.query(TriageHistory)
            .filter(TriageHistory.issue_id == issue_id)
            .order_by(TriageHistory.created_at.desc())
            .all()
        )
        files = db.query(TriageIssueFile).filter(TriageIssueFile.issue_id == issue_id, TriageIssueFile.deleted == 0).all()
        return {
            **self.issue_dict(issue),
            "tasks": [
                {
                    "id": t.id, "task_no": t.task_no, "task_name": t.task_name,
                    "status": t.status, "treatment_requirement": t.treatment_requirement,
                    "deliverable_requirement": t.deliverable_requirement,
                    "acceptance_criteria": t.acceptance_criteria,
                    "professional_domain": t.professional_domain,
                    "triage_type_snapshot": t.triage_type_snapshot,
                }
                for t in tasks
            ],
            "evidence": [
                {"id": e.id, "evidence_type": e.evidence_type, "title": e.title, "content": e.content}
                for e in evidence
            ],
            "history": [
                {
                    "id": h.id, "action": h.action, "from_status": h.from_status,
                    "to_status": h.to_status, "operator_name": h.operator_name,
                    "reason": h.reason,
                    "created_at": h.created_at.isoformat() if h.created_at else None,
                }
                for h in history
            ],
            "files": [
                {"id": f.id, "file_name": f.file_name_snapshot, "path": f.file_path_snapshot, "relation_type": f.relation_type}
                for f in files
            ],
        }

    def list_run_tasks(self, db: Session, run_id: int) -> list[dict]:
        rows = db.query(TriageTask).filter(TriageTask.run_id == run_id, TriageTask.deleted == 0).all()
        return [
            {
                "id": t.id, "issue_id": t.issue_id, "task_no": t.task_no, "task_name": t.task_name,
                "status": t.status, "professional_domain": t.professional_domain,
                "treatment_requirement": t.treatment_requirement,
                "deliverable_requirement": t.deliverable_requirement,
                "acceptance_criteria": t.acceptance_criteria,
            }
            for t in rows
        ]

    def list_run_scope(self, db: Session, run_id: int) -> list[dict]:
        rows = (
            db.query(TriageScopeItem)
            .filter(TriageScopeItem.run_id == run_id, TriageScopeItem.deleted == 0)
            .order_by(TriageScopeItem.sort_order)
            .all()
        )
        return [
            {
                "id": s.id, "item_type": s.item_type, "name": s.item_name_snapshot,
                "path": s.item_path_snapshot, "included": bool(s.included),
            }
            for s in rows
        ]

    def list_run_gates(self, db: Session, run_id: int) -> list[dict]:
        rows = db.query(TriageGateCheck).filter(TriageGateCheck.run_id == run_id).all()
        return [
            {
                "id": g.id, "gate_code": g.gate_code, "status": g.status,
                "result_json": g.result_json,
                "checked_at": g.checked_at.isoformat() if g.checked_at else None,
            }
            for g in rows
        ]

    def get_meeting_bundle(self, db: Session, meeting_id: int) -> dict:
        m = db.query(TriageMeetingRecord).filter(TriageMeetingRecord.id == meeting_id, TriageMeetingRecord.deleted == 0).first()
        if not m:
            raise ValueError("Meeting not found")
        issues = db.query(TriageMeetingIssue).filter(TriageMeetingIssue.meeting_id == meeting_id, TriageMeetingIssue.deleted == 0).all()
        actions = db.query(TriageMeetingAction).filter(TriageMeetingAction.meeting_id == meeting_id, TriageMeetingAction.deleted == 0).all()
        todos = db.query(TriageMeetingReviseTodo).filter(TriageMeetingReviseTodo.meeting_id == meeting_id, TriageMeetingReviseTodo.deleted == 0).all()
        return {
            "id": m.id,
            "meeting_no": m.meeting_no,
            "title": m.title,
            "status": m.status,
            "meeting_type": m.meeting_type,
            "host_name": m.host_name,
            "held_at": m.held_at.isoformat() if m.held_at else None,
            "decision_code": m.decision_code,
            "decision_reason": m.decision_reason,
            "issues": [
                {
                    "id": i.id, "issue_id": i.issue_id, "issue_no": i.issue_no_snapshot,
                    "risk_level": i.risk_level_snapshot, "primary": bool(i.primary_issue),
                }
                for i in issues
            ],
            "actions": [
                {"id": a.id, "action_type": a.action_type, "status": a.status, "payload_json": a.payload_json}
                for a in actions
            ],
            "todos": [
                {
                    "id": t.id, "todo_type": t.todo_type, "status": t.status,
                    "content": t.content, "assignee_name": t.assignee_name,
                }
                for t in todos
            ],
        }

    def list_reports(self, db: Session, submission_id: int) -> list[dict]:
        rows = db.query(TriageReport).filter(TriageReport.submission_id == submission_id, TriageReport.deleted == 0).all()
        return [
            {
                "id": r.id, "report_type": r.report_type, "title": r.title,
                "status": r.status, "markdown_content": r.markdown_content,
            }
            for r in rows
        ]


triage_service = TriageService()
