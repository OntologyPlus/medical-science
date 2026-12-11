from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


# ── 仪器 ──────────────────────────────────────────

class InstrumentCreate(BaseModel):
    instrument_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=200)
    instrument_type: Optional[str] = "other"
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    location: Optional[str] = None
    lab: Optional[str] = None
    connection_type: Optional[str] = None
    connection_config: Optional[Any] = None
    is_active: Optional[bool] = True
    last_calibration_date: Optional[datetime] = None
    next_calibration_date: Optional[datetime] = None
    notes: Optional[str] = None


class InstrumentResponse(BaseModel):
    id: int
    instrument_id: str
    name: str
    instrument_type: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    location: Optional[str] = None
    lab: Optional[str] = None
    connection_type: Optional[str] = None
    connection_config: Optional[Any] = None
    is_active: Optional[bool] = None
    last_calibration_date: Optional[datetime] = None
    next_calibration_date: Optional[datetime] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 数据文件 ──────────────────────────────────────────

class SDMSDataFileCreate(BaseModel):
    instrument_id: int
    file_name: str = Field(..., min_length=1, max_length=500)
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    file_hash: Optional[str] = None
    file_format: Optional[str] = None
    data_type: Optional[str] = "other"
    acquisition_date: Optional[datetime] = None
    operator: Optional[str] = None
    experiment_id: Optional[int] = None
    sample_id: Optional[int] = None
    lims_sample_id: Optional[int] = None
    status: Optional[str] = "uploaded"
    parsed_data: Optional[Any] = None
    parse_error: Optional[str] = None
    file_metadata: Optional[Any] = None
    version: Optional[int] = 1
    is_original: Optional[bool] = True
    notes: Optional[str] = None


class SDMSDataFileUpdate(BaseModel):
    status: Optional[str] = None
    parsed_data: Optional[Any] = None
    parse_error: Optional[str] = None
    notes: Optional[str] = None


class SDMSDataFileResponse(BaseModel):
    id: int
    instrument_id: int
    file_name: str
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    file_hash: Optional[str] = None
    file_format: Optional[str] = None
    data_type: Optional[str] = None
    acquisition_date: Optional[datetime] = None
    operator: Optional[str] = None
    experiment_id: Optional[int] = None
    sample_id: Optional[int] = None
    lims_sample_id: Optional[int] = None
    status: Optional[str] = None
    parsed_data: Optional[Any] = None
    parse_error: Optional[str] = None
    file_metadata: Optional[Any] = None
    version: Optional[int] = None
    is_original: Optional[bool] = None
    notes: Optional[str] = None
    uploaded_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 数据版本 ──────────────────────────────────────────

class SDMSDataVersionResponse(BaseModel):
    id: int
    data_file_id: int
    version: int
    file_path: Optional[str] = None
    file_hash: Optional[str] = None
    change_reason: Optional[str] = None
    processed_data: Optional[Any] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 数据趋势 ──────────────────────────────────────────

class SDMSDataTrendResponse(BaseModel):
    id: int
    instrument_id: int
    parameter_name: str
    mean_value: Optional[float] = None
    std_dev: Optional[float] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    trend_direction: Optional[str] = None
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    data_points: Optional[int] = None
    is_oot: Optional[bool] = None
    oot_details: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── SDMS 仪表盘 ──────────────────────────────────────────

class SDMSDashboardResponse(BaseModel):
    total_files: int = 0
    files_by_type: dict = {}
    recent_uploads: int = 0
    oot_count: int = 0
