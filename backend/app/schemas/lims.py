from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


# ── LIMS 样品 ──────────────────────────────────────────

class LIMSSampleCreate(BaseModel):
    sample_id: str = Field(..., min_length=1, max_length=100)
    product_name: Optional[str] = None
    batch_number: Optional[str] = None
    sample_type: Optional[str] = None
    source: Optional[str] = None
    received_date: Optional[datetime] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    storage_location: Optional[str] = None
    storage_condition: Optional[str] = None
    status: Optional[str] = "registered"
    project_id: Optional[int] = None
    notes: Optional[str] = None


class LIMSSampleResponse(BaseModel):
    id: int
    sample_id: str
    product_name: Optional[str] = None
    batch_number: Optional[str] = None
    sample_type: Optional[str] = None
    source: Optional[str] = None
    received_date: Optional[datetime] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    storage_location: Optional[str] = None
    storage_condition: Optional[str] = None
    status: Optional[str] = None
    project_id: Optional[int] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 检测委托 ──────────────────────────────────────────

class LIMSTestRequestCreate(BaseModel):
    sample_id: int
    request_number: str = Field(..., min_length=1, max_length=100)
    test_name: str = Field(..., min_length=1, max_length=200)
    method_id: Optional[int] = None
    specification_id: Optional[int] = None
    priority: Optional[str] = "normal"
    status: Optional[str] = "pending"
    requested_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    requested_by: Optional[int] = None
    assigned_to: Optional[int] = None
    notes: Optional[str] = None


class LIMSTestRequestResponse(BaseModel):
    id: int
    sample_id: int
    request_number: str
    test_name: str
    method_id: Optional[int] = None
    specification_id: Optional[int] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    requested_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    completed_date: Optional[datetime] = None
    requested_by: Optional[int] = None
    assigned_to: Optional[int] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 检测方法 ──────────────────────────────────────────

class LIMSMethodCreate(BaseModel):
    method_code: str = Field(..., min_length=1, max_length=100)
    method_name: str = Field(..., min_length=1, max_length=200)
    version: Optional[str] = "1.0"
    status: Optional[str] = "draft"
    principle: Optional[str] = None
    procedure: Optional[str] = None
    acceptance_criteria: Optional[str] = None
    validation_status: Optional[str] = None
    validation_date: Optional[datetime] = None
    validated_by: Optional[str] = None
    document_path: Optional[str] = None
    notes: Optional[str] = None


class LIMSMethodResponse(BaseModel):
    id: int
    method_code: str
    method_name: str
    version: Optional[str] = None
    status: Optional[str] = None
    principle: Optional[str] = None
    procedure: Optional[str] = None
    acceptance_criteria: Optional[str] = None
    validation_status: Optional[str] = None
    validation_date: Optional[datetime] = None
    validated_by: Optional[str] = None
    document_path: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 质量标准 ──────────────────────────────────────────

class LIMSSpecificationCreate(BaseModel):
    spec_code: str = Field(..., min_length=1, max_length=100)
    spec_name: str = Field(..., min_length=1, max_length=200)
    product_name: Optional[str] = None
    limits: Optional[Any] = None
    version: Optional[str] = "1.0"
    is_active: Optional[bool] = True
    effective_date: Optional[datetime] = None
    notes: Optional[str] = None


class LIMSSpecificationResponse(BaseModel):
    id: int
    spec_code: str
    spec_name: str
    product_name: Optional[str] = None
    limits: Optional[Any] = None
    version: Optional[str] = None
    is_active: Optional[bool] = None
    effective_date: Optional[datetime] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 检测结果 ──────────────────────────────────────────

class LIMSResultCreate(BaseModel):
    test_name: str = Field(..., min_length=1, max_length=200)
    result_value: Optional[float] = None
    result_text: Optional[str] = None
    unit: Optional[str] = None
    specification_limit: Optional[str] = None
    is_oos: Optional[bool] = False
    conforms: Optional[bool] = None
    tested_by: Optional[int] = None
    tested_at: Optional[datetime] = None
    reviewed_by: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    instrument_name: Optional[str] = None
    instrument_id: Optional[str] = None
    notes: Optional[str] = None


class LIMSResultResponse(BaseModel):
    id: int
    test_request_id: int
    test_name: str
    result_value: Optional[float] = None
    result_text: Optional[str] = None
    unit: Optional[str] = None
    specification_limit: Optional[str] = None
    is_oos: Optional[bool] = None
    conforms: Optional[bool] = None
    tested_by: Optional[int] = None
    tested_at: Optional[datetime] = None
    reviewed_by: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    instrument_name: Optional[str] = None
    instrument_id: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 稳定性研究 ──────────────────────────────────────────

class LIMSStabilityStudyCreate(BaseModel):
    study_number: str = Field(..., min_length=1, max_length=100)
    product_name: str = Field(..., min_length=1, max_length=200)
    batch_number: Optional[str] = None
    protocol: Optional[str] = None
    storage_conditions: Optional[Any] = None
    status: Optional[str] = "planned"
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    project_id: Optional[int] = None
    notes: Optional[str] = None


class LIMSStabilityStudyResponse(BaseModel):
    id: int
    study_number: str
    product_name: str
    batch_number: Optional[str] = None
    protocol: Optional[str] = None
    storage_conditions: Optional[Any] = None
    status: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    project_id: Optional[int] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── LIMS 仪表盘 ──────────────────────────────────────────

class LIMSDashboardResponse(BaseModel):
    total_samples: int = 0
    pending_tests: int = 0
    oos_count: int = 0
    completed_today: int = 0
