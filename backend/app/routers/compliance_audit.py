"""Compliance audit, audit specifications, GAP reports API."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.audit_context import audit_context_from_request
from app.models.audit_specification import AuditSpecification, ExtractTask
from app.models.compliance_audit import ComplianceAuditRun, GapReportRecord
from app.models.user import User
from app.routers.auth import _get_optional_user
from app.services.compliance_audit_service import compliance_audit_service
from app.services.operation_log_service import operation_log_service

router = APIRouter(prefix="/api/regulatory/compliance", tags=["Compliance Audit"])


class ExtractTaskCreate(BaseModel):
    reference_file_id: int
    module: str
    directory_path: Optional[str] = None
    requested_specification_name: str


class ComplianceRunCreate(BaseModel):
    specification_id: int
    scope_directory_id: Optional[int] = None


class GapReportCreate(BaseModel):
    ctd_module: str = "M3"


@router.get("/specifications")
def list_specifications(module: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(AuditSpecification).filter(AuditSpecification.deleted == 0)
    if module:
        q = q.filter(AuditSpecification.module == module)
    specs = q.order_by(AuditSpecification.created_at.desc()).limit(100).all()
    return [{"id": s.id, "title": s.title, "module": s.module, "version": s.version, "status": s.status} for s in specs]


@router.post("/extract-tasks", status_code=201)
def create_extract_task(
    submission_id: int,
    data: ExtractTaskCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    ctx = audit_context_from_request(request, user)
    task = compliance_audit_service.create_extract_task(
        db,
        reference_file_id=data.reference_file_id,
        module=data.module,
        directory_path=data.directory_path,
        spec_name=data.requested_specification_name,
        creator=ctx.user_id or 1,
        creator_name=ctx.user_name or "system",
    )
    db.commit()
    db.refresh(task)
    return {"id": task.id, "status": task.status}


@router.post("/extract-tasks/{task_id}/run")
def run_extract_task(task_id: int, db: Session = Depends(get_db)):
    try:
        spec = compliance_audit_service.run_extract_task(db, task_id)
        db.commit()
        return {"specification_id": spec.id, "title": spec.title, "status": spec.status}
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/submissions/{submission_id}/runs", status_code=201)
def start_compliance_run(
    submission_id: int,
    data: ComplianceRunCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    ctx = audit_context_from_request(request, user)
    run = compliance_audit_service.start_compliance_run(
        db,
        submission_id=submission_id,
        specification_id=data.specification_id,
        scope_directory_id=data.scope_directory_id,
        initiated_by=ctx.user_id or 1,
        initiator_name=ctx.user_name or "system",
    )
    operation_log_service.log_simple(
        db, ctx, "START", resource_type="compliance_audit_run", resource_id=run.id,
        submission_id=submission_id, change_summary="Started compliance audit run",
    )
    db.commit()
    db.refresh(run)
    return {"id": run.id, "status": run.status}


@router.post("/runs/{run_id}/execute")
def execute_compliance_run(run_id: int, db: Session = Depends(get_db)):
    try:
        report = compliance_audit_service.execute_compliance_run(db, run_id)
        db.commit()
        return {"report_version_id": report.id, "status": report.status}
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/submissions/{submission_id}/runs")
def list_compliance_runs(submission_id: int, db: Session = Depends(get_db)):
    runs = db.query(ComplianceAuditRun).filter(
        ComplianceAuditRun.submission_id == submission_id, ComplianceAuditRun.deleted == 0
    ).order_by(ComplianceAuditRun.created_at.desc()).all()
    return [
        {"id": r.id, "status": r.status, "issue_count": r.issue_count,
         "high_risk_count": r.high_risk_count, "started_at": r.started_at}
        for r in runs
    ]


@router.post("/submissions/{submission_id}/gap-reports", status_code=201)
def create_gap_report(
    submission_id: int,
    data: GapReportCreate,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    record = compliance_audit_service.generate_gap_report(
        db,
        submission_id=submission_id,
        ctd_module=data.ctd_module,
        created_by=user.id if user else 1,
    )
    db.commit()
    db.refresh(record)
    return {"id": record.id, "status": record.status, "ctd_module": record.ctd_module}


@router.get("/submissions/{submission_id}/gap-reports")
def list_gap_reports(submission_id: int, db: Session = Depends(get_db)):
    records = db.query(GapReportRecord).filter(
        GapReportRecord.submission_id == submission_id, GapReportRecord.deleted == 0
    ).all()
    return [
        {"id": r.id, "ctd_module": r.ctd_module, "status": r.status, "completed_at": r.completed_at}
        for r in records
    ]


@router.get("/gap-reports/{report_id}")
def get_gap_report(report_id: int, db: Session = Depends(get_db)):
    record = db.query(GapReportRecord).filter(GapReportRecord.id == report_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "id": record.id,
        "ctd_module": record.ctd_module,
        "status": record.status,
        "markdown_content": record.markdown_content,
        "completed_at": record.completed_at,
    }
