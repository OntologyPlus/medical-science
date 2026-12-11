from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


# ── 设备 ──────────────────────────────────────────

class EquipmentCreate(BaseModel):
    equipment_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=500)
    category: Optional[str] = "analytical"
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    asset_number: Optional[str] = None
    location: Optional[str] = None
    lab: Optional[str] = None
    room: Optional[str] = None
    status: Optional[str] = "active"
    purchase_date: Optional[datetime] = None
    installation_date: Optional[datetime] = None
    commissioning_date: Optional[datetime] = None
    retirement_date: Optional[datetime] = None
    purchase_cost: Optional[float] = None
    currency: Optional[str] = "CNY"
    calibration_status: Optional[str] = "not_applicable"
    last_calibration_date: Optional[datetime] = None
    next_calibration_date: Optional[datetime] = None
    calibration_interval_days: Optional[int] = None
    calibration_vendor: Optional[str] = None
    qualification_status: Optional[str] = None
    qualification_date: Optional[datetime] = None
    sdms_instrument_id: Optional[int] = None
    notes: Optional[str] = None


class EquipmentUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    asset_number: Optional[str] = None
    location: Optional[str] = None
    lab: Optional[str] = None
    room: Optional[str] = None
    status: Optional[str] = None
    purchase_date: Optional[datetime] = None
    installation_date: Optional[datetime] = None
    commissioning_date: Optional[datetime] = None
    retirement_date: Optional[datetime] = None
    purchase_cost: Optional[float] = None
    currency: Optional[str] = None
    calibration_status: Optional[str] = None
    last_calibration_date: Optional[datetime] = None
    next_calibration_date: Optional[datetime] = None
    calibration_interval_days: Optional[int] = None
    calibration_vendor: Optional[str] = None
    qualification_status: Optional[str] = None
    qualification_date: Optional[datetime] = None
    sdms_instrument_id: Optional[int] = None
    notes: Optional[str] = None


class EquipmentResponse(BaseModel):
    id: int
    equipment_id: str
    name: str
    category: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    asset_number: Optional[str] = None
    location: Optional[str] = None
    lab: Optional[str] = None
    room: Optional[str] = None
    status: Optional[str] = None
    purchase_date: Optional[datetime] = None
    installation_date: Optional[datetime] = None
    commissioning_date: Optional[datetime] = None
    retirement_date: Optional[datetime] = None
    purchase_cost: Optional[float] = None
    currency: Optional[str] = None
    calibration_status: Optional[str] = None
    last_calibration_date: Optional[datetime] = None
    next_calibration_date: Optional[datetime] = None
    calibration_interval_days: Optional[int] = None
    calibration_vendor: Optional[str] = None
    qualification_status: Optional[str] = None
    qualification_date: Optional[datetime] = None
    sdms_instrument_id: Optional[int] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 预约 ──────────────────────────────────────────

class EquipmentReservationCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    purpose: Optional[str] = None
    start_time: datetime
    end_time: datetime
    reserved_by: Optional[str] = None
    reserved_by_id: Optional[int] = None
    experiment_id: Optional[int] = None
    project_id: Optional[int] = None
    status: Optional[str] = "confirmed"
    notes: Optional[str] = None


class EquipmentReservationResponse(BaseModel):
    id: int
    equipment_id: int
    title: str
    purpose: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    reserved_by: Optional[str] = None
    reserved_by_id: Optional[int] = None
    experiment_id: Optional[int] = None
    project_id: Optional[int] = None
    status: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 维保记录 ──────────────────────────────────────────

class MaintenanceRecordCreate(BaseModel):
    maintenance_type: Optional[str] = "preventive"
    description: str
    maintenance_date: Optional[datetime] = None
    completion_date: Optional[datetime] = None
    performed_by: Optional[str] = None
    result: Optional[str] = None
    findings: Optional[str] = None
    cost: Optional[float] = None
    report_path: Optional[str] = None
    notes: Optional[str] = None


class MaintenanceRecordResponse(BaseModel):
    id: int
    equipment_id: int
    maintenance_type: Optional[str] = None
    description: Optional[str] = None
    maintenance_date: Optional[datetime] = None
    completion_date: Optional[datetime] = None
    performed_by: Optional[str] = None
    result: Optional[str] = None
    findings: Optional[str] = None
    cost: Optional[float] = None
    report_path: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 使用日志 ──────────────────────────────────────────

class EquipmentUsageLogCreate(BaseModel):
    usage_date: Optional[datetime] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration_hours: Optional[float] = None
    user_name: Optional[str] = None
    user_id: Optional[int] = None
    purpose: Optional[str] = None
    experiment_id: Optional[int] = None
    sample_id: Optional[str] = None
    equipment_condition: Optional[str] = None
    remarks: Optional[str] = None


class EquipmentUsageLogResponse(BaseModel):
    id: int
    equipment_id: int
    usage_date: Optional[datetime] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration_hours: Optional[float] = None
    user_name: Optional[str] = None
    user_id: Optional[int] = None
    purpose: Optional[str] = None
    experiment_id: Optional[int] = None
    sample_id: Optional[str] = None
    equipment_condition: Optional[str] = None
    remarks: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── Equipment 仪表盘 ──────────────────────────────────────────

class EquipmentDashboardResponse(BaseModel):
    total_equipment: int = 0
    active_count: int = 0
    due_calibration_count: int = 0
    upcoming_reservations: int = 0
    maintenance_pending: int = 0
