from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


# ──────────────────── Drug Schemas ────────────────────

class DrugCreate(BaseModel):
    """新增药物请求"""
    name: str = Field(..., min_length=1, max_length=500)
    name_en: Optional[str] = None
    target: Optional[str] = None
    manufacturer: Optional[str] = None
    phase: Optional[str] = None
    indications: Optional[list[str]] = None
    approval_dates: Optional[dict] = None  # {cn, us, eu, jp}
    description: Optional[str] = None


class DrugResponse(BaseModel):
    """药物响应"""
    id: int
    name: str
    name_en: Optional[str] = None
    target: Optional[str] = None
    manufacturer: Optional[str] = None
    phase: Optional[str] = None
    indications: Optional[list] = None
    approval_dates: Optional[dict] = None
    description: Optional[str] = None
    trial_count: int = 0
    milestone_count: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ──────────────────── Trial Schemas ────────────────────

class TrialCreate(BaseModel):
    """新增临床试验请求"""
    drug_id: int
    nct_number: Optional[str] = None
    title: str = Field(..., min_length=1)
    phase: Optional[str] = None
    design: Optional[dict] = None
    enrollment_count: Optional[int] = None
    primary_endpoints: Optional[list[dict]] = None
    secondary_endpoints: Optional[list[dict]] = None
    inclusion_criteria: Optional[str] = None
    exclusion_criteria: Optional[str] = None
    start_date: Optional[str] = None
    status: Optional[str] = None


class TrialResponse(BaseModel):
    """临床试验响应"""
    id: int
    drug_id: int
    nct_number: Optional[str] = None
    title: str
    phase: Optional[str] = None
    design: Optional[dict] = None
    enrollment_count: Optional[int] = None
    primary_endpoints: Optional[list] = None
    secondary_endpoints: Optional[list] = None
    inclusion_criteria: Optional[str] = None
    exclusion_criteria: Optional[str] = None
    start_date: Optional[datetime] = None
    completion_date: Optional[datetime] = None
    status: Optional[str] = None
    results_available: bool = False
    results_summary: Optional[dict] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ──────────────────── Milestone Schemas ────────────────────

class MilestoneCreate(BaseModel):
    """新增里程碑请求"""
    drug_id: int
    event_type: str  # ind / nda / phase_start / completion / approval / rejection
    event_date: Optional[str] = None
    description: Optional[str] = None
    region: Optional[str] = None  # cn / us / eu / jp


class MilestoneResponse(BaseModel):
    """里程碑响应"""
    id: int
    drug_id: int
    event_type: str
    event_date: Optional[datetime] = None
    description: Optional[str] = None
    region: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ──────────────────── Regulatory Info Schema ────────────────────

class RegulatoryInfoCreate(BaseModel):
    """新增监管信息请求"""
    drug_id: int
    agency: str  # fda / ema / cde / pmda
    action_type: str  # approval / acceptance / rejection
    action_date: Optional[str] = None
    description: Optional[str] = None


class RegulatoryInfoResponse(BaseModel):
    """监管信息响应"""
    id: int
    drug_id: int
    agency: str
    action_type: str
    action_date: Optional[datetime] = None
    description: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ──────────────────── Analysis Schemas ────────────────────

class CompetitiveAnalysisResponse(BaseModel):
    """靶点竞争分析响应"""
    target: str
    drugs: list[dict] = Field(
        default_factory=list,
        description="药物列表 [{name, phase, manufacturer, key_results}]",
    )
    drug_count: int = 0
    phase_distribution: dict = Field(
        default_factory=dict,
        description="各阶段药物数量 {I: n, II: n, III: n, approved: n}",
    )


class MonthlyReportRequest(BaseModel):
    """月度竞品报告生成请求"""
    disease_area: Optional[str] = None
    target: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    date_range: Optional[list[str]] = None
    drug_ids: Optional[list[int]] = None


class MonthlyReportResponse(BaseModel):
    """月度竞品报告响应"""
    period: str
    new_trials: list[dict] = Field(default_factory=list)
    phase_changes: list[dict] = Field(default_factory=list)
    regulatory_updates: list[dict] = Field(default_factory=list)
    key_events: list[dict] = Field(default_factory=list)


# ──────────────────── List / Pagination Schemas ────────────────────

class DrugListResponse(BaseModel):
    """药物列表响应"""
    items: list[DrugResponse] = []
    total: int = 0


class TrialListResponse(BaseModel):
    """试验列表响应"""
    items: list[TrialResponse] = []
    total: int = 0


class BatchSyncRequest(BaseModel):
    """批量同步请求"""
    drug_ids: Optional[list[int]] = None
    condition: Optional[str] = None
    nct_ids: Optional[list[str]] = None


class SyncResponse(BaseModel):
    """同步操作响应"""
    message: str
    synced_count: int = 0
    errors: list[str] = Field(default_factory=list)
