from typing import Optional
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.dependencies.audit_context import audit_context_from_request
from app.models.regulatory import (
    RegulatorySubmission, SubmissionTimeline, RegulatoryQuestion,
    eCTDModule, RegulatoryCommunication,
    SubmissionStatus, QuestionStatus,
)
from app.schemas.regulatory import (
    RegulatorySubmissionCreate, RegulatorySubmissionUpdate, RegulatorySubmissionResponse,
    SubmissionTimelineCreate, SubmissionTimelineResponse,
    RegulatoryQuestionCreate, RegulatoryQuestionUpdate, RegulatoryQuestionResponse,
    eCTDModuleCreate, eCTDModuleUpdate, eCTDModuleResponse,
    RegulatoryCommunicationCreate, RegulatoryCommunicationResponse,
    RegulatoryDashboardResponse,
)
from app.services.operation_log_service import operation_log_service
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/regulatory", tags=["Regulatory"])


# ── 申报项目 ──────────────────────────────────────────

@router.get("/submissions", response_model=list[RegulatorySubmissionResponse], summary="申报项目列表")
def list_submissions(
    status: Optional[str] = None,
    authority: Optional[str] = None,
    submission_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(RegulatorySubmission)
    if status:
        query = query.filter(RegulatorySubmission.status == status)
    if authority:
        query = query.filter(RegulatorySubmission.authority == authority)
    if submission_type:
        query = query.filter(RegulatorySubmission.submission_type == submission_type)
    query = query.order_by(RegulatorySubmission.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.get("/submissions/{submission_id}", response_model=RegulatorySubmissionResponse, summary="申报项目详情")
def get_submission(submission_id: int, db: Session = Depends(get_db)):
    submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    return submission


@router.post("/submissions", response_model=RegulatorySubmissionResponse, status_code=201, summary="创建申报项目")
def create_submission(data: RegulatorySubmissionCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    submission = RegulatorySubmission(created_by=user.id, **data.model_dump())
    db.add(submission)
    db.flush()
    ctx = audit_context_from_request(request)
    ctx.user_id = user.id
    operation_log_service.log_simple(
        db, ctx, "CREATE", resource_type="regulatory_submission", resource_id=submission.id,
        submission_id=submission.id, change_summary=f"Created submission {submission.submission_number}",
    )
    db.commit()
    db.refresh(submission)
    return submission


@router.put("/submissions/{submission_id}", response_model=RegulatorySubmissionResponse, summary="更新申报项目")
def update_submission(submission_id: int, data: RegulatorySubmissionUpdate, request: Request, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    before = {"status": submission.status.value if hasattr(submission.status, "value") else str(submission.status)}
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(submission, key, value)
    ctx = audit_context_from_request(request)
    ctx.user_id = user.id
    operation_log_service.log_simple(
        db, ctx, "UPDATE", resource_type="regulatory_submission", resource_id=submission_id,
        submission_id=submission_id,
        detail={"before": before, "after": update_data},
        change_summary="Updated regulatory submission",
    )
    db.commit()
    db.refresh(submission)
    return submission


# ── 申报时间线 ──────────────────────────────────────────

@router.get("/submissions/{submission_id}/timelines", response_model=list[SubmissionTimelineResponse], summary="时间线列表")
def list_timelines(submission_id: int, db: Session = Depends(get_db)):
    submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    return (
        db.query(SubmissionTimeline)
        .filter(SubmissionTimeline.submission_id == submission_id)
        .order_by(SubmissionTimeline.planned_date)
        .all()
    )


@router.post("/submissions/{submission_id}/timelines", response_model=SubmissionTimelineResponse, status_code=201, summary="创建时间线里程碑")
def create_timeline(submission_id: int, data: SubmissionTimelineCreate, db: Session = Depends(get_db)):
    submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    timeline = SubmissionTimeline(submission_id=submission_id, **data.model_dump())
    db.add(timeline)
    db.commit()
    db.refresh(timeline)
    return timeline


# ── 监管问题 ──────────────────────────────────────────

@router.get("/submissions/{submission_id}/questions", response_model=list[RegulatoryQuestionResponse], summary="监管问题列表")
def list_questions(submission_id: int, db: Session = Depends(get_db)):
    submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    return (
        db.query(RegulatoryQuestion)
        .filter(RegulatoryQuestion.submission_id == submission_id)
        .order_by(RegulatoryQuestion.created_at.desc())
        .all()
    )


@router.post("/submissions/{submission_id}/questions", response_model=RegulatoryQuestionResponse, status_code=201, summary="创建监管问题")
def create_question(submission_id: int, data: RegulatoryQuestionCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    question = RegulatoryQuestion(submission_id=submission_id, created_by=user.id, **data.model_dump())
    db.add(question)
    db.commit()
    db.refresh(question)
    return question


@router.put("/questions/{question_id}", response_model=RegulatoryQuestionResponse, summary="更新监管问题")
def update_question(question_id: int, data: RegulatoryQuestionUpdate, db: Session = Depends(get_db)):
    question = db.query(RegulatoryQuestion).filter(RegulatoryQuestion.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(question, key, value)
    db.commit()
    db.refresh(question)
    return question


# ── eCTD 模块 ──────────────────────────────────────────

@router.get("/submissions/{submission_id}/ectd-modules", response_model=list[eCTDModuleResponse], summary="eCTD模块列表")
def list_ectd_modules(submission_id: int, db: Session = Depends(get_db)):
    submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    return (
        db.query(eCTDModule)
        .filter(eCTDModule.submission_id == submission_id)
        .order_by(eCTDModule.section)
        .all()
    )


@router.post("/submissions/{submission_id}/ectd-modules", response_model=eCTDModuleResponse, status_code=201, summary="创建eCTD模块")
def create_ectd_module(submission_id: int, data: eCTDModuleCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    module = eCTDModule(submission_id=submission_id, created_by=user.id, **data.model_dump())
    db.add(module)
    db.commit()
    db.refresh(module)
    return module


@router.put("/ectd-modules/{module_id}", response_model=eCTDModuleResponse, summary="更新eCTD模块")
def update_ectd_module(module_id: int, data: eCTDModuleUpdate, db: Session = Depends(get_db)):
    module = db.query(eCTDModule).filter(eCTDModule.id == module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="eCTD module not found")
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(module, key, value)
    db.commit()
    db.refresh(module)
    return module


# ── 监管沟通 ──────────────────────────────────────────

@router.get("/submissions/{submission_id}/communications", response_model=list[RegulatoryCommunicationResponse], summary="监管沟通列表")
def list_communications(submission_id: int, db: Session = Depends(get_db)):
    submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    return (
        db.query(RegulatoryCommunication)
        .filter(RegulatoryCommunication.submission_id == submission_id)
        .order_by(RegulatoryCommunication.communication_date.desc())
        .all()
    )


@router.post("/submissions/{submission_id}/communications", response_model=RegulatoryCommunicationResponse, status_code=201, summary="创建监管沟通")
def create_communication(submission_id: int, data: RegulatoryCommunicationCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    submission = db.query(RegulatorySubmission).filter(RegulatorySubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    communication = RegulatoryCommunication(submission_id=submission_id, created_by=user.id, **data.model_dump())
    db.add(communication)
    db.commit()
    db.refresh(communication)
    return communication


# ── Regulatory 仪表盘 ──────────────────────────────────────────

@router.get("/dashboard", response_model=RegulatoryDashboardResponse, summary="Regulatory仪表盘")
def get_regulatory_dashboard(db: Session = Depends(get_db)):
    total_submissions = db.query(func.count(RegulatorySubmission.id)).scalar() or 0

    # By status
    status_rows = (
        db.query(RegulatorySubmission.status, func.count(RegulatorySubmission.id))
        .group_by(RegulatorySubmission.status)
        .all()
    )
    by_status = {str(row[0]): row[1] for row in status_rows if row[0] is not None}

    # By authority
    authority_rows = (
        db.query(RegulatorySubmission.authority, func.count(RegulatorySubmission.id))
        .group_by(RegulatorySubmission.authority)
        .all()
    )
    by_authority = {str(row[0]): row[1] for row in authority_rows if row[0] is not None}

    # Upcoming deadlines (next 30 days)
    thirty_days_later = datetime.now() + timedelta(days=30)
    upcoming_deadlines = (
        db.query(func.count(SubmissionTimeline.id))
        .filter(
            SubmissionTimeline.is_completed == False,
            SubmissionTimeline.planned_date <= thirty_days_later,
            SubmissionTimeline.planned_date >= datetime.now(),
        )
        .scalar() or 0
    )

    # Open questions
    open_questions = (
        db.query(func.count(RegulatoryQuestion.id))
        .filter(RegulatoryQuestion.response_status == QuestionStatus.open)
        .scalar() or 0
    )

    return RegulatoryDashboardResponse(
        total_submissions=total_submissions,
        by_status=by_status,
        by_authority=by_authority,
        upcoming_deadlines=upcoming_deadlines,
        open_questions=open_questions,
    )
