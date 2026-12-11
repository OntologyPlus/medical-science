from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class EquipmentCategory(str, enum.Enum):
    analytical = "analytical"
    production = "production"
    safety = "safety"
    general = "general"
    it = "it"
    other = "other"


class EquipmentStatus(str, enum.Enum):
    active = "active"
    under_maintenance = "under_maintenance"
    out_of_service = "out_of_service"
    retired = "retired"


class CalibrationStatus(str, enum.Enum):
    current = "current"
    due_soon = "due_soon"
    overdue = "overdue"
    not_applicable = "not_applicable"


class MaintenanceType(str, enum.Enum):
    preventive = "preventive"
    corrective = "corrective"
    emergency = "emergency"
    qualification = "qualification"


# ── 设备台账 ──────────────────────────────────────────

class Equipment(Base):
    """设备台账"""
    __tablename__ = "equipment"
    __table_args__ = (
        Index("idx_equipment_category_status", "category", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    equipment_id = Column(String(100), nullable=False, unique=True)
    name = Column(String(500), nullable=False)
    # 分类
    category = Column(SAEnum(EquipmentCategory), default=EquipmentCategory.analytical, nullable=False)
    # 设备信息
    manufacturer = Column(String(200), nullable=True)
    model = Column(String(200), nullable=True)
    serial_number = Column(String(100), nullable=True)
    asset_number = Column(String(100), nullable=True)
    # 位置
    location = Column(String(200), nullable=True)
    lab = Column(String(200), nullable=True)
    room = Column(String(200), nullable=True)
    # 状态
    status = Column(SAEnum(EquipmentStatus), default=EquipmentStatus.active, nullable=False)
    # 日期
    purchase_date = Column(DateTime, nullable=True)
    installation_date = Column(DateTime, nullable=True)
    commissioning_date = Column(DateTime, nullable=True)
    retirement_date = Column(DateTime, nullable=True)
    # 价值
    purchase_cost = Column(Float, nullable=True)
    currency = Column(String(10), default="CNY", nullable=True)
    # 校准
    calibration_status = Column(SAEnum(CalibrationStatus), default=CalibrationStatus.not_applicable, nullable=False)
    last_calibration_date = Column(DateTime, nullable=True)
    next_calibration_date = Column(DateTime, nullable=True)
    calibration_interval_days = Column(Integer, nullable=True)
    calibration_vendor = Column(String(200), nullable=True)
    # IQ/OQ/PQ
    qualification_status = Column(String(50), nullable=True)  # not_started/iq/oq/pq/qualified
    qualification_date = Column(DateTime, nullable=True)
    # 关联SDMS仪器
    sdms_instrument_id = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    reservations = rel("EquipmentReservation", back_populates="equipment", lazy="select", cascade="all, delete-orphan")
    maintenance_records = rel("MaintenanceRecord", back_populates="equipment", lazy="select", cascade="all, delete-orphan")
    usage_logs = rel("EquipmentUsageLog", back_populates="equipment", lazy="select", cascade="all, delete-orphan")


# ── 预约使用 ──────────────────────────────────────────

class EquipmentReservation(Base):
    """设备预约"""
    __tablename__ = "equipment_reservations"
    __table_args__ = (
        Index("idx_equip_res_equipment_date", "equipment_id", "start_time"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    equipment_id = Column(BigInteger, ForeignKey("equipment.id"), nullable=False, index=True)
    # 预约信息
    title = Column(String(200), nullable=False)
    purpose = Column(Text, nullable=True)
    # 时间
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    # 预约人
    reserved_by = Column(String(200), nullable=True)
    reserved_by_id = Column(BigInteger, nullable=True)
    # 关联
    experiment_id = Column(BigInteger, ForeignKey("experiment_records.id"), nullable=True)
    project_id = Column(BigInteger, nullable=True)
    # 状态
    status = Column(String(50), default="confirmed", nullable=False)  # confirmed/cancelled/completed
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    equipment = rel("Equipment", back_populates="reservations")


# ── 维保记录 ──────────────────────────────────────────

class MaintenanceRecord(Base):
    """保养/维修记录"""
    __tablename__ = "equipment_maintenance"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    equipment_id = Column(BigInteger, ForeignKey("equipment.id"), nullable=False, index=True)
    # 维保类型
    maintenance_type = Column(SAEnum(MaintenanceType), default=MaintenanceType.preventive, nullable=False)
    # 描述
    description = Column(Text, nullable=False)
    # 日期
    maintenance_date = Column(DateTime, nullable=True)
    completion_date = Column(DateTime, nullable=True)
    # 执行人
    performed_by = Column(String(200), nullable=True)
    # 结果
    result = Column(Text, nullable=True)
    findings = Column(Text, nullable=True)
    # 费用
    cost = Column(Float, nullable=True)
    # 附件
    report_path = Column(String(500), nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    equipment = rel("Equipment", back_populates="maintenance_records")


# ── 使用日志 ──────────────────────────────────────────

class EquipmentUsageLog(Base):
    """设备使用日志"""
    __tablename__ = "equipment_usage_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    equipment_id = Column(BigInteger, ForeignKey("equipment.id"), nullable=False, index=True)
    # 使用信息
    usage_date = Column(DateTime, nullable=True)
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    duration_hours = Column(Float, nullable=True)
    # 使用人
    user_name = Column(String(200), nullable=True)
    user_id = Column(BigInteger, nullable=True)
    # 用途
    purpose = Column(String(500), nullable=True)
    experiment_id = Column(BigInteger, ForeignKey("experiment_records.id"), nullable=True)
    sample_id = Column(String(100), nullable=True)
    # 状态
    equipment_condition = Column(String(50), nullable=True)  # normal/abnormal
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    equipment = rel("Equipment", back_populates="usage_logs")
