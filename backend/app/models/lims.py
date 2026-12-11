from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class LIMSSampleStatus(str, enum.Enum):
    registered = "registered"
    received = "received"
    in_testing = "in_testing"
    completed = "completed"
    approved = "approved"
    rejected = "rejected"
    archived = "archived"


class TestTaskStatus(str, enum.Enum):
    pending = "pending"
    in_progress = "in_progress"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class MethodStatus(str, enum.Enum):
    draft = "draft"
    under_validation = "under_validation"
    validated = "validated"
    retired = "retired"


class StabilityStatus(str, enum.Enum):
    planned = "planned"
    in_progress = "in_progress"
    completed = "completed"
    failed = "failed"


# ── LIMS 样品 ──────────────────────────────────────────

class LIMSSample(Base):
    __tablename__ = "lims_samples"
    __table_args__ = (
        Index("idx_lims_sample_status_product", "status", "product_name"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    sample_id = Column(String(100), nullable=False, unique=True)
    # 产品信息
    product_name = Column(String(200), nullable=True)
    batch_number = Column(String(100), nullable=True)
    sample_type = Column(String(50), nullable=True)  # raw_material/intermediate/finished_product/stability/retained
    # 来源
    source = Column(String(200), nullable=True)
    received_date = Column(DateTime, nullable=True)
    # 数量
    quantity = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    # 存储
    storage_location = Column(String(200), nullable=True)
    storage_condition = Column(String(200), nullable=True)
    # 状态
    status = Column(SAEnum(LIMSSampleStatus), default=LIMSSampleStatus.registered, nullable=False)
    # 关联项目
    project_id = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    test_requests = rel("LIMSTestRequest", back_populates="sample", lazy="select", cascade="all, delete-orphan")


# ── 检测委托 ──────────────────────────────────────────

class LIMSTestRequest(Base):
    __tablename__ = "lims_test_requests"
    __table_args__ = (
        Index("idx_lims_test_req_sample_status", "sample_id", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    sample_id = Column(BigInteger, ForeignKey("lims_samples.id"), nullable=False, index=True)
    request_number = Column(String(100), nullable=False, unique=True)
    # 委托信息
    test_name = Column(String(200), nullable=False)
    method_id = Column(BigInteger, ForeignKey("lims_methods.id"), nullable=True)
    specification_id = Column(BigInteger, ForeignKey("lims_specifications.id"), nullable=True)
    # 优先级
    priority = Column(String(20), default="normal", nullable=False)  # urgent/high/normal/low
    # 状态
    status = Column(SAEnum(TestTaskStatus), default=TestTaskStatus.pending, nullable=False)
    # 日期
    requested_date = Column(DateTime, nullable=True)
    due_date = Column(DateTime, nullable=True)
    completed_date = Column(DateTime, nullable=True)
    # 委托人
    requested_by = Column(BigInteger, nullable=True)
    assigned_to = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    sample = rel("LIMSSample", back_populates="test_requests")
    results = rel("LIMSResult", back_populates="test_request", lazy="select", cascade="all, delete-orphan")


# ── 检测方法 ──────────────────────────────────────────

class LIMSMethod(Base):
    __tablename__ = "lims_methods"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    method_code = Column(String(100), nullable=False, unique=True)
    method_name = Column(String(200), nullable=False)
    # 版本
    version = Column(String(20), default="1.0", nullable=False)
    # 状态
    status = Column(SAEnum(MethodStatus), default=MethodStatus.draft, nullable=False)
    # 方法内容
    principle = Column(Text, nullable=True)
    procedure = Column(Text, nullable=True)
    acceptance_criteria = Column(Text, nullable=True)
    # 验证
    validation_status = Column(String(50), nullable=True)
    validation_date = Column(DateTime, nullable=True)
    validated_by = Column(String(200), nullable=True)
    # 附件
    document_path = Column(String(500), nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── 质量标准 ──────────────────────────────────────────

class LIMSSpecification(Base):
    __tablename__ = "lims_specifications"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    spec_code = Column(String(100), nullable=False, unique=True)
    spec_name = Column(String(200), nullable=False)
    product_name = Column(String(200), nullable=True)
    # 限度
    limits = Column(JSON, nullable=True)  # [{test_name, unit, lower_limit, upper_limit, test_method}]
    # 版本
    version = Column(String(20), default="1.0", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    effective_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── 检测结果 ──────────────────────────────────────────

class LIMSResult(Base):
    __tablename__ = "lims_results"
    __table_args__ = (
        Index("idx_lims_result_request", "test_request_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    test_request_id = Column(BigInteger, ForeignKey("lims_test_requests.id"), nullable=False, index=True)
    # 检测项
    test_name = Column(String(200), nullable=False)
    # 结果
    result_value = Column(Float, nullable=True)
    result_text = Column(String(500), nullable=True)
    unit = Column(String(50), nullable=True)
    # 判定
    specification_limit = Column(String(200), nullable=True)
    is_oos = Column(Boolean, default=False, nullable=False)
    conforms = Column(Boolean, nullable=True)
    # 操作人
    tested_by = Column(BigInteger, nullable=True)
    tested_at = Column(DateTime, nullable=True)
    reviewed_by = Column(BigInteger, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    # 仪器
    instrument_name = Column(String(200), nullable=True)
    instrument_id = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    test_request = rel("LIMSTestRequest", back_populates="results")


# ── 稳定性研究 ──────────────────────────────────────────

class LIMSStabilityStudy(Base):
    __tablename__ = "lims_stability_studies"
    __table_args__ = (
        Index("idx_lims_stability_product_status", "product_name", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_number = Column(String(100), nullable=False, unique=True)
    product_name = Column(String(200), nullable=False)
    batch_number = Column(String(100), nullable=True)
    # 方案
    protocol = Column(Text, nullable=True)
    storage_conditions = Column(JSON, nullable=True)  # [{condition, temperature, humidity}]
    # 状态
    status = Column(SAEnum(StabilityStatus), default=StabilityStatus.planned, nullable=False)
    # 日期
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    # 关联项目
    project_id = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    timepoints = rel("LIMSStabilityTimepoint", back_populates="study", lazy="select", cascade="all, delete-orphan")


class LIMSStabilityTimepoint(Base):
    __tablename__ = "lims_stability_timepoints"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("lims_stability_studies.id"), nullable=False, index=True)
    # 时间点
    timepoint_months = Column(Integer, nullable=False)
    timepoint_label = Column(String(50), nullable=True)  # T0/T1/T3/T6/T9/T12/T18/T24/T36
    # 日期
    planned_date = Column(DateTime, nullable=True)
    actual_date = Column(DateTime, nullable=True)
    # 状态
    is_completed = Column(Boolean, default=False, nullable=False)
    # 结果
    results_summary = Column(JSON, nullable=True)
    conforms = Column(Boolean, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    study = rel("LIMSStabilityStudy", back_populates="timepoints")
