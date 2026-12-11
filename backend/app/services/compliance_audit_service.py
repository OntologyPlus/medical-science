"""Compliance audit orchestration service."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.audit_specification import AuditSpecification, ExtractTask, ExtractTaskLog
from app.models.compliance_audit import (
    ComplianceAuditRun,
    ComplianceAuditReportVersion,
    ComplianceAuditReportSection,
    GapReportRecord,
)
from app.models.regulatory_files import RegCoreFile
from app.services.ai_call_record_service import ai_call_record_service
from app.services.llm_service import llm_service
from app.services.regulatory_file_service import regulatory_file_service


class ComplianceAuditService:
    SECTION_KEYS = ["cover", "conclusion", "basic", "M1", "M2", "M3", "M4", "M5", "gap", "annex"]

    def create_extract_task(
        self,
        db: Session,
        *,
        reference_file_id: int,
        module: str,
        directory_path: Optional[str],
        spec_name: str,
        creator: int,
        creator_name: str,
    ) -> ExtractTask:
        task = ExtractTask(
            reference_file_id=reference_file_id,
            mode="single",
            status="PENDING",
            module=module,
            directory_path=directory_path,
            requested_specification_name=spec_name,
            creator=creator,
            creator_name=creator_name,
        )
        db.add(task)
        db.flush()
        db.add(ExtractTaskLog(task_id=task.id, action="create", actor=str(creator), result="SUCCESS"))
        return task

    def run_extract_task(self, db: Session, task_id: int) -> AuditSpecification:
        task = db.query(ExtractTask).filter(ExtractTask.id == task_id).first()
        if not task:
            raise ValueError("Task not found")
        task.status = "IN_PROGRESS"
        task.start_time = datetime.utcnow()
        db.flush()

        ai_record = ai_call_record_service.start_call(
            db, run_type="extract_task", run_id=task.id, model=llm_service.model, created_by=task.creator
        )
        task.ai_call_record_id = ai_record.id

        prompt = (
            f"从参考文件 ID {task.reference_file_id} 提取 {task.module} 模块审核规范，"
            f"目录路径: {task.directory_path or 'N/A'}。"
            "输出 Markdown 格式的审核检查清单。"
        )
        content = llm_service.chat(messages=[{"role": "user", "content": prompt}], temperature=0.3)
        ai_call_record_service.complete_call(db, ai_record, status="SUCCESS")

        global_key = f"{task.module}:{task.directory_path or task.requested_specification_name}"
        spec = AuditSpecification(
            reference_file_id=task.reference_file_id,
            title=task.requested_specification_name,
            content=content,
            module=task.module,
            directory_path=task.directory_path,
            version="v1.0.0",
            status="draft",
            creator=task.creator,
            creator_name=task.creator_name or "system",
            global_key=global_key,
        )
        db.add(spec)
        db.flush()

        task.status = "SUCCESS"
        task.result_specification_id = spec.id
        task.end_time = datetime.utcnow()
        db.add(ExtractTaskLog(task_id=task.id, action="complete", actor="system", result="SUCCESS"))
        db.flush()
        return spec

    def start_compliance_run(
        self,
        db: Session,
        *,
        submission_id: int,
        specification_id: int,
        scope_directory_id: Optional[int],
        initiated_by: int,
        initiator_name: str,
    ) -> ComplianceAuditRun:
        spec = db.query(AuditSpecification).filter(AuditSpecification.id == specification_id).first()
        if not spec:
            raise ValueError("Specification not found")
        run = ComplianceAuditRun(
            submission_id=submission_id,
            specification_id=specification_id,
            specification_version=spec.version,
            scope_directory_id=scope_directory_id,
            status="RUNNING",
            initiated_by=initiated_by,
            initiator_name=initiator_name,
            started_at=datetime.utcnow(),
        )
        db.add(run)
        db.flush()
        return run

    def execute_compliance_run(self, db: Session, run_id: int) -> ComplianceAuditReportVersion:
        run = db.query(ComplianceAuditRun).filter(ComplianceAuditRun.id == run_id).first()
        if not run:
            raise ValueError("Run not found")
        spec = db.query(AuditSpecification).filter(AuditSpecification.id == run.specification_id).first()

        ai_record = ai_call_record_service.start_call(
            db, run_type="compliance_audit", run_id=run.id,
            skill_id="ectd-writer", model=llm_service.model, created_by=run.initiated_by,
        )
        run.ai_call_record_id = ai_record.id

        files = regulatory_file_service.get_tree(db, run.submission_id)
        file_summary = [{"path": f.path, "type": f.object_type, "module": f.ctd_module} for f in files[:50]]

        prompt = (
            f"对申报项目 {run.submission_id} 执行合规审核。\n"
            f"审核规范:\n{spec.content if spec else ''}\n"
            f"文件列表:\n{json.dumps(file_summary, ensure_ascii=False)}"
        )
        result = llm_service.chat(messages=[{"role": "user", "content": prompt}], temperature=0.3)
        ai_call_record_service.complete_call(db, ai_record, status="SUCCESS")

        report_ver = ComplianceAuditReportVersion(
            run_id=run.id, version_no=1, status="COMPLETED", title=f"Compliance Report #{run.id}",
            created_by=run.initiated_by,
        )
        db.add(report_ver)
        db.flush()

        for i, key in enumerate(self.SECTION_KEYS):
            section_content = result if key in ("conclusion", "gap") else json.dumps({"summary": f"Section {key}"})
            db.add(ComplianceAuditReportSection(
                version_id=report_ver.id,
                section_key=key,
                section_title=key.upper(),
                content_json=section_content if isinstance(section_content, str) else json.dumps(section_content),
                sort_order=i,
            ))

        run.status = "COMPLETED"
        run.finished_at = datetime.utcnow()
        run.issue_count = result.lower().count("issue") + result.lower().count("问题")
        run.high_risk_count = min(run.issue_count, 3)
        db.flush()
        return report_ver

    def generate_gap_report(
        self,
        db: Session,
        *,
        submission_id: int,
        ctd_module: str,
        created_by: int,
    ) -> GapReportRecord:
        record = GapReportRecord(
            submission_id=submission_id,
            ctd_module=ctd_module,
            status="processing",
            created_by=created_by,
        )
        db.add(record)
        db.flush()

        ai_record = ai_call_record_service.start_call(
            db, run_type="gap_report", run_id=record.id, model=llm_service.model, created_by=created_by,
        )
        record.ai_call_record_id = ai_record.id

        files = db.query(RegCoreFile).filter(
            RegCoreFile.submission_id == submission_id,
            RegCoreFile.ctd_module == ctd_module,
            RegCoreFile.deleted == False,
        ).all()
        prompt = f"生成 {ctd_module} 模块 GAP 分析报告。现有文件: {[f.path for f in files]}"
        content = llm_service.chat(messages=[{"role": "user", "content": prompt}], temperature=0.3)
        ai_call_record_service.complete_call(db, ai_record, status="SUCCESS")

        record.markdown_content = content
        record.status = "completed"
        record.completed_at = datetime.utcnow()
        db.flush()
        return record


compliance_audit_service = ComplianceAuditService()
