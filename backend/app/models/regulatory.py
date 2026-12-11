from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class SubmissionType(str, enum.Enum):
    ind = "IND"
    nda = "NDA"
    bla = "BLA"
    anda = "ANDA"
    snda = "sNDA"
    supplement = "supplement"
    variation = "variation"
    renewal = "renewal"
    other = "other"


class SubmissionStatus(str, enum.Enum):
    preparing = "preparing"
    submitted = "submitted"
    under_review = "under_review"
    information_request = "information_request"
    approved = "approved"
    rejected = "rejected"
    withdrawn = "withdrawn"


class AuthorityType(str, enum.Enum):
    nmpa_cde = "NMPA_CDE"
    us_fda = "US_FDA"
    ema = "EMA"
    pmda = "PMDA"
    health_canada = "Health_Canada"
    tga = "TGA"
    other = "other"


class QuestionStatus(str, enum.Enum):
    open = "open"
    responded = "responded"
    resolved = "resolved"
    deferred = "deferred"


# ── 申报项目 ──────────────────────────────────────────

class RegulatorySubmission(Base):
    """注册申报项目"""
    __tablename__ = "regulatory_submissions"
    __table_args__ = (
        Index("idx_reg_sub_type_status", "submission_type", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_number = Column(String(100), nullable=False, unique=True)
    title = Column(String(500), nullable=False)
    # 申报类型
    submission_type = Column(SAEnum(SubmissionType), default=SubmissionType.ind, nullable=False)
    # 监管机构
    authority = Column(SAEnum(AuthorityType), default=AuthorityType.nmpa_cde, nullable=False)
    authority_reference = Column(String(200), nullable=True)
    # 状态
    status = Column(SAEnum(SubmissionStatus), default=SubmissionStatus.preparing, nullable=False)
    # 关联
    product_id = Column(BigInteger, ForeignKey("plm_products.id"), nullable=True)
    project_id = Column(BigInteger, ForeignKey("rd_projects.id"), nullable=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=True)
    # eCTD
    ectd_sequence = Column(String(20), nullable=True)
    ectd_compilation_status = Column(String(50), nullable=True)  # not_started/in_progress/compiled/validated
    # 日期
    planned_submission_date = Column(DateTime, nullable=True)
    actual_submission_date = Column(DateTime, nullable=True)
    approval_date = Column(DateTime, nullable=True)
    # 负责人
    regulatory_lead = Column(String(200), nullable=True)
    # 内容摘要
    summary = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    timelines = rel("SubmissionTimeline", back_populates="submission", lazy="select", cascade="all, delete-orphan")
    questions = rel("RegulatoryQuestion", back_populates="submission", lazy="select", cascade="all, delete-orphan")
    modules = rel("eCTDModule", back_populates="submission", lazy="select", cascade="all, delete-orphan")


# ── 申报时间线 ──────────────────────────────────────────

class SubmissionTimeline(Base):
    """申报时间线/里程碑"""
    __tablename__ = "reg_submission_timelines"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, ForeignKey("regulatory_submissions.id"), nullable=False, index=True)
    milestone = Column(String(200), nullable=False)
    # 日期
    planned_date = Column(DateTime, nullable=True)
    actual_date = Column(DateTime, nullable=True)
    # 状态
    is_completed = Column(Boolean, default=False, nullable=False)
    # 详情
    description = Column(Text, nullable=True)
    outcome = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    submission = rel("RegulatorySubmission", back_populates="timelines")


# ── 监管问题 ──────────────────────────────────────────

class RegulatoryQuestion(Base):
    """监管问题追踪"""
    __tablename__ = "regulatory_questions"
    __table_args__ = (
        Index("idx_reg_question_status", "submission_id", "response_status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, ForeignKey("regulatory_submissions.id"), nullable=False, index=True)
    question_number = Column(String(50), nullable=True)
    # 问题
    question_text = Column(Text, nullable=False)
    question_category = Column(String(100), nullable=True)  # clinical/cmc/nonclinical/safety/regulatory
    received_date = Column(DateTime, nullable=True)
    response_deadline = Column(DateTime, nullable=True)
    # 回复
    response_text = Column(Text, nullable=True)
    response_status = Column(SAEnum(QuestionStatus), default=QuestionStatus.open, nullable=False)
    responded_date = Column(DateTime, nullable=True)
    # 负责人
    assigned_to = Column(String(200), nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    submission = rel("RegulatorySubmission", back_populates="questions")


# ── eCTD 模块 ──────────────────────────────────────────

class eCTDModule(Base):
    """eCTD模块管理"""
    __tablename__ = "ectd_modules"
    __table_args__ = (
        Index("idx_ectd_module_submission_section", "submission_id", "section"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, ForeignKey("regulatory_submissions.id"), nullable=False, index=True)
    # eCTD节
    section = Column(String(50), nullable=False)  # M1/M2.2/M2.3/M2.4/M2.5/M2.6/M2.7/M3/M4/M5
    section_title = Column(String(500), nullable=True)
    # 文件
    file_path = Column(String(500), nullable=True)
    file_name = Column(String(200), nullable=True)
    # 状态
    status = Column(String(50), default="not_started", nullable=False)  # not_started/in_progress/draft/under_review/final
    # 内容
    content_summary = Column(Text, nullable=True)
    # 版本
    version = Column(String(20), default="1.0", nullable=False)
    # 完整性
    completeness_percent = Column(Float, default=0, nullable=True)
    # 审批
    author = Column(String(200), nullable=True)
    reviewer = Column(String(200), nullable=True)
    approved_by = Column(String(200), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    migrated_file_id = Column(BigInteger, ForeignKey("reg_core_files.id"), nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    submission = rel("RegulatorySubmission", back_populates="modules")


# ── 监管沟通 ──────────────────────────────────────────

class RegulatoryCommunication(Base):
    """监管沟通记录"""
    __tablename__ = "regulatory_communications"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, ForeignKey("regulatory_submissions.id"), nullable=True, index=True)
    # 沟通类型
    communication_type = Column(String(50), nullable=False)  # pre_ind/pre_nda/mid_cycle/type_a_meeting/type_b_meeting/type_c_meeting/written
    # 日期
    communication_date = Column(DateTime, nullable=True)
    # 内容
    topic = Column(String(500), nullable=False)
    questions = Column(JSON, nullable=True)  # [{question, background}]
    responses = Column(JSON, nullable=True)  # [{response, outcome}]
    # 参与人
    internal_participants = Column(JSON, nullable=True)
    authority_participants = Column(JSON, nullable=True)
    # 附件
    meeting_minutes_path = Column(String(500), nullable=True)
    briefing_document_path = Column(String(500), nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
