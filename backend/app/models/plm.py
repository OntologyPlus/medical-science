from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class ProductStage(str, enum.Enum):
    discovery = "discovery"
    preclinical = "preclinical"
    clinical = "clinical"
    registration = "registration"
    commercialization = "commercialization"
    post_market = "post_market"
    discontinued = "discontinued"


class FormulationStatus(str, enum.Enum):
    development = "development"
    optimization = "optimization"
    validation = "validation"
    commercial = "commercial"
    retired = "retired"


class TechTransferStatus(str, enum.Enum):
    planned = "planned"
    in_progress = "in_progress"
    completed = "completed"
    failed = "failed"


# ── 产品档案 ──────────────────────────────────────────

class Product(Base):
    """产品数字档案"""
    __tablename__ = "plm_products"
    __table_args__ = (
        Index("idx_plm_product_stage", "stage"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    product_code = Column(String(100), nullable=False, unique=True)
    name = Column(String(500), nullable=False)
    generic_name = Column(String(500), nullable=True)
    # 分类
    therapeutic_area = Column(String(200), nullable=True)
    dosage_form = Column(String(100), nullable=True)
    route_of_admin = Column(String(100), nullable=True)
    # 阶段
    stage = Column(SAEnum(ProductStage), default=ProductStage.discovery, nullable=False)
    # 关联
    compound_id = Column(BigInteger, ForeignKey("compounds.id"), nullable=True)
    project_id = Column(BigInteger, ForeignKey("rd_projects.id"), nullable=True)
    # 适应症
    indications = Column(JSON, nullable=True)  # [{indication, phase, status}]
    # 关键信息
    description = Column(Text, nullable=True)
    development_history = Column(Text, nullable=True)
    # 日期
    discovery_date = Column(DateTime, nullable=True)
    first_in_human_date = Column(DateTime, nullable=True)
    approval_date = Column(DateTime, nullable=True)
    launch_date = Column(DateTime, nullable=True)
    # 状态
    is_active = Column(Boolean, default=True, nullable=False)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    formulations = rel("Formulation", back_populates="product", lazy="select", cascade="all, delete-orphan")
    tech_transfers = rel("TechTransfer", back_populates="product", lazy="select", cascade="all, delete-orphan")
    regulatory_links = rel("ProductRegulatoryLink", back_populates="product", lazy="select", cascade="all, delete-orphan")


# ── 配方/工艺 ──────────────────────────────────────────

class Formulation(Base):
    """配方/工艺版本"""
    __tablename__ = "plm_formulations"
    __table_args__ = (
        Index("idx_plm_form_product_version", "product_id", "version"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    product_id = Column(BigInteger, ForeignKey("plm_products.id"), nullable=False, index=True)
    name = Column(String(500), nullable=False)
    version = Column(String(20), default="1.0", nullable=False)
    # 状态
    status = Column(SAEnum(FormulationStatus), default=FormulationStatus.development, nullable=False)
    # 配方组成
    composition = Column(JSON, nullable=True)  # [{ingredient, amount, unit, role}]
    # 工艺参数
    process_parameters = Column(JSON, nullable=True)  # [{step, parameters}]
    # 规格
    specifications = Column(JSON, nullable=True)  # [{test, method, acceptance_criteria}]
    # 变更信息
    change_description = Column(Text, nullable=True)
    change_reason = Column(Text, nullable=True)
    change_control_id = Column(BigInteger, nullable=True)
    # 审批
    approved_by = Column(BigInteger, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    effective_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    product = rel("Product", back_populates="formulations")


# ── 技术转移 ──────────────────────────────────────────

class TechTransfer(Base):
    """技术转移追踪"""
    __tablename__ = "plm_tech_transfers"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    product_id = Column(BigInteger, ForeignKey("plm_products.id"), nullable=False, index=True)
    transfer_number = Column(String(100), nullable=False, unique=True)
    title = Column(String(500), nullable=False)
    # 转移类型
    transfer_type = Column(String(50), nullable=True)  # r_and_d_to_production/site_to_site/scale_up
    # 来源与目标
    from_site = Column(String(200), nullable=True)
    to_site = Column(String(200), nullable=True)
    # 状态
    status = Column(SAEnum(TechTransferStatus), default=TechTransferStatus.planned, nullable=False)
    # 方案
    protocol = Column(Text, nullable=True)
    acceptance_criteria = Column(JSON, nullable=True)
    # 结果
    results = Column(JSON, nullable=True)
    conclusion = Column(Text, nullable=True)
    # 日期
    planned_start = Column(DateTime, nullable=True)
    actual_start = Column(DateTime, nullable=True)
    planned_end = Column(DateTime, nullable=True)
    actual_end = Column(DateTime, nullable=True)
    # 负责人
    responsible_person = Column(String(200), nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    product = rel("Product", back_populates="tech_transfers")


# ── 产品-注册关联 ──────────────────────────────────────────

class ProductRegulatoryLink(Base):
    """产品与注册资料关联"""
    __tablename__ = "plm_regulatory_links"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    product_id = Column(BigInteger, ForeignKey("plm_products.id"), nullable=False, index=True)
    # 注册资料类型
    document_type = Column(String(100), nullable=False)  # CMC/nonclinical/clinical/labeling
    document_id = Column(BigInteger, nullable=True)
    document_path = Column(String(500), nullable=True)
    # 版本
    version = Column(String(20), nullable=True)
    # 状态
    is_current = Column(Boolean, default=True, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    product = rel("Product", back_populates="regulatory_links")
