from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


# ── 物料 ──────────────────────────────────────────

class MaterialCreate(BaseModel):
    material_code: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=500)
    material_type: Optional[str] = "reagent"
    category: Optional[str] = None
    cas_number: Optional[str] = None
    catalog_number: Optional[str] = None
    specification: Optional[str] = None
    grade: Optional[str] = None
    hazard_class: Optional[str] = None
    un_number: Optional[str] = None
    sds_path: Optional[str] = None
    storage_condition: Optional[str] = None
    shelf_life_days: Optional[int] = None
    preferred_supplier: Optional[str] = None
    supplier_part_number: Optional[str] = None
    unit_price: Optional[float] = None
    currency: Optional[str] = "CNY"
    current_quantity: Optional[float] = 0
    minimum_quantity: Optional[float] = None
    unit: Optional[str] = None
    status: Optional[str] = "in_stock"
    project_id: Optional[int] = None
    notes: Optional[str] = None


class MaterialUpdate(BaseModel):
    name: Optional[str] = None
    material_type: Optional[str] = None
    category: Optional[str] = None
    cas_number: Optional[str] = None
    catalog_number: Optional[str] = None
    specification: Optional[str] = None
    grade: Optional[str] = None
    hazard_class: Optional[str] = None
    un_number: Optional[str] = None
    sds_path: Optional[str] = None
    storage_condition: Optional[str] = None
    shelf_life_days: Optional[int] = None
    preferred_supplier: Optional[str] = None
    supplier_part_number: Optional[str] = None
    unit_price: Optional[float] = None
    currency: Optional[str] = None
    current_quantity: Optional[float] = None
    minimum_quantity: Optional[float] = None
    unit: Optional[str] = None
    status: Optional[str] = None
    project_id: Optional[int] = None
    notes: Optional[str] = None


class MaterialResponse(BaseModel):
    id: int
    material_code: str
    name: str
    material_type: Optional[str] = None
    category: Optional[str] = None
    cas_number: Optional[str] = None
    catalog_number: Optional[str] = None
    specification: Optional[str] = None
    grade: Optional[str] = None
    hazard_class: Optional[str] = None
    un_number: Optional[str] = None
    sds_path: Optional[str] = None
    storage_condition: Optional[str] = None
    shelf_life_days: Optional[int] = None
    preferred_supplier: Optional[str] = None
    supplier_part_number: Optional[str] = None
    unit_price: Optional[float] = None
    currency: Optional[str] = None
    current_quantity: Optional[float] = None
    minimum_quantity: Optional[float] = None
    unit: Optional[str] = None
    status: Optional[str] = None
    project_id: Optional[int] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 批次 ──────────────────────────────────────────

class MaterialLotCreate(BaseModel):
    lot_number: str = Field(..., min_length=1, max_length=100)
    quantity: Optional[float] = None
    remaining_quantity: Optional[float] = None
    unit: Optional[str] = None
    received_date: Optional[datetime] = None
    manufacture_date: Optional[datetime] = None
    expiry_date: Optional[datetime] = None
    supplier: Optional[str] = None
    supplier_lot: Optional[str] = None
    coa_path: Optional[str] = None
    inspection_status: Optional[str] = "pending"
    storage_location: Optional[str] = None
    notes: Optional[str] = None


class MaterialLotResponse(BaseModel):
    id: int
    material_id: int
    lot_number: str
    quantity: Optional[float] = None
    remaining_quantity: Optional[float] = None
    unit: Optional[str] = None
    received_date: Optional[datetime] = None
    manufacture_date: Optional[datetime] = None
    expiry_date: Optional[datetime] = None
    supplier: Optional[str] = None
    supplier_lot: Optional[str] = None
    coa_path: Optional[str] = None
    inspection_status: Optional[str] = None
    storage_location: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 领用记录 ──────────────────────────────────────────

class MaterialUsageCreate(BaseModel):
    quantity: float
    unit: Optional[str] = None
    usage_date: Optional[datetime] = None
    purpose: Optional[str] = None
    experiment_id: Optional[int] = None
    project_id: Optional[int] = None
    used_by: Optional[str] = None
    used_by_id: Optional[int] = None
    notes: Optional[str] = None


class MaterialUsageResponse(BaseModel):
    id: int
    lot_id: int
    quantity: Optional[float] = None
    unit: Optional[str] = None
    usage_date: Optional[datetime] = None
    purpose: Optional[str] = None
    experiment_id: Optional[int] = None
    project_id: Optional[int] = None
    used_by: Optional[str] = None
    used_by_id: Optional[int] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 采购申请 ──────────────────────────────────────────

class PurchaseRequestCreate(BaseModel):
    request_number: str = Field(..., min_length=1, max_length=100)
    material_id: Optional[int] = None
    material_name: str = Field(..., min_length=1, max_length=500)
    specification: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    estimated_cost: Optional[float] = None
    actual_cost: Optional[float] = None
    currency: Optional[str] = "CNY"
    supplier: Optional[str] = None
    status: Optional[str] = "requested"
    required_date: Optional[datetime] = None
    ordered_date: Optional[datetime] = None
    received_date: Optional[datetime] = None
    requested_by: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    project_id: Optional[int] = None
    notes: Optional[str] = None


class PurchaseRequestUpdate(BaseModel):
    material_name: Optional[str] = None
    specification: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    estimated_cost: Optional[float] = None
    actual_cost: Optional[float] = None
    currency: Optional[str] = None
    supplier: Optional[str] = None
    status: Optional[str] = None
    required_date: Optional[datetime] = None
    ordered_date: Optional[datetime] = None
    received_date: Optional[datetime] = None
    requested_by: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    project_id: Optional[int] = None
    notes: Optional[str] = None


class PurchaseRequestResponse(BaseModel):
    id: int
    request_number: str
    material_id: Optional[int] = None
    material_name: str
    specification: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    estimated_cost: Optional[float] = None
    actual_cost: Optional[float] = None
    currency: Optional[str] = None
    supplier: Optional[str] = None
    status: Optional[str] = None
    required_date: Optional[datetime] = None
    ordered_date: Optional[datetime] = None
    received_date: Optional[datetime] = None
    requested_by: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    project_id: Optional[int] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── Inventory 仪表盘 ──────────────────────────────────────────

class InventoryDashboardResponse(BaseModel):
    total_materials: int = 0
    low_stock_count: int = 0
    expiring_soon_count: int = 0
    pending_purchases: int = 0
    total_value: float = 0
