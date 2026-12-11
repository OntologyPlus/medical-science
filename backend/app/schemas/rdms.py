from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ── 研发项目 ──────────────────────────────────────────

class RDProjectCreate(BaseModel):
    project_code: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    therapeutic_area: Optional[str] = None
    project_type: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    planned_start_date: Optional[datetime] = None
    actual_start_date: Optional[datetime] = None
    planned_end_date: Optional[datetime] = None
    actual_end_date: Optional[datetime] = None
    project_manager_id: Optional[int] = None
    sponsor: Optional[str] = None
    compound_id: Optional[int] = None
    current_phase: Optional[str] = None
    progress_percent: Optional[float] = None
    notes: Optional[str] = None


class RDProjectUpdate(BaseModel):
    project_code: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    therapeutic_area: Optional[str] = None
    project_type: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    planned_start_date: Optional[datetime] = None
    actual_start_date: Optional[datetime] = None
    planned_end_date: Optional[datetime] = None
    actual_end_date: Optional[datetime] = None
    project_manager_id: Optional[int] = None
    sponsor: Optional[str] = None
    compound_id: Optional[int] = None
    current_phase: Optional[str] = None
    progress_percent: Optional[float] = None
    notes: Optional[str] = None


class RDProjectResponse(BaseModel):
    id: int
    project_code: str
    name: str
    description: Optional[str]
    therapeutic_area: Optional[str]
    project_type: Optional[str]
    status: Optional[str]
    priority: Optional[str]
    planned_start_date: Optional[datetime]
    actual_start_date: Optional[datetime]
    planned_end_date: Optional[datetime]
    actual_end_date: Optional[datetime]
    project_manager_id: Optional[int]
    sponsor: Optional[str]
    compound_id: Optional[int]
    current_phase: Optional[str]
    progress_percent: Optional[float]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class RDProjectListResponse(BaseModel):
    id: int
    project_code: str
    name: str
    therapeutic_area: Optional[str]
    project_type: Optional[str]
    status: Optional[str]
    priority: Optional[str]
    current_phase: Optional[str]
    progress_percent: Optional[float]
    planned_start_date: Optional[datetime]
    planned_end_date: Optional[datetime]
    project_manager_id: Optional[int]
    sponsor: Optional[str]

    class Config:
        from_attributes = True


# ── 任务 (WBS) ──────────────────────────────────────────

class RDTaskCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    wbs_code: Optional[str] = None
    status: Optional[str] = None
    progress_percent: Optional[float] = None
    planned_start: Optional[datetime] = None
    planned_end: Optional[datetime] = None
    actual_start: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    estimated_hours: Optional[float] = None
    actual_hours: Optional[float] = None
    depends_on: Optional[list] = None
    assignee_id: Optional[int] = None
    assignee_name: Optional[str] = None
    sort_order: Optional[int] = None
    parent_id: Optional[int] = None
    notes: Optional[str] = None


class RDTaskUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    wbs_code: Optional[str] = None
    status: Optional[str] = None
    progress_percent: Optional[float] = None
    planned_start: Optional[datetime] = None
    planned_end: Optional[datetime] = None
    actual_start: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    estimated_hours: Optional[float] = None
    actual_hours: Optional[float] = None
    depends_on: Optional[list] = None
    assignee_id: Optional[int] = None
    assignee_name: Optional[str] = None
    sort_order: Optional[int] = None
    parent_id: Optional[int] = None
    notes: Optional[str] = None


class RDTaskResponse(BaseModel):
    id: int
    project_id: int
    parent_id: Optional[int]
    name: str
    description: Optional[str]
    wbs_code: Optional[str]
    status: Optional[str]
    progress_percent: Optional[float]
    planned_start: Optional[datetime]
    planned_end: Optional[datetime]
    actual_start: Optional[datetime]
    actual_end: Optional[datetime]
    estimated_hours: Optional[float]
    actual_hours: Optional[float]
    depends_on: Optional[list]
    assignee_id: Optional[int]
    assignee_name: Optional[str]
    sort_order: int
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 里程碑 ──────────────────────────────────────────

class RDMilestoneCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=500)
    milestone_type: Optional[str] = None
    description: Optional[str] = None
    planned_date: Optional[datetime] = None
    actual_date: Optional[datetime] = None
    is_completed: Optional[bool] = None
    task_id: Optional[int] = None
    notes: Optional[str] = None


class RDMilestoneResponse(BaseModel):
    id: int
    project_id: int
    name: str
    milestone_type: Optional[str]
    description: Optional[str]
    planned_date: Optional[datetime]
    actual_date: Optional[datetime]
    is_completed: bool
    task_id: Optional[int]
    notes: Optional[str]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 阶段门控 ──────────────────────────────────────────

class GateReviewCreate(BaseModel):
    gate_name: str = Field(..., min_length=1, max_length=200)
    gate_phase: Optional[str] = None
    review_date: Optional[datetime] = None
    decision: Optional[str] = None
    criteria: Optional[list] = None
    findings: Optional[str] = None
    recommendations: Optional[str] = None
    conditions: Optional[str] = None
    reviewers: Optional[list] = None
    document_path: Optional[str] = None
    notes: Optional[str] = None


class GateReviewResponse(BaseModel):
    id: int
    project_id: int
    gate_name: str
    gate_phase: Optional[str]
    review_date: Optional[datetime]
    decision: Optional[str]
    criteria: Optional[list]
    findings: Optional[str]
    recommendations: Optional[str]
    conditions: Optional[str]
    reviewers: Optional[list]
    document_path: Optional[str]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 资源分配 ──────────────────────────────────────────

class RDResourceCreate(BaseModel):
    resource_type: str = Field(..., min_length=1, max_length=50)
    resource_name: str = Field(..., min_length=1, max_length=200)
    task_id: Optional[int] = None
    allocation_percent: Optional[float] = None
    hours_allocated: Optional[float] = None
    hours_used: Optional[float] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    notes: Optional[str] = None


class RDResourceResponse(BaseModel):
    id: int
    project_id: int
    task_id: Optional[int]
    resource_type: str
    resource_name: str
    allocation_percent: Optional[float]
    hours_allocated: Optional[float]
    hours_used: Optional[float]
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    notes: Optional[str]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── 预算 ──────────────────────────────────────────

class RDBudgetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    year: Optional[int] = None
    total_budget: Optional[float] = None
    total_spent: Optional[float] = None
    currency: Optional[str] = None
    notes: Optional[str] = None


class RDBudgetItemCreate(BaseModel):
    category: Optional[str] = None
    description: Optional[str] = None
    planned_amount: Optional[float] = None
    actual_amount: Optional[float] = None
    variance: Optional[float] = None
    notes: Optional[str] = None


class RDBudgetItemResponse(BaseModel):
    id: int
    budget_id: int
    category: Optional[str]
    description: Optional[str]
    planned_amount: Optional[float]
    actual_amount: Optional[float]
    variance: Optional[float]
    notes: Optional[str]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


class RDBudgetResponse(BaseModel):
    id: int
    project_id: int
    name: str
    year: Optional[int]
    total_budget: Optional[float]
    total_spent: Optional[float]
    currency: Optional[str]
    notes: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    items: Optional[List[RDBudgetItemResponse]] = None

    class Config:
        from_attributes = True


# ── 进度报告 ──────────────────────────────────────────

class RDProgressReportCreate(BaseModel):
    report_type: str = Field(..., min_length=1, max_length=50)
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    summary: Optional[str] = None
    accomplishments: Optional[str] = None
    issues: Optional[str] = None
    risks: Optional[str] = None
    next_steps: Optional[str] = None
    document_path: Optional[str] = None


class RDProgressReportResponse(BaseModel):
    id: int
    project_id: int
    report_type: str
    period_start: Optional[datetime]
    period_end: Optional[datetime]
    summary: Optional[str]
    accomplishments: Optional[str]
    issues: Optional[str]
    risks: Optional[str]
    next_steps: Optional[str]
    document_path: Optional[str]
    created_by: Optional[int]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── RDMS 仪表盘 ──────────────────────────────────────────

class RDProjectDashboardResponse(BaseModel):
    total_projects: int = 0
    active_projects: int = 0
    at_risk_count: int = 0
    completion_rate: float = 0.0
    projects_by_status: dict = {}
    projects_by_phase: dict = {}
    budget_overview: dict = {}
