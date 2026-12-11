from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class TMFZone(str, enum.Enum):
    trial_management = "Trial Management"
    regulatory = "Regulatory"
    ethics = "IRB/IEC"
    site_management = "Site Management"
    investigational_product = "Investigational Product"
    safety = "Safety"
    clinical_study_report = "Clinical Study Report"
    trial_closeout = "Trial Closeout"


class TMFArtifactStatus(str, enum.Enum):
    missing = "missing"
    draft = "draft"
    under_review = "under_review"
    approved = "approved"
    filed = "filed"


# ── TMF 参考模型 ──────────────────────────────────────────

class TMFZoneDef(Base):
    """TMF区域定义"""
    __tablename__ = "tmf_zone_defs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    zone_code = Column(String(50), nullable=False, unique=True)
    zone_name = Column(String(200), nullable=False)
    zone_order = Column(Integer, default=0, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    sections = rel("TMFSectionDef", back_populates="zone", lazy="select", cascade="all, delete-orphan")


class TMFSectionDef(Base):
    """TMF章节定义"""
    __tablename__ = "tmf_section_defs"
    __table_args__ = (
        Index("idx_tmf_section_zone_order", "zone_id", "section_order"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    zone_id = Column(BigInteger, ForeignKey("tmf_zone_defs.id"), nullable=False, index=True)
    section_code = Column(String(50), nullable=False, unique=True)
    section_name = Column(String(200), nullable=False)
    section_order = Column(Integer, default=0, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    zone = rel("TMFZoneDef", back_populates="sections")
    artifacts = rel("TMFArtifactDef", back_populates="section", lazy="select", cascade="all, delete-orphan")


class TMFArtifactDef(Base):
    """TMF文档类型定义"""
    __tablename__ = "tmf_artifact_defs"
    __table_args__ = (
        Index("idx_tmf_artifact_section", "section_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id = Column(BigInteger, ForeignKey("tmf_section_defs.id"), nullable=False, index=True)
    artifact_code = Column(String(50), nullable=False, unique=True)
    artifact_name = Column(String(200), nullable=False)
    artifact_order = Column(Integer, default=0, nullable=False)
    # 文档要求
    is_mandatory = Column(Boolean, default=True, nullable=False)
    description = Column(Text, nullable=True)
    # 归档要求
    filing_timing = Column(String(50), nullable=True)  # start_up/during_study/close_out
    created_at = Column(DateTime, server_default=func.now())

    section = rel("TMFSectionDef", back_populates="artifacts")


# ── TMF 文档实例 ──────────────────────────────────────────

class TMFDocument(Base):
    __tablename__ = "tmf_documents"
    __table_args__ = (
        Index("idx_tmf_doc_study_artifact", "study_id", "artifact_def_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    artifact_def_id = Column(BigInteger, ForeignKey("tmf_artifact_defs.id"), nullable=True)
    # 文档信息
    title = Column(String(500), nullable=False)
    document_number = Column(String(100), nullable=True)
    # 文件
    file_path = Column(String(500), nullable=True)
    file_name = Column(String(200), nullable=True)
    file_size = Column(BigInteger, nullable=True)
    # 状态
    status = Column(SAEnum(TMFArtifactStatus), default=TMFArtifactStatus.draft, nullable=False)
    # 版本
    version = Column(String(20), default="1.0", nullable=False)
    # 审阅
    uploaded_by = Column(BigInteger, nullable=True)
    reviewed_by = Column(BigInteger, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    approved_by = Column(BigInteger, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    # 日期
    document_date = Column(DateTime, nullable=True)
    # 水印
    has_watermark = Column(Boolean, default=False, nullable=False)
    # QC
    qc_status = Column(String(50), nullable=True)  # not_started/passed/failed
    qc_reviewer = Column(BigInteger, nullable=True)
    qc_review_date = Column(DateTime, nullable=True)
    qc_findings = Column(Text, nullable=True)
    # 备注
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── 完整性检查 ──────────────────────────────────────────

class TMFCompletenessCheck(Base):
    __tablename__ = "tmf_completeness_checks"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    check_date = Column(DateTime, nullable=False)
    # 检查结果
    total_artifacts = Column(Integer, default=0, nullable=False)
    filed_count = Column(Integer, default=0, nullable=False)
    missing_count = Column(Integer, default=0, nullable=False)
    draft_count = Column(Integer, default=0, nullable=False)
    under_review_count = Column(Integer, default=0, nullable=False)
    completeness_percent = Column(Float, default=0, nullable=True)
    # 详情
    missing_artifacts = Column(JSON, nullable=True)
    findings = Column(Text, nullable=True)
    checked_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
