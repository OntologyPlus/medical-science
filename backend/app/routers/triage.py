"""Triage, AI check, and review process API."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.audit_context import audit_context_from_request
from app.models.ai_check import AiCheckRecord, AiCheckRecordEditHistory
from app.models.review_process import ReviewProcess, ReviewProcessReviewer, ReviewRecord, FileReviewDetail
from app.models.triage import TriageRun, TriageIssue, TriageTask, TriageMeetingRecord
from app.models.user import User
from app.routers.auth import _get_optional_user
from app.services.ai_call_record_service import ai_call_record_service
from app.services.llm_service import llm_service
from app.services.operation_log_service import operation_log_service
from app.services.triage_service import triage_service

router = APIRouter(prefix="/api/regulatory/triage", tags=["Triage"])


class CreateRunRequest(BaseModel):
    compliance_run_id: int
    directory_id: int


class CreateIssueRequest(BaseModel):
    description: str
    risk_level: str = "MEDIUM"
    risk_reason: str = ""


class CreateTaskRequest(BaseModel):
    task_name: str
    treatment_requirement: str
    deliverable_requirement: str
    acceptance_criteria: str


class CreateMeetingRequest(BaseModel):
    meeting_type: str = "MEETING_I"
    title: str
    issue_ids: list[int] = []


class ClassifyIssueRequest(BaseModel):
    triage_type: str
    reason: str = ""


class CloseIssueRequest(BaseModel):
    reason: str = "已处理"


class AiCheckCreate(BaseModel):
    file_id: int
    check_mode: str = "checklist"
    check_content: Optional[str] = None
    check_scope: str = "single"


class ReviewProcessCreate(BaseModel):
    type: str = "release"
    module: str
    name: str
    description: Optional[str] = None


@router.post("/submissions/{submission_id}/runs", status_code=201)
def create_triage_run(
    submission_id: int,
    data: CreateRunRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    ctx = audit_context_from_request(request, user)
    try:
        run = triage_service.create_run_from_compliance(
            db, data.compliance_run_id, data.directory_id,
            initiator_id=ctx.user_id or 1, initiator_name=ctx.user_name or "system",
        )
        operation_log_service.log_simple(
            db, ctx, "CREATE", resource_type="triage_run", resource_id=run.id,
            submission_id=submission_id, change_summary=f"Triage run {run.run_no}",
        )
        db.commit()
        db.refresh(run)
        return {"id": run.id, "run_no": run.run_no, "status": run.status}
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/submissions/{submission_id}/runs")
def list_triage_runs(submission_id: int, db: Session = Depends(get_db)):
    runs = db.query(TriageRun).filter(
        TriageRun.submission_id == submission_id, TriageRun.deleted == 0
    ).order_by(TriageRun.created_at.desc()).all()
    return [
        {
            "id": r.id, "run_no": r.run_no, "status": r.status,
            "project_name": r.project_name_snapshot,
            "module_code": r.module_code,
            "issue_total": r.issue_total,
            "open_issue_count": r.open_issue_count,
            "high_risk_open_count": r.high_risk_open_count,
            "initiator_name": r.initiator_name_snapshot,
            "initiated_at": r.initiated_at.isoformat() if r.initiated_at else None,
        }
        for r in runs
    ]


@router.post("/runs/{run_id}/issues", status_code=201)
def create_issue(run_id: int, data: CreateIssueRequest, db: Session = Depends(get_db)):
    issue = triage_service.create_issue_from_finding(
        db, run_id, data.description, data.risk_level,
        data.risk_reason or data.description[:200],
    )
    db.commit()
    db.refresh(issue)
    return {"id": issue.id, "issue_no": issue.issue_no, "status": issue.status}


@router.get("/runs/{run_id}/issues")
def list_issues(run_id: int, db: Session = Depends(get_db)):
    issues = db.query(TriageIssue).filter(TriageIssue.run_id == run_id, TriageIssue.deleted == 0).all()
    return [triage_service.issue_dict(i) for i in issues]


@router.get("/issues/{issue_id}")
def get_issue(issue_id: int, db: Session = Depends(get_db)):
    try:
        return triage_service.get_issue_bundle(db, issue_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/issues/{issue_id}/classify")
def classify_issue(
    issue_id: int,
    data: ClassifyIssueRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    ctx = audit_context_from_request(request, user)
    try:
        issue = triage_service.classify_issue(
            db, issue_id, data.triage_type, data.reason, ctx.user_id or 1, ctx.user_name or "system",
        )
        db.commit()
        return triage_service.issue_dict(issue)
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/issues/{issue_id}/confirm")
def confirm_issue(
    issue_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    ctx = audit_context_from_request(request, user)
    issue = triage_service.confirm_issue(db, issue_id, ctx.user_id or 1, ctx.user_name or "system")
    db.commit()
    return triage_service.issue_dict(issue)


@router.post("/issues/{issue_id}/close")
def close_issue(
    issue_id: int,
    data: CloseIssueRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    ctx = audit_context_from_request(request, user)
    try:
        issue = triage_service.close_issue(db, issue_id, ctx.user_id or 1, ctx.user_name or "system", data.reason)
        db.commit()
        return triage_service.issue_dict(issue)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/issues/{issue_id}/tasks", status_code=201)
def create_task(issue_id: int, data: CreateTaskRequest, db: Session = Depends(get_db)):
    task = triage_service.create_task(
        db, issue_id, data.task_name, data.treatment_requirement,
        data.deliverable_requirement, data.acceptance_criteria,
    )
    db.commit()
    db.refresh(task)
    return {"id": task.id, "task_no": task.task_no, "status": task.status}


@router.post("/submissions/{submission_id}/meetings", status_code=201)
def create_meeting(submission_id: int, data: CreateMeetingRequest, db: Session = Depends(get_db)):
    meeting = triage_service.create_meeting(
        db, submission_id, data.meeting_type, data.title, data.issue_ids,
    )
    db.commit()
    db.refresh(meeting)
    return {"id": meeting.id, "meeting_no": meeting.meeting_no, "status": meeting.status}


@router.get("/submissions/{submission_id}/meetings")
def list_meetings(submission_id: int, db: Session = Depends(get_db)):
    meetings = db.query(TriageMeetingRecord).filter(
        TriageMeetingRecord.submission_id == submission_id, TriageMeetingRecord.deleted == 0
    ).all()
    return [{"id": m.id, "meeting_no": m.meeting_no, "title": m.title, "status": m.status,
             "meeting_type": m.meeting_type, "host_name": m.host_name,
             "held_at": m.held_at.isoformat() if m.held_at else None} for m in meetings]


@router.get("/meetings/{meeting_id}")
def get_meeting(meeting_id: int, db: Session = Depends(get_db)):
    try:
        return triage_service.get_meeting_bundle(db, meeting_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/runs/{run_id}/tasks")
def list_run_tasks(run_id: int, db: Session = Depends(get_db)):
    return triage_service.list_run_tasks(db, run_id)


@router.get("/runs/{run_id}/scope")
def list_run_scope(run_id: int, db: Session = Depends(get_db)):
    return triage_service.list_run_scope(db, run_id)


@router.get("/runs/{run_id}/gates")
def list_run_gates(run_id: int, db: Session = Depends(get_db)):
    return triage_service.list_run_gates(db, run_id)


@router.get("/submissions/{submission_id}/reports")
def list_triage_reports(submission_id: int, db: Session = Depends(get_db)):
    return triage_service.list_reports(db, submission_id)


# ── AI Check ──────────────────────────────────────────

@router.post("/submissions/{submission_id}/ai-checks", status_code=201)
def create_ai_check(
    submission_id: int,
    data: AiCheckCreate,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    record = AiCheckRecord(
        submission_id=submission_id,
        file_id=data.file_id,
        check_mode=data.check_mode,
        check_content=data.check_content,
        check_scope=data.check_scope,
        check_status="processing",
        created_by=user.id if user else None,
    )
    db.add(record)
    db.flush()

    ai_call = ai_call_record_service.start_call(
        db, run_type="ai_check", run_id=record.id, model=llm_service.model,
        created_by=user.id if user else None,
    )
    record.ai_call_record_id = ai_call.id
    prompt = data.check_content or "Perform compliance checklist review on this file."
    issues = llm_service.chat(messages=[{"role": "user", "content": prompt}], temperature=0.3)
    ai_call_record_service.complete_call(db, ai_call, status="SUCCESS")
    record.issues = issues
    record.check_status = "completed"
    record.ai_model = llm_service.model
    db.commit()
    db.refresh(record)
    return {"id": record.id, "check_status": record.check_status, "issues": record.issues}


@router.get("/submissions/{submission_id}/ai-checks")
def list_ai_checks(submission_id: int, db: Session = Depends(get_db)):
    records = db.query(AiCheckRecord).filter(
        AiCheckRecord.submission_id == submission_id, AiCheckRecord.deleted == 0
    ).order_by(AiCheckRecord.created_at.desc()).all()
    return [
        {"id": r.id, "file_id": r.file_id, "file_name": r.file_name,
         "check_status": r.check_status, "check_mode": r.check_mode,
         "check_result": r.check_result, "issues": r.issues, "created_at": r.created_at}
        for r in records
    ]


@router.put("/ai-checks/{check_id}/issues")
def edit_ai_check_issues(
    check_id: int,
    issues_after: str,
    reason: str,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    record = db.query(AiCheckRecord).filter(AiCheckRecord.id == check_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Check record not found")
    history = AiCheckRecordEditHistory(
        submission_id=record.submission_id,
        ai_check_record_id=check_id,
        issues_before=record.issues,
        issues_after=issues_after,
        reason=reason,
        created_by=user.id if user else None,
    )
    record.issues = issues_after
    db.add(history)
    db.commit()
    return {"id": record.id, "issues": record.issues}


# ── Review Process ──────────────────────────────────────────

@router.post("/submissions/{submission_id}/review-processes", status_code=201)
def create_review_process(
    submission_id: int,
    data: ReviewProcessCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    ctx = audit_context_from_request(request, user)
    proc = ReviewProcess(
        submission_id=submission_id,
        type=data.type,
        module=data.module,
        name=data.name,
        description=data.description,
        review_stage="department",
        created_by=ctx.user_id or 1,
    )
    db.add(proc)
    db.flush()
    operation_log_service.log_simple(
        db, ctx, "CREATE", resource_type="review_process", resource_id=proc.id,
        submission_id=submission_id,
    )
    db.commit()
    db.refresh(proc)
    return {"id": proc.id, "status": proc.status, "review_stage": proc.review_stage}


@router.get("/submissions/{submission_id}/review-processes")
def list_review_processes(submission_id: int, db: Session = Depends(get_db)):
    procs = db.query(ReviewProcess).filter(
        ReviewProcess.submission_id == submission_id, ReviewProcess.deleted == 0
    ).all()
    return [{"id": p.id, "type": p.type, "module": p.module, "status": p.status} for p in procs]


@router.post("/review-processes/{process_id}/reviewers", status_code=201)
def add_reviewer(
    process_id: int,
    reviewer_id: int,
    reviewer_name: str,
    review_stage: str = "department",
    db: Session = Depends(get_db),
):
    proc = db.query(ReviewProcess).filter(ReviewProcess.id == process_id).first()
    if not proc:
        raise HTTPException(status_code=404, detail="Process not found")
    rev = ReviewProcessReviewer(
        process_id=process_id,
        submission_id=proc.submission_id,
        reviewer_id=reviewer_id,
        reviewer_name=reviewer_name,
        review_stage=review_stage,
    )
    db.add(rev)
    db.commit()
    return {"id": rev.id}


@router.post("/review-processes/{process_id}/records", status_code=201)
def submit_review(
    process_id: int,
    review_result: str,
    review_comment: Optional[str] = None,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(_get_optional_user),
):
    proc = db.query(ReviewProcess).filter(ReviewProcess.id == process_id).first()
    if not proc:
        raise HTTPException(status_code=404, detail="Process not found")
    rec = ReviewRecord(
        process_id=process_id,
        submission_id=proc.submission_id,
        review_stage=proc.review_stage,
        reviewer_id=user.id if user else None,
        reviewer_name=user.username if user else "system",
        review_result=review_result,
        status=1,
        review_comment=review_comment,
    )
    db.add(rec)
    if review_result == "pass":
        proc.stage_status = 2
    db.commit()
    return {"id": rec.id, "review_result": review_result}
