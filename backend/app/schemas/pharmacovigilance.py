from pydantic import BaseModel, Field, field_validator
from typing import Literal, Optional, List
from datetime import datetime

ICSRSeriousnessValue = Literal["non_serious", "serious"]
ICSROutcomeValue = Literal["recovered", "recovering", "not_recovered", "fatal", "unknown"]
ICSRCausalityValue = Literal[
    "certain", "probable", "possible", "unlikely", "conditional", "unassessable", "not_related"
]
ICSRExpectednessValue = Literal["expected", "unexpected"]
AESeverityValue = Literal["1", "2", "3", "4", "5", "mild", "moderate", "severe", "life_threatening", "fatal"]
_CAUSALITY_ALIASES = {"unrelated": "not_related", "无关": "not_related"}


# ── ICSR ──────────────────────────────────────────

class ICSREventCreate(BaseModel):
    event_term: str = Field(..., min_length=1, max_length=500)
    meddra_llt: Optional[str] = None
    meddra_llt_code: Optional[str] = None
    meddra_pt: Optional[str] = None
    meddra_pt_code: Optional[str] = None
    meddra_soc: Optional[str] = None
    meddra_soc_code: Optional[str] = None
    event_onset_date: Optional[datetime] = None
    event_end_date: Optional[datetime] = None
    severity: Optional[AESeverityValue] = None
    seriousness_criteria: Optional[list] = None
    causality: Optional[ICSRCausalityValue] = None
    expectedness: Optional[ICSRExpectednessValue] = None
    action_taken: Optional[str] = None
    outcome: Optional[ICSROutcomeValue] = None

    @field_validator("causality", mode="before")
    @classmethod
    def _normalize_event_causality(cls, value):
        if value is None:
            return value
        text = str(value).strip()
        return _CAUSALITY_ALIASES.get(text, text)


class ICSREventResponse(BaseModel):
    id: int
    event_term: str
    meddra_llt: Optional[str]
    meddra_llt_code: Optional[str]
    meddra_pt: Optional[str]
    meddra_pt_code: Optional[str]
    meddra_soc: Optional[str]
    meddra_soc_code: Optional[str]
    event_onset_date: Optional[datetime]
    event_end_date: Optional[datetime]
    severity: Optional[str]
    causality: Optional[str]
    expectedness: Optional[str]
    action_taken: Optional[str]
    outcome: Optional[str]

    class Config:
        from_attributes = True


class ICSRCaseCreate(BaseModel):
    study_id: Optional[int] = None
    case_number: str = Field(..., min_length=1, max_length=100)
    seriousness: ICSRSeriousnessValue = "non_serious"
    is_susar: bool = False
    seriousness_criteria: Optional[list] = None
    patient_initials: Optional[str] = None
    patient_age: Optional[str] = None
    patient_age_unit: Optional[str] = None
    patient_gender: Optional[str] = None
    patient_weight: Optional[float] = None
    event_onset_date: Optional[datetime] = None
    event_end_date: Optional[datetime] = None
    report_received_date: Optional[datetime] = None
    reporter_type: Optional[str] = None
    reporter_name: Optional[str] = None
    reporter_country: Optional[str] = None
    drug_name: Optional[str] = None
    drug_indication: Optional[str] = None
    dosage: Optional[str] = None
    route: Optional[str] = None
    causality: Optional[ICSRCausalityValue] = None
    expectedness: Optional[ICSRExpectednessValue] = None
    outcome: Optional[ICSROutcomeValue] = None
    narrative: Optional[str] = None
    notes: Optional[str] = None
    events: Optional[List[ICSREventCreate]] = None

    @field_validator("causality", mode="before")
    @classmethod
    def _normalize_case_causality(cls, value):
        if value is None:
            return value
        text = str(value).strip()
        return _CAUSALITY_ALIASES.get(text, text)


class ICSRCaseUpdate(BaseModel):
    status: Optional[str] = None
    seriousness: Optional[ICSRSeriousnessValue] = None
    is_susar: Optional[bool] = None
    seriousness_criteria: Optional[list] = None
    causality: Optional[ICSRCausalityValue] = None
    expectedness: Optional[ICSRExpectednessValue] = None
    outcome: Optional[ICSROutcomeValue] = None
    narrative: Optional[str] = None
    notes: Optional[str] = None


class ICSRCaseResponse(BaseModel):
    id: int
    study_id: Optional[int]
    safety_report_id: Optional[str]
    case_number: str
    seriousness: str
    is_susar: bool
    seriousness_criteria: Optional[list]
    patient_initials: Optional[str]
    patient_age: Optional[str]
    patient_gender: Optional[str]
    event_onset_date: Optional[datetime]
    event_end_date: Optional[datetime]
    report_received_date: Optional[datetime]
    reporter_type: Optional[str]
    reporter_name: Optional[str]
    reporter_country: Optional[str]
    drug_name: Optional[str]
    drug_indication: Optional[str]
    dosage: Optional[str]
    route: Optional[str]
    causality: Optional[str]
    expectedness: Optional[str]
    outcome: Optional[str]
    status: str
    narrative: Optional[str]
    reviewed_by: Optional[int]
    reviewed_at: Optional[datetime]
    approved_by: Optional[int]
    approved_at: Optional[datetime]
    submission_date: Optional[datetime]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    clock_type: Optional[str] = None
    regulatory_deadline: Optional[datetime] = None
    clock_status: Optional[str] = None
    events: Optional[List[ICSREventResponse]] = None

    class Config:
        from_attributes = True


class ICSRCaseListResponse(BaseModel):
    id: int
    case_number: str
    safety_report_id: Optional[str]
    seriousness: str
    is_susar: bool
    drug_name: Optional[str]
    status: str
    report_received_date: Optional[datetime]
    created_at: Optional[datetime]
    clock_type: Optional[str] = None
    regulatory_deadline: Optional[datetime] = None
    clock_status: Optional[str] = None

    class Config:
        from_attributes = True


# ── MedDRA 搜索 ──────────────────────────────────────────

class MedDRASearchResult(BaseModel):
    llt_code: Optional[str]
    llt_name: Optional[str]
    pt_code: Optional[str]
    pt_name: Optional[str]
    hlt_code: Optional[str]
    hlt_name: Optional[str]
    hlgt_code: Optional[str]
    hlgt_name: Optional[str]
    soc_code: Optional[str]
    soc_name: Optional[str]


# ── 安全信号 ──────────────────────────────────────────

class SignalAssessmentCreate(BaseModel):
    assessment_type: str = "initial"
    conclusion: Optional[str] = None
    recommendation: Optional[str] = None
    action_taken: Optional[str] = None


class SignalAssessmentResponse(BaseModel):
    id: int
    assessment_type: str
    conclusion: Optional[str]
    recommendation: Optional[str]
    action_taken: Optional[str]
    assessed_by: Optional[int]
    assessed_at: Optional[datetime]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


class SafetySignalCreate(BaseModel):
    signal_number: str = Field(..., min_length=1, max_length=100)
    signal_name: str = Field(..., min_length=1, max_length=500)
    meddra_pt: Optional[str] = None
    meddra_soc: Optional[str] = None
    drug_name: Optional[str] = None
    source: Optional[str] = None
    source_detail: Optional[str] = None
    prr: Optional[float] = None
    prr_ci_lower: Optional[float] = None
    prr_ci_upper: Optional[float] = None
    ror: Optional[float] = None
    ror_ci_lower: Optional[float] = None
    ror_ci_upper: Optional[float] = None
    bcpnn_ic: Optional[float] = None
    bcpnn_ic_lower: Optional[float] = None
    priority: str = "medium"
    study_id: Optional[int] = None
    description: Optional[str] = None


class SafetySignalResponse(BaseModel):
    id: int
    signal_number: str
    signal_name: str
    meddra_pt: Optional[str]
    meddra_soc: Optional[str]
    drug_name: Optional[str]
    source: Optional[str]
    prr: Optional[float]
    prr_ci_lower: Optional[float]
    prr_ci_upper: Optional[float]
    ror: Optional[float]
    ror_ci_lower: Optional[float]
    ror_ci_upper: Optional[float]
    bcpnn_ic: Optional[float]
    bcpnn_ic_lower: Optional[float]
    status: str
    priority: str
    study_id: Optional[int]
    validated_by: Optional[int]
    validated_at: Optional[datetime]
    description: Optional[str]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    assessments: Optional[List[SignalAssessmentResponse]] = None

    class Config:
        from_attributes = True


# ── 定期安全性报告 ──────────────────────────────────────────

class PeriodicSafetyReportCreate(BaseModel):
    study_id: Optional[int] = None
    report_type: str = "psur"
    report_number: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=500)
    data_lock_start: Optional[datetime] = None
    data_lock_end: Optional[datetime] = None
    content: Optional[dict] = None
    case_narratives_summary: Optional[str] = None
    sosi_analysis: Optional[dict] = None
    signal_summary: Optional[dict] = None
    rsi_update: Optional[dict] = None
    due_date: Optional[datetime] = None
    notes: Optional[str] = None


class PeriodicSafetyReportResponse(BaseModel):
    id: int
    study_id: Optional[int]
    report_type: str
    report_number: str
    title: str
    data_lock_start: Optional[datetime]
    data_lock_end: Optional[datetime]
    content: Optional[dict]
    status: str
    reviewed_by: Optional[int]
    reviewed_at: Optional[datetime]
    approved_by: Optional[int]
    approved_at: Optional[datetime]
    due_date: Optional[datetime]
    submission_date: Optional[datetime]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 监管提交 ──────────────────────────────────────────

class SafetySubmissionCreate(BaseModel):
    case_id: Optional[int] = None
    report_id: Optional[int] = None
    submission_type: str
    authority: str
    authority_country: Optional[str] = None
    format: Optional[str] = None
    e2b_xml: Optional[str] = None
    regulatory_deadline: Optional[datetime] = None
    notes: Optional[str] = None


class SafetySubmissionResponse(BaseModel):
    id: int
    case_id: Optional[int]
    report_id: Optional[int]
    submission_type: str
    authority: str
    authority_country: Optional[str]
    format: Optional[str]
    status: str
    submission_date: Optional[datetime]
    acknowledgement_date: Optional[datetime]
    authority_reference: Optional[str]
    regulatory_deadline: Optional[datetime]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── PV 仪表盘 ──────────────────────────────────────────

class PVDashboardResponse(BaseModel):
    total_icsr: int = 0
    open_icsr: int = 0
    susar_count: int = 0
    pending_submissions: int = 0
    overdue_submissions: int = 0
    active_signals: int = 0
    icsr_by_status: dict = {}
    icsr_by_seriousness: dict = {}
    icsr_trend: list = []
    signal_by_soc: list = []
