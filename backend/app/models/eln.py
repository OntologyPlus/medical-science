from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class ExperimentStatus(str, enum.Enum):
    draft = "draft"
    in_progress = "in_progress"
    completed = "completed"
    reviewed = "reviewed"
    approved = "approved"
    voided = "voided"


class TemplateType(str, enum.Enum):
    synthesis = "synthesis"
    analysis = "analysis"
    efficacy = "efficacy"
    toxicity = "toxicity"
    formulation = "formulation"
    stability = "stability"
    custom = "custom"


class SampleStatus(str, enum.Enum):
    registered = "registered"
    in_testing = "in_testing"
    completed = "completed"
    discarded = "discarded"


class CompoundStatus(str, enum.Enum):
    active = "active"
    inactive = "inactive"
    archived = "archived"


# ── 实验模板 ──────────────────────────────────────────

class ExperimentTemplate(Base):
    __tablename__ = "experiment_templates"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(500), nullable=False)
    template_type = Column(SAEnum(TemplateType), default=TemplateType.custom, nullable=False)
    description = Column(Text, nullable=True)
    # 模板结构定义 (JSON): 包含 sections 列表，每个 section 有 title, fields 等
    structure = Column(JSON, nullable=True)
    # 合规性标记
    is_glp_compliant = Column(Boolean, default=False, nullable=False)
    is_gmp_compliant = Column(Boolean, default=False, nullable=False)
    # 版本控制
    version = Column(String(20), default="1.0", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── 实验记录 ──────────────────────────────────────────

class ExperimentRecord(Base):
    __tablename__ = "experiment_records"
    __table_args__ = (
        Index("idx_exp_record_notebook_status", "notebook_id", "status"),
        Index("idx_exp_record_template_id", "template_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, ForeignKey("notebooks.id"), nullable=True, index=True)
    template_id = Column(BigInteger, ForeignKey("experiment_templates.id"), nullable=True)
    title = Column(String(500), nullable=False)
    status = Column(SAEnum(ExperimentStatus), default=ExperimentStatus.draft, nullable=False)
    # 实验日期
    experiment_date = Column(DateTime, nullable=True)
    # 实验者
    performed_by = Column(BigInteger, nullable=True)
    # 复核者
    reviewed_by = Column(BigInteger, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    # 实验目的
    objective = Column(Text, nullable=True)
    # 实验结论
    conclusion = Column(Text, nullable=True)
    # 完整内容 (JSON): 包含所有 sections 的结构化数据
    content = Column(JSON, nullable=True)
    # 版本号（不可删除，只能追加）
    version = Column(Integer, default=1, nullable=False)
    # 关联项目
    project_id = Column(BigInteger, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    sections = rel("ExperimentSection", back_populates="record", lazy="select",
                   cascade="all, delete-orphan")
    materials = rel("ExperimentMaterial", back_populates="record", lazy="select",
                    cascade="all, delete-orphan")
    instrument_data = rel("ExperimentInstrumentData", back_populates="record", lazy="select",
                          cascade="all, delete-orphan")
    versions = rel("ExperimentVersion", back_populates="record", lazy="select",
                   cascade="all, delete-orphan")


class ExperimentSection(Base):
    __tablename__ = "experiment_sections"
    __table_args__ = (
        Index("idx_exp_section_record_order", "record_id", "section_order"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    record_id = Column(BigInteger, ForeignKey("experiment_records.id"), nullable=False, index=True)
    section_type = Column(String(50), nullable=False)  # objective/materials/procedure/results/conclusion
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=True)
    section_order = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    record = rel("ExperimentRecord", back_populates="sections")


class ExperimentMaterial(Base):
    __tablename__ = "experiment_materials"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    record_id = Column(BigInteger, ForeignKey("experiment_records.id"), nullable=False, index=True)
    material_type = Column(String(50), nullable=False)  # reagent/solvent/sample/equipment
    name = Column(String(500), nullable=False)
    catalog_number = Column(String(100), nullable=True)
    batch_number = Column(String(100), nullable=True)
    quantity = Column(String(100), nullable=True)
    unit = Column(String(50), nullable=True)
    supplier = Column(String(200), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    record = rel("ExperimentRecord", back_populates="materials")


class ExperimentInstrumentData(Base):
    __tablename__ = "experiment_instrument_data"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    record_id = Column(BigInteger, ForeignKey("experiment_records.id"), nullable=False, index=True)
    instrument_name = Column(String(200), nullable=False)
    instrument_id = Column(String(100), nullable=True)
    data_file_path = Column(String(500), nullable=True)
    data_file_name = Column(String(200), nullable=True)
    data_type = Column(String(50), nullable=True)  # hplc/gc/ms/nmr/uv/other
    raw_data = Column(JSON, nullable=True)
    description = Column(Text, nullable=True)
    uploaded_at = Column(DateTime, server_default=func.now())

    record = rel("ExperimentRecord", back_populates="instrument_data")


class ExperimentVersion(Base):
    """实验记录版本快照 - 不可删除只能追加"""
    __tablename__ = "experiment_versions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    record_id = Column(BigInteger, ForeignKey("experiment_records.id"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    content = Column(JSON, nullable=True)
    change_reason = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    record = rel("ExperimentRecord", back_populates="versions")


# ── 化合物管理 ──────────────────────────────────────────

class Compound(Base):
    __tablename__ = "compounds"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    compound_id = Column(String(100), nullable=False, unique=True)  # 企业化合物编号
    name = Column(String(500), nullable=False)
    smiles = Column(Text, nullable=True)
    molecular_formula = Column(String(200), nullable=True)
    molecular_weight = Column(Float, nullable=True)
    exact_mass = Column(Float, nullable=True)
    # 理化性质
    log_p = Column(Float, nullable=True)
    log_s = Column(Float, nullable=True)
    pka = Column(Float, nullable=True)
    h_bond_donors = Column(Integer, nullable=True)
    h_bond_acceptors = Column(Integer, nullable=True)
    rotatable_bonds = Column(Integer, nullable=True)
    tpsa = Column(Float, nullable=True)
    # 状态
    status = Column(SAEnum(CompoundStatus), default=CompoundStatus.active, nullable=False)
    # 关联项目
    project_id = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── 样品管理 ──────────────────────────────────────────

class Sample(Base):
    __tablename__ = "samples"
    __table_args__ = (
        Index("idx_sample_compound_status", "compound_id", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    sample_id = Column(String(100), nullable=False, unique=True)  # 样品编号
    name = Column(String(500), nullable=False)
    compound_id = Column(BigInteger, ForeignKey("compounds.id"), nullable=True, index=True)
    # 样品类型
    sample_type = Column(String(50), nullable=True)  # reference/test/intermediate/bulk
    # 批号
    batch_number = Column(String(100), nullable=True)
    # 数量
    quantity = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    # 存储
    storage_location = Column(String(200), nullable=True)
    storage_condition = Column(String(200), nullable=True)
    # 有效期
    expiry_date = Column(DateTime, nullable=True)
    # 状态
    status = Column(SAEnum(SampleStatus), default=SampleStatus.registered, nullable=False)
    # 关联实验
    experiment_id = Column(BigInteger, ForeignKey("experiment_records.id"), nullable=True)
    # 关联项目
    project_id = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    lineage_children = rel("SampleLineage", back_populates="parent_sample",
                           foreign_keys="SampleLineage.parent_sample_id", lazy="select")
    lineage_parents = rel("SampleLineage", back_populates="child_sample",
                          foreign_keys="SampleLineage.child_sample_id", lazy="select")


class SampleLineage(Base):
    """样品谱系追踪 - 记录样品的衍生关系"""
    __tablename__ = "sample_lineage"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    parent_sample_id = Column(BigInteger, ForeignKey("samples.id"), nullable=False, index=True)
    child_sample_id = Column(BigInteger, ForeignKey("samples.id"), nullable=False, index=True)
    relationship = Column(String(100), nullable=False)  # derived_from/split_of/aliquot_of/diluted_from
    transformation = Column(Text, nullable=True)  # 转化描述
    experiment_id = Column(BigInteger, ForeignKey("experiment_records.id"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    parent_sample = rel("Sample", back_populates="lineage_children", foreign_keys=[parent_sample_id])
    child_sample = rel("Sample", back_populates="lineage_parents", foreign_keys=[child_sample_id])
