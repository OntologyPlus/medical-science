from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


# ── 申报项目 ──────────────────────────────────────────

class RegulatorySubmissionCreate(BaseModel):
    submission_number: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=500)
    submission_type: Optional[str] = "IND"
    authority: Optional[str] = "NMPA_CDE"
    authority_reference: Optional[str] = None
    status: Optional[str] = "preparing"
    product_id: Optional[int] = None
    project_id: Optional[int] = None
    study_id: Optional[int] = None
    ectd_sequence: Optional[str] = None
    ectd_compilation_status: Optional[str] = None
    planned_submission_date: Optional[datetime] = None
    actual_submission_date: Optional[datetime] = None
    approval_date: Optional[datetime] = None
    regulatory_lead: Optional[str] = None
    summary: Optional[str] = None
    notes: Optional[str] = None


class RegulatorySubmissionUpdate(BaseModel):
    title: Optional[str] = None
    submission_type: Optional[str] = None
    authority: Optional[str] = None
    authority_reference: Optional[str] = None
    status: Optional[str] = None
    product_id: Optional[int] = None
    project_id: Optional[int] = None
    study_id: Optional[int] = None
    ectd_sequence: Optional[str] = None
    ectd_compilation_status: Optional[str] = None
    planned_submission_date: Optional[datetime] = None
    actual_submission_date: Optional[datetime] = None
    approval_date: Optional[datetime] = None
    regulatory_lead: Optional[str] = None
    summary: Optional[str] = None
    notes: Optional[str] = None


class RegulatorySubmissionResponse(BaseModel):
    id: int
    submission_number: str
    title: str
    submission_type: Optional[str] = None
    authority: Optional[str] = None
    authority_reference: Optional[str] = None
    status: Optional[str] = None
    product_id: Optional[int] = None
    project_id: Optional[int] = None
    study_id: Optional[int] = None
    ectd_sequence: Optional[str] = None
    ectd_compilation_status: Optional[str] = None
    planned_submission_date: Optional[datetime] = None
    actual_submission_date: Optional[datetime] = None
    approval_date: Optional[datetime] = None
    regulatory_lead: Optional[str] = None
    summary: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 申报时间线 ──────────────────────────────────────────

class SubmissionTimelineCreate(BaseModel):
    milestone: str = Field(..., min_length=1, max_length=200)
    planned_date: Optional[datetime] = None
    actual_date: Optional[datetime] = None
    is_completed: Optional[bool] = False
    description: Optional[str] = None
    outcome: Optional[str] = None
    notes: Optional[str] = None


class SubmissionTimelineResponse(BaseModel):
    id: int
    submission_id: int
    milestone: str
    planned_date: Optional[datetime] = None
    actual_date: Optional[datetime] = None
    is_completed: Optional[bool] = None
    description: Optional[str] = None
    outcome: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 监管问题 ──────────────────────────────────────────

class RegulatoryQuestionCreate(BaseModel):
    question_number: Optional[str] = None
    question_text: str
    question_category: Optional[str] = None
    received_date: Optional[datetime] = None
    response_deadline: Optional[datetime] = None
    response_text: Optional[str] = None
    response_status: Optional[str] = "open"
    responded_date: Optional[datetime] = None
    assigned_to: Optional[str] = None
    notes: Optional[str] = None


class RegulatoryQuestionUpdate(BaseModel):
    question_number: Optional[str] = None
    question_text: Optional[str] = None
    question_category: Optional[str] = None
    received_date: Optional[datetime] = None
    response_deadline: Optional[datetime] = None
    response_text: Optional[str] = None
    response_status: Optional[str] = None
    responded_date: Optional[datetime] = None
    assigned_to: Optional[str] = None
    notes: Optional[str] = None


class RegulatoryQuestionResponse(BaseModel):
    id: int
    submission_id: int
    question_number: Optional[str] = None
    question_text: Optional[str] = None
    question_category: Optional[str] = None
    received_date: Optional[datetime] = None
    response_deadline: Optional[datetime] = None
    response_text: Optional[str] = None
    response_status: Optional[str] = None
    responded_date: Optional[datetime] = None
    assigned_to: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── eCTD 模块 ──────────────────────────────────────────

class eCTDModuleCreate(BaseModel):
    section: str = Field(..., min_length=1, max_length=50)
    section_title: Optional[str] = None
    file_path: Optional[str] = None
    file_name: Optional[str] = None
    status: Optional[str] = "not_started"
    content_summary: Optional[str] = None
    version: Optional[str] = "1.0"
    completeness_percent: Optional[float] = 0
    author: Optional[str] = None
    reviewer: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    notes: Optional[str] = None


class eCTDModuleUpdate(BaseModel):
    section: Optional[str] = None
    section_title: Optional[str] = None
    file_path: Optional[str] = None
    file_name: Optional[str] = None
    status: Optional[str] = None
    content_summary: Optional[str] = None
    version: Optional[str] = None
    completeness_percent: Optional[float] = None
    author: Optional[str] = None
    reviewer: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    notes: Optional[str] = None


class eCTDModuleResponse(BaseModel):
    id: int
    submission_id: int
    section: str
    section_title: Optional[str] = None
    file_path: Optional[str] = None
    file_name: Optional[str] = None
    status: Optional[str] = None
    content_summary: Optional[str] = None
    version: Optional[str] = None
    completeness_percent: Optional[float] = None
    author: Optional[str] = None
    reviewer: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 监管沟通 ──────────────────────────────────────────

class RegulatoryCommunicationCreate(BaseModel):
    communication_type: str = Field(..., min_length=1, max_length=50)
    communication_date: Optional[datetime] = None
    topic: str = Field(..., min_length=1, max_length=500)
    questions: Optional[Any] = None
    responses: Optional[Any] = None
    internal_participants: Optional[Any] = None
    authority_participants: Optional[Any] = None
    meeting_minutes_path: Optional[str] = None
    briefing_document_path: Optional[str] = None
    notes: Optional[str] = None


class RegulatoryCommunicationResponse(BaseModel):
    id: int
    submission_id: Optional[int] = None
    communication_type: str
    communication_date: Optional[datetime] = None
    topic: str
    questions: Optional[Any] = None
    responses: Optional[Any] = None
    internal_participants: Optional[Any] = None
    authority_participants: Optional[Any] = None
    meeting_minutes_path: Optional[str] = None
    briefing_document_path: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── Regulatory 仪表盘 ──────────────────────────────────────────

class RegulatoryDashboardResponse(BaseModel):
    total_submissions: int = 0
    by_status: dict = {}
    by_authority: dict = {}
    upcoming_deadlines: int = 0
    open_questions: int = 0
