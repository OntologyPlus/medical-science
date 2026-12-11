from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ── CAPA ──────────────────────────────────────────

class CAPACreate(BaseModel):
    capa_number: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    source: Optional[str] = None
    source_reference: Optional[str] = None
    is_corrective: bool = True
    is_preventive: bool = False
    status: Optional[str] = None
    root_cause: Optional[str] = None
    root_cause_method: Optional[str] = None
    corrective_action: Optional[str] = None
    preventive_action: Optional[str] = None
    deviation_id: Optional[int] = None
    responsible_person: Optional[str] = None
    assignee_id: Optional[int] = None
    due_date: Optional[datetime] = None
    implementation_date: Optional[datetime] = None
    verification_date: Optional[datetime] = None
    closure_date: Optional[datetime] = None
    verification_method: Optional[str] = None
    verification_result: Optional[str] = None
    effectiveness_check: Optional[str] = None
    notes: Optional[str] = None


class CAPAUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    source: Optional[str] = None
    source_reference: Optional[str] = None
    is_corrective: Optional[bool] = None
    is_preventive: Optional[bool] = None
    status: Optional[str] = None
    root_cause: Optional[str] = None
    root_cause_method: Optional[str] = None
    corrective_action: Optional[str] = None
    preventive_action: Optional[str] = None
    deviation_id: Optional[int] = None
    responsible_person: Optional[str] = None
    assignee_id: Optional[int] = None
    due_date: Optional[datetime] = None
    implementation_date: Optional[datetime] = None
    verification_date: Optional[datetime] = None
    closure_date: Optional[datetime] = None
    verification_method: Optional[str] = None
    verification_result: Optional[str] = None
    effectiveness_check: Optional[str] = None
    notes: Optional[str] = None


class CAPAResponse(BaseModel):
    id: int
    capa_number: str
    title: str
    description: Optional[str]
    source: Optional[str]
    source_reference: Optional[str]
    is_corrective: bool
    is_preventive: bool
    status: Optional[str]
    root_cause: Optional[str]
    root_cause_method: Optional[str]
    corrective_action: Optional[str]
    preventive_action: Optional[str]
    deviation_id: Optional[int]
    responsible_person: Optional[str]
    assignee_id: Optional[int]
    due_date: Optional[datetime]
    implementation_date: Optional[datetime]
    verification_date: Optional[datetime]
    closure_date: Optional[datetime]
    verification_method: Optional[str]
    verification_result: Optional[str]
    effectiveness_check: Optional[str]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class CAPAListResponse(BaseModel):
    id: int
    capa_number: str
    title: str
    source: Optional[str]
    is_corrective: bool
    is_preventive: bool
    status: Optional[str]
    responsible_person: Optional[str]
    due_date: Optional[datetime]
    closure_date: Optional[datetime]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 偏差 ──────────────────────────────────────────

class DeviationCreate(BaseModel):
    deviation_number: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    deviation_class: Optional[str] = None
    deviation_type: Optional[str] = None
    status: Optional[str] = None
    discovery_date: Optional[datetime] = None
    discovery_location: Optional[str] = None
    impact_assessment: Optional[str] = None
    impact_on_product: Optional[str] = None
    impact_on_patient: Optional[str] = None
    investigation_summary: Optional[str] = None
    root_cause: Optional[str] = None
    capa_id: Optional[int] = None
    responsible_person: Optional[str] = None
    due_date: Optional[datetime] = None
    closure_date: Optional[datetime] = None
    notes: Optional[str] = None


class DeviationUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    deviation_class: Optional[str] = None
    deviation_type: Optional[str] = None
    status: Optional[str] = None
    discovery_date: Optional[datetime] = None
    discovery_location: Optional[str] = None
    impact_assessment: Optional[str] = None
    impact_on_product: Optional[str] = None
    impact_on_patient: Optional[str] = None
    investigation_summary: Optional[str] = None
    root_cause: Optional[str] = None
    capa_id: Optional[int] = None
    responsible_person: Optional[str] = None
    due_date: Optional[datetime] = None
    closure_date: Optional[datetime] = None
    notes: Optional[str] = None


class DeviationResponse(BaseModel):
    id: int
    deviation_number: str
    title: str
    description: Optional[str]
    deviation_class: Optional[str]
    deviation_type: Optional[str]
    status: Optional[str]
    discovery_date: Optional[datetime]
    discovery_location: Optional[str]
    impact_assessment: Optional[str]
    impact_on_product: Optional[str]
    impact_on_patient: Optional[str]
    investigation_summary: Optional[str]
    root_cause: Optional[str]
    capa_id: Optional[int]
    responsible_person: Optional[str]
    due_date: Optional[datetime]
    closure_date: Optional[datetime]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 变更控制 ──────────────────────────────────────────

class ChangeControlCreate(BaseModel):
    change_number: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    change_type: Optional[str] = None
    status: Optional[str] = None
    impact: Optional[str] = None
    impact_assessment: Optional[str] = None
    affected_documents: Optional[list] = None
    affected_systems: Optional[list] = None
    proposed_by: Optional[str] = None
    reviewed_by: Optional[str] = None
    approved_by: Optional[str] = None
    proposed_date: Optional[datetime] = None
    approval_date: Optional[datetime] = None
    implementation_date: Optional[datetime] = None
    closure_date: Optional[datetime] = None
    implementation_plan: Optional[str] = None
    implementation_result: Optional[str] = None
    capa_required: bool = False
    capa_id: Optional[int] = None
    notes: Optional[str] = None


class ChangeControlUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    change_type: Optional[str] = None
    status: Optional[str] = None
    impact: Optional[str] = None
    impact_assessment: Optional[str] = None
    affected_documents: Optional[list] = None
    affected_systems: Optional[list] = None
    proposed_by: Optional[str] = None
    reviewed_by: Optional[str] = None
    approved_by: Optional[str] = None
    proposed_date: Optional[datetime] = None
    approval_date: Optional[datetime] = None
    implementation_date: Optional[datetime] = None
    closure_date: Optional[datetime] = None
    implementation_plan: Optional[str] = None
    implementation_result: Optional[str] = None
    capa_required: Optional[bool] = None
    capa_id: Optional[int] = None
    notes: Optional[str] = None


class ChangeControlResponse(BaseModel):
    id: int
    change_number: str
    title: str
    description: Optional[str]
    change_type: Optional[str]
    status: Optional[str]
    impact: Optional[str]
    impact_assessment: Optional[str]
    affected_documents: Optional[list]
    affected_systems: Optional[list]
    proposed_by: Optional[str]
    reviewed_by: Optional[str]
    approved_by: Optional[str]
    proposed_date: Optional[datetime]
    approval_date: Optional[datetime]
    implementation_date: Optional[datetime]
    closure_date: Optional[datetime]
    implementation_plan: Optional[str]
    implementation_result: Optional[str]
    capa_required: bool
    capa_id: Optional[int]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── OOS/OOT ──────────────────────────────────────────

class OOSInvestigationCreate(BaseModel):
    oos_number: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=500)
    investigation_type: str
    product_name: Optional[str] = None
    batch_number: Optional[str] = None
    test_name: Optional[str] = None
    specification: Optional[str] = None
    result_value: Optional[float] = None
    limit_value: Optional[float] = None
    unit: Optional[str] = None
    phase_i_findings: Optional[str] = None
    phase_i_conclusion: Optional[str] = None
    phase_ii_findings: Optional[str] = None
    phase_ii_conclusion: Optional[str] = None
    root_cause: Optional[str] = None
    is_confirmed_oos: Optional[bool] = None
    conclusion: Optional[str] = None
    capa_required: bool = False
    capa_id: Optional[int] = None
    status: Optional[str] = None
    responsible_person: Optional[str] = None
    due_date: Optional[datetime] = None
    closure_date: Optional[datetime] = None
    notes: Optional[str] = None


class OOSInvestigationUpdate(BaseModel):
    title: Optional[str] = None
    investigation_type: Optional[str] = None
    product_name: Optional[str] = None
    batch_number: Optional[str] = None
    test_name: Optional[str] = None
    specification: Optional[str] = None
    result_value: Optional[float] = None
    limit_value: Optional[float] = None
    unit: Optional[str] = None
    phase_i_findings: Optional[str] = None
    phase_i_conclusion: Optional[str] = None
    phase_ii_findings: Optional[str] = None
    phase_ii_conclusion: Optional[str] = None
    root_cause: Optional[str] = None
    is_confirmed_oos: Optional[bool] = None
    conclusion: Optional[str] = None
    capa_required: Optional[bool] = None
    capa_id: Optional[int] = None
    status: Optional[str] = None
    responsible_person: Optional[str] = None
    due_date: Optional[datetime] = None
    closure_date: Optional[datetime] = None
    notes: Optional[str] = None


class OOSInvestigationResponse(BaseModel):
    id: int
    oos_number: str
    title: str
    investigation_type: Optional[str]
    product_name: Optional[str]
    batch_number: Optional[str]
    test_name: Optional[str]
    specification: Optional[str]
    result_value: Optional[float]
    limit_value: Optional[float]
    unit: Optional[str]
    phase_i_findings: Optional[str]
    phase_i_conclusion: Optional[str]
    phase_ii_findings: Optional[str]
    phase_ii_conclusion: Optional[str]
    root_cause: Optional[str]
    is_confirmed_oos: Optional[bool]
    conclusion: Optional[str]
    capa_required: bool
    capa_id: Optional[int]
    status: Optional[str]
    responsible_person: Optional[str]
    due_date: Optional[datetime]
    closure_date: Optional[datetime]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── SOP ──────────────────────────────────────────

class SOPDocumentCreate(BaseModel):
    sop_number: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=500)
    category: Optional[str] = None
    version: str = "1.0"
    status: Optional[str] = None
    content: Optional[str] = None
    document_path: Optional[str] = None
    author: Optional[str] = None
    reviewer: Optional[str] = None
    approver: Optional[str] = None
    effective_date: Optional[datetime] = None
    review_date: Optional[datetime] = None
    retirement_date: Optional[datetime] = None
    training_required: bool = True
    training_deadline_days: Optional[int] = None
    notes: Optional[str] = None


class SOPDocumentUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    version: Optional[str] = None
    status: Optional[str] = None
    content: Optional[str] = None
    document_path: Optional[str] = None
    author: Optional[str] = None
    reviewer: Optional[str] = None
    approver: Optional[str] = None
    effective_date: Optional[datetime] = None
    review_date: Optional[datetime] = None
    retirement_date: Optional[datetime] = None
    training_required: Optional[bool] = None
    training_deadline_days: Optional[int] = None
    notes: Optional[str] = None


class SOPDocumentResponse(BaseModel):
    id: int
    sop_number: str
    title: str
    category: Optional[str]
    version: Optional[str]
    status: Optional[str]
    content: Optional[str]
    document_path: Optional[str]
    author: Optional[str]
    reviewer: Optional[str]
    approver: Optional[str]
    effective_date: Optional[datetime]
    review_date: Optional[datetime]
    retirement_date: Optional[datetime]
    training_required: bool
    training_deadline_days: Optional[int]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 质量指标 ──────────────────────────────────────────

class QualityMetricResponse(BaseModel):
    id: int
    metric_name: str
    category: Optional[str]
    period: Optional[str]
    target_value: Optional[float]
    actual_value: Optional[float]
    unit: Optional[str]
    trend: Optional[str]
    notes: Optional[str]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── QMS 仪表盘 ──────────────────────────────────────────

class QMSDashboardResponse(BaseModel):
    open_capas: int = 0
    open_deviations: int = 0
    open_changes: int = 0
    open_oos: int = 0
    capa_closure_rate: float = 0.0
    deviation_trend: list = []
    quality_metrics: List[QualityMetricResponse] = []
