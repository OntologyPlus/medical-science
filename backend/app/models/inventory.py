from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class MaterialType(str, enum.Enum):
    reagent = "reagent"
    solvent = "solvent"
    consumable = "consumable"
    reference_standard = "reference_standard"
    control_sample = "control_sample"
    catalyst = "catalyst"
    buffer = "buffer"
    medium = "medium"
    other = "other"


class MaterialStatus(str, enum.Enum):
    in_stock = "in_stock"
    low_stock = "low_stock"
    out_of_stock = "out_of_stock"
    expired = "expired"
    discontinued = "discontinued"


class PurchaseStatus(str, enum.Enum):
    requested = "requested"
    approved = "approved"
    ordered = "ordered"
    received = "received"
    cancelled = "cancelled"


# ── 物料主数据 ──────────────────────────────────────────

class Material(Base):
    """物料主数据"""
    __tablename__ = "inventory_materials"
    __table_args__ = (
        Index("idx_inv_material_type_status", "material_type", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    material_code = Column(String(100), nullable=False, unique=True)
    name = Column(String(500), nullable=False)
    # 分类
    material_type = Column(SAEnum(MaterialType), default=MaterialType.reagent, nullable=False)
    category = Column(String(100), nullable=True)  # chemical/biological/safety/other
    # 规格信息
    cas_number = Column(String(50), nullable=True)
    catalog_number = Column(String(100), nullable=True)
    specification = Column(String(200), nullable=True)
    grade = Column(String(50), nullable=True)  # AR/GR/CP/LR/HPLC/MS
    # 安全
    hazard_class = Column(String(50), nullable=True)
    un_number = Column(String(50), nullable=True)
    sds_path = Column(String(500), nullable=True)
    # 存储
    storage_condition = Column(String(200), nullable=True)
    shelf_life_days = Column(Integer, nullable=True)
    # 供应商
    preferred_supplier = Column(String(200), nullable=True)
    supplier_part_number = Column(String(100), nullable=True)
    unit_price = Column(Float, nullable=True)
    currency = Column(String(10), default="CNY", nullable=True)
    # 库存
    current_quantity = Column(Float, default=0, nullable=True)
    minimum_quantity = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    # 状态
    status = Column(SAEnum(MaterialStatus), default=MaterialStatus.in_stock, nullable=False)
    # 关联项目
    project_id = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    lots = rel("MaterialLot", back_populates="material", lazy="select", cascade="all, delete-orphan")


# ── 批次管理 ──────────────────────────────────────────

class MaterialLot(Base):
    """物料批次"""
    __tablename__ = "inventory_lots"
    __table_args__ = (
        Index("idx_inv_lot_material_expiry", "material_id", "expiry_date"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    material_id = Column(BigInteger, ForeignKey("inventory_materials.id"), nullable=False, index=True)
    lot_number = Column(String(100), nullable=False)
    # 数量
    quantity = Column(Float, nullable=True)
    remaining_quantity = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    # 日期
    received_date = Column(DateTime, nullable=True)
    manufacture_date = Column(DateTime, nullable=True)
    expiry_date = Column(DateTime, nullable=True)
    # 供应商
    supplier = Column(String(200), nullable=True)
    supplier_lot = Column(String(100), nullable=True)
    # COA
    coa_path = Column(String(500), nullable=True)
    # 检验状态
    inspection_status = Column(String(50), default="pending", nullable=False)  # pending/accepted/rejected/quarantined
    # 存储
    storage_location = Column(String(200), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    material = rel("Material", back_populates="lots")
    usages = rel("MaterialUsage", back_populates="lot", lazy="select", cascade="all, delete-orphan")


# ── 领用记录 ──────────────────────────────────────────

class MaterialUsage(Base):
    """物料领用记录"""
    __tablename__ = "inventory_usages"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    lot_id = Column(BigInteger, ForeignKey("inventory_lots.id"), nullable=False, index=True)
    # 领用信息
    quantity = Column(Float, nullable=False)
    unit = Column(String(50), nullable=True)
    usage_date = Column(DateTime, nullable=True)
    # 用途
    purpose = Column(String(200), nullable=True)
    experiment_id = Column(BigInteger, ForeignKey("experiment_records.id"), nullable=True)
    project_id = Column(BigInteger, nullable=True)
    # 领用人
    used_by = Column(String(200), nullable=True)
    used_by_id = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    lot = rel("MaterialLot", back_populates="usages")


# ── 采购申请 ──────────────────────────────────────────

class PurchaseRequest(Base):
    """采购申请"""
    __tablename__ = "inventory_purchase_requests"
    __table_args__ = (
        Index("idx_inv_purchase_status", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    request_number = Column(String(100), nullable=False, unique=True)
    # 物料
    material_id = Column(BigInteger, ForeignKey("inventory_materials.id"), nullable=True, index=True)
    material_name = Column(String(500), nullable=False)
    specification = Column(String(200), nullable=True)
    # 数量
    quantity = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    # 预算
    estimated_cost = Column(Float, nullable=True)
    actual_cost = Column(Float, nullable=True)
    currency = Column(String(10), default="CNY", nullable=True)
    # 供应商
    supplier = Column(String(200), nullable=True)
    # 状态
    status = Column(SAEnum(PurchaseStatus), default=PurchaseStatus.requested, nullable=False)
    # 日期
    required_date = Column(DateTime, nullable=True)
    ordered_date = Column(DateTime, nullable=True)
    received_date = Column(DateTime, nullable=True)
    # 审批
    requested_by = Column(String(200), nullable=True)
    approved_by = Column(String(200), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    # 关联项目
    project_id = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
