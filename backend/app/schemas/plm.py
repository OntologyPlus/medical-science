from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


# ── 产品 ──────────────────────────────────────────

class ProductCreate(BaseModel):
    product_code: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=500)
    generic_name: Optional[str] = None
    therapeutic_area: Optional[str] = None
    dosage_form: Optional[str] = None
    route_of_admin: Optional[str] = None
    stage: Optional[str] = "discovery"
    compound_id: Optional[int] = None
    project_id: Optional[int] = None
    indications: Optional[Any] = None
    description: Optional[str] = None
    discovery_date: Optional[datetime] = None
    first_in_human_date: Optional[datetime] = None
    approval_date: Optional[datetime] = None
    launch_date: Optional[datetime] = None
    is_active: Optional[bool] = True
    notes: Optional[str] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    generic_name: Optional[str] = None
    therapeutic_area: Optional[str] = None
    dosage_form: Optional[str] = None
    route_of_admin: Optional[str] = None
    stage: Optional[str] = None
    compound_id: Optional[int] = None
    project_id: Optional[int] = None
    indications: Optional[Any] = None
    description: Optional[str] = None
    discovery_date: Optional[datetime] = None
    first_in_human_date: Optional[datetime] = None
    approval_date: Optional[datetime] = None
    launch_date: Optional[datetime] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class ProductResponse(BaseModel):
    id: int
    product_code: str
    name: str
    generic_name: Optional[str] = None
    therapeutic_area: Optional[str] = None
    dosage_form: Optional[str] = None
    route_of_admin: Optional[str] = None
    stage: Optional[str] = None
    compound_id: Optional[int] = None
    project_id: Optional[int] = None
    indications: Optional[Any] = None
    description: Optional[str] = None
    discovery_date: Optional[datetime] = None
    first_in_human_date: Optional[datetime] = None
    approval_date: Optional[datetime] = None
    launch_date: Optional[datetime] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 配方/工艺 ──────────────────────────────────────────

class FormulationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=500)
    version: Optional[str] = "1.0"
    status: Optional[str] = "development"
    composition: Optional[Any] = None
    process_parameters: Optional[Any] = None
    specifications: Optional[Any] = None
    change_description: Optional[str] = None
    change_reason: Optional[str] = None
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    effective_date: Optional[datetime] = None
    notes: Optional[str] = None


class FormulationResponse(BaseModel):
    id: int
    product_id: int
    name: str
    version: Optional[str] = None
    status: Optional[str] = None
    composition: Optional[Any] = None
    process_parameters: Optional[Any] = None
    specifications: Optional[Any] = None
    change_description: Optional[str] = None
    change_reason: Optional[str] = None
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    effective_date: Optional[datetime] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 技术转移 ──────────────────────────────────────────

class TechTransferCreate(BaseModel):
    transfer_number: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=500)
    transfer_type: Optional[str] = None
    from_site: Optional[str] = None
    to_site: Optional[str] = None
    status: Optional[str] = "planned"
    protocol: Optional[str] = None
    acceptance_criteria: Optional[Any] = None
    results: Optional[Any] = None
    conclusion: Optional[str] = None
    planned_start: Optional[datetime] = None
    actual_start: Optional[datetime] = None
    planned_end: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    responsible_person: Optional[str] = None
    notes: Optional[str] = None


class TechTransferResponse(BaseModel):
    id: int
    product_id: int
    transfer_number: str
    title: str
    transfer_type: Optional[str] = None
    from_site: Optional[str] = None
    to_site: Optional[str] = None
    status: Optional[str] = None
    protocol: Optional[str] = None
    acceptance_criteria: Optional[Any] = None
    results: Optional[Any] = None
    conclusion: Optional[str] = None
    planned_start: Optional[datetime] = None
    actual_start: Optional[datetime] = None
    planned_end: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    responsible_person: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── PLM 仪表盘 ──────────────────────────────────────────

class PLMDashboardResponse(BaseModel):
    total_products: int = 0
    by_stage: dict = {}
    by_therapeutic_area: dict = {}
