from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ── 研究中心 ──────────────────────────────────────────

class SiteContactCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    role: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    is_primary: bool = False


class SiteContactResponse(BaseModel):
    id: int
    name: str
    role: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    is_primary: bool

    class Config:
        from_attributes = True


class SiteCreate(BaseModel):
    study_id: int
    site_number: str = Field(..., min_length=1, max_length=50)
    site_name: str = Field(..., min_length=1, max_length=500)
    institution: Optional[str] = None
    country: Optional[str] = None
    province: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    pi_name: Optional[str] = None
    pi_email: Optional[str] = None
    pi_phone: Optional[str] = None
    bed_count: Optional[int] = None
    specialty: Optional[str] = None
    enrollment_target: Optional[int] = None
    notes: Optional[str] = None
    contacts: Optional[List[SiteContactCreate]] = None


class SiteUpdate(BaseModel):
    site_name: Optional[str] = None
    status: Optional[str] = None
    institution: Optional[str] = None
    country: Optional[str] = None
    province: Optional[str] = None
    city: Optional[str] = None
    pi_name: Optional[str] = None
    pi_email: Optional[str] = None
    pi_phone: Optional[str] = None
    enrollment_target: Optional[int] = None
    selection_date: Optional[datetime] = None
    activation_date: Optional[datetime] = None
    closure_date: Optional[datetime] = None
    notes: Optional[str] = None


class SiteResponse(BaseModel):
    id: int
    study_id: int
    site_number: str
    site_name: str
    institution: Optional[str]
    country: Optional[str]
    province: Optional[str]
    city: Optional[str]
    pi_name: Optional[str]
    pi_email: Optional[str]
    pi_phone: Optional[str]
    bed_count: Optional[int]
    specialty: Optional[str]
    status: str
    enrollment_target: Optional[int]
    selection_date: Optional[datetime]
    activation_date: Optional[datetime]
    closure_date: Optional[datetime]
    notes: Optional[str]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    contacts: Optional[List[SiteContactResponse]] = None

    class Config:
        from_attributes = True


class SiteListResponse(BaseModel):
    id: int
    site_number: str
    site_name: str
    country: Optional[str]
    city: Optional[str]
    pi_name: Optional[str]
    status: str
    enrollment_target: Optional[int]
    activation_date: Optional[datetime]

    class Config:
        from_attributes = True


# ── 监查访视 ──────────────────────────────────────────

class VisitFindingCreate(BaseModel):
    category: str
    severity: Optional[str] = None
    description: str
    recommendation: Optional[str] = None
    capa_required: bool = False


class VisitFindingResponse(BaseModel):
    id: int
    category: str
    severity: Optional[str]
    description: str
    recommendation: Optional[str]
    capa_required: bool
    status: str
    resolved_at: Optional[datetime]

    class Config:
        from_attributes = True


class MonitoringVisitCreate(BaseModel):
    study_id: int
    site_id: int
    visit_type: str = "MV"
    planned_date: Optional[datetime] = None
    monitor_name: Optional[str] = None
    visit_scope: Optional[str] = None


class MonitoringVisitUpdate(BaseModel):
    status: Optional[str] = None
    actual_date: Optional[datetime] = None
    visit_scope: Optional[str] = None
    visit_findings: Optional[str] = None
    action_items: Optional[str] = None
    report_status: Optional[str] = None
    follow_up_required: Optional[bool] = None
    follow_up_date: Optional[datetime] = None
    notes: Optional[str] = None


class MonitoringVisitResponse(BaseModel):
    id: int
    study_id: int
    site_id: int
    visit_type: str
    status: str
    planned_date: Optional[datetime]
    actual_date: Optional[datetime]
    monitor_id: Optional[int]
    monitor_name: Optional[str]
    visit_scope: Optional[str]
    visit_findings: Optional[str]
    action_items: Optional[str]
    report_file_path: Optional[str]
    report_status: Optional[str]
    follow_up_required: bool
    follow_up_date: Optional[datetime]
    notes: Optional[str]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    findings: Optional[List[VisitFindingResponse]] = None

    class Config:
        from_attributes = True


# ── 合同与预算 ──────────────────────────────────────────

class SiteBudgetItemCreate(BaseModel):
    category: str
    description: Optional[str] = None
    unit_price: Optional[float] = None
    quantity: Optional[int] = None
    total: Optional[float] = None


class SiteBudgetItemResponse(BaseModel):
    id: int
    category: str
    description: Optional[str]
    unit_price: Optional[float]
    quantity: Optional[int]
    total: Optional[float]
    paid_amount: Optional[float]
    payment_status: str

    class Config:
        from_attributes = True


class SiteContractCreate(BaseModel):
    site_id: int
    contract_type: str
    total_amount: Optional[float] = None
    currency: str = "CNY"
    budget_items: Optional[List[SiteBudgetItemCreate]] = None


class SiteContractResponse(BaseModel):
    id: int
    site_id: int
    contract_type: str
    status: str
    total_amount: Optional[float]
    currency: Optional[str]
    contract_file_path: Optional[str]
    signing_date: Optional[datetime]
    effective_date: Optional[datetime]
    expiry_date: Optional[datetime]
    budget_items: Optional[List[SiteBudgetItemResponse]] = None
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 风险管理 ──────────────────────────────────────────

class RiskIndicatorCreate(BaseModel):
    study_id: int
    name: str = Field(..., min_length=1, max_length=200)
    category: str
    description: Optional[str] = None
    watch_threshold: Optional[float] = None
    alert_threshold: Optional[float] = None
    action_threshold: Optional[float] = None
    calculation_method: Optional[str] = None
    unit: Optional[str] = None
    review_frequency: Optional[str] = None


class RiskIndicatorResponse(BaseModel):
    id: int
    study_id: int
    name: str
    category: str
    description: Optional[str]
    watch_threshold: Optional[float]
    alert_threshold: Optional[float]
    action_threshold: Optional[float]
    calculation_method: Optional[str]
    unit: Optional[str]
    review_frequency: Optional[str]
    is_active: bool
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


class RiskAssessmentCreate(BaseModel):
    indicator_id: int
    site_id: Optional[int] = None
    measured_value: Optional[float] = None
    status: str = "normal"
    risk_level: str = "low"
    trend: Optional[str] = None
    root_cause: Optional[str] = None
    mitigation_action: Optional[str] = None
    responsible_person: Optional[str] = None
    due_date: Optional[datetime] = None
    notes: Optional[str] = None


class RiskAssessmentResponse(BaseModel):
    id: int
    indicator_id: int
    site_id: Optional[int]
    assessment_date: Optional[datetime]
    measured_value: Optional[float]
    status: str
    risk_level: str
    trend: Optional[str]
    root_cause: Optional[str]
    mitigation_action: Optional[str]
    responsible_person: Optional[str]
    due_date: Optional[datetime]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── CTMS 仪表盘 ──────────────────────────────────────────

class CTMSDashboardResponse(BaseModel):
    total_sites: int = 0
    active_sites: int = 0
    total_enrolled: int = 0
    enrollment_target: int = 0
    enrollment_rate: float = 0.0
    pending_visits: int = 0
    open_findings: int = 0
    active_risks: int = 0
    site_status_distribution: dict = {}
    enrollment_trend: list = []
    risk_heatmap: list = []
