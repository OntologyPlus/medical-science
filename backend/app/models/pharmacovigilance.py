from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class ICSRStatus(str, enum.Enum):
    new = "new"
    processing = "processing"
    medical_review = "medical_review"
    quality_review = "quality_review"
    approved = "approved"
    submitted = "submitted"
    closed = "closed"


class ICSRSeriousness(str, enum.Enum):
    non_serious = "non_serious"
    serious = "serious"


class ICSROutcome(str, enum.Enum):
    recovered = "recovered"
    recovering = "recovering"
    not_recovered = "not_recovered"
    fatal = "fatal"
    unknown = "unknown"


class CausalityAssessment(str, enum.Enum):
    certain = "certain"
    probable = "probable"
    possible = "possible"
    unlikely = "unlikely"
    conditional = "conditional"
    unassessable = "unassessable"
    not_related = "not_related"


class Expectedness(str, enum.Enum):
    expected = "expected"
    unexpected = "unexpected"


class SignalStatus(str, enum.Enum):
    detected = "detected"
    under_review = "under_review"
    validated = "validated"
    refuted = "refuted"
    closed = "closed"


class ReportType(str, enum.Enum):
    psur = "psur"
    dsur = "dsur"
    pbrer = "pbrer"
    other = "other"


class SubmissionStatus(str, enum.Enum):
    draft = "draft"
    pending = "pending"
    submitted = "submitted"
    acknowledged = "acknowledged"
    rejected = "rejected"


# ── ICSR 个例安全性报告 ──────────────────────────────────────────

class ICSRCase(Base):
    __tablename__ = "icsr_cases"
    __table_args__ = (
        Index("idx_icsr_study_status", "study_id", "status"),
        Index("idx_icsr_susar", "is_susar", "safety_report_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    # 关联研究
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=True, index=True)
    # 病例标识
    safety_report_id = Column(String(100), nullable=True, unique=True)
    case_number = Column(String(100), nullable=False)
    # 严重性
    seriousness = Column(SAEnum(ICSRSeriousness), default=ICSRSeriousness.non_serious, nullable=False)
    is_susar = Column(Boolean, default=False, nullable=False)
    # 严重性标准 (可多选，JSON数组)
    seriousness_criteria = Column(JSON, nullable=True)  # ["death","life_threatening","hospitalization",...]
    # 患者信息
    patient_initials = Column(String(20), nullable=True)
    patient_age = Column(String(50), nullable=True)
    patient_age_unit = Column(String(20), nullable=True)
    patient_gender = Column(String(10), nullable=True)
    patient_weight = Column(Float, nullable=True)
    # 事件日期
    event_onset_date = Column(DateTime, nullable=True)
    event_end_date = Column(DateTime, nullable=True)
    report_received_date = Column(DateTime, nullable=True)
    # 报告来源
    reporter_type = Column(String(50), nullable=True)  # healthcare_professional/consumer/literature/other
    reporter_name = Column(String(200), nullable=True)
    reporter_country = Column(String(100), nullable=True)
    # 药物信息
    drug_name = Column(String(500), nullable=True)
    drug_indication = Column(String(500), nullable=True)
    dosage = Column(String(200), nullable=True)
    route = Column(String(100), nullable=True)
    # 因果关系评价
    causality = Column(SAEnum(CausalityAssessment), nullable=True)
    # 预期性
    expectedness = Column(SAEnum(Expectedness), nullable=True)
    # 结果
    outcome = Column(SAEnum(ICSROutcome), nullable=True)
    # 处理状态
    status = Column(SAEnum(ICSRStatus), default=ICSRStatus.new, nullable=False)
    # 病例叙述
    narrative = Column(Text, nullable=True)
    # 相关文件
    source_document_path = Column(String(500), nullable=True)
    # 审核信息
    reviewed_by = Column(BigInteger, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    approved_by = Column(BigInteger, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    # 提交信息
    submission_date = Column(DateTime, nullable=True)
    submission_id = Column(String(100), nullable=True)
    # 加急报告时钟：由收案日 + 严重性/SUSAR 自动推导，不再依赖人工填写 due_date
    clock_type = Column(String(20), nullable=True)  # none / 7day / 15day
    clock_day0 = Column(DateTime, nullable=True)
    regulatory_deadline = Column(DateTime, nullable=True)
    clock_status = Column(String(20), nullable=True)  # not_applicable / on_track / due_soon / overdue
    # 备注
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    events = rel("ICSREvent", back_populates="case", lazy="select", cascade="all, delete-orphan")


class ICSREvent(Base):
    """ICSR事件 - 一个病例可有多个事件"""
    __tablename__ = "icsr_events"
    __table_args__ = (
        Index("idx_icsr_event_case_id", "case_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    case_id = Column(BigInteger, ForeignKey("icsr_cases.id"), nullable=False, index=True)
    # MedDRA 编码
    meddra_llt = Column(String(200), nullable=True)
    meddra_llt_code = Column(String(20), nullable=True)
    meddra_pt = Column(String(200), nullable=True)
    meddra_pt_code = Column(String(20), nullable=True)
    meddra_hlt = Column(String(200), nullable=True)
    meddra_hlt_code = Column(String(20), nullable=True)
    meddra_hlgt = Column(String(200), nullable=True)
    meddra_hlgt_code = Column(String(20), nullable=True)
    meddra_soc = Column(String(200), nullable=True)
    meddra_soc_code = Column(String(20), nullable=True)
    # 事件详情
    event_term = Column(String(500), nullable=False)
    event_onset_date = Column(DateTime, nullable=True)
    event_end_date = Column(DateTime, nullable=True)
    duration = Column(String(100), nullable=True)
    severity = Column(String(20), nullable=True)  # mild/moderate/severe
    seriousness_criteria = Column(JSON, nullable=True)
    # 因果关系
    causality = Column(SAEnum(CausalityAssessment), nullable=True)
    expectedness = Column(SAEnum(Expectedness), nullable=True)
    # 采取措施
    action_taken = Column(String(200), nullable=True)  # dose_reduced/dose_not_changed/drug_withdrawn/...
    # 结果
    outcome = Column(SAEnum(ICSROutcome), nullable=True)
    meddra_version = Column(String(20), nullable=True)
    coding_status = Column(String(20), default="pending", nullable=False)  # pending / coded / verified
    coded_by = Column(BigInteger, nullable=True)
    coding_reviewed_by = Column(BigInteger, nullable=True)
    coding_reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    case = rel("ICSRCase", back_populates="events")


class DrugExposure(Base):
    """受试者药物暴露。信号检测必须用真实暴露，而不是盲态下的 arm_group。"""
    __tablename__ = "drug_exposures"
    __table_args__ = (
        Index("idx_exposure_study_drug", "study_id", "drug_name"),
        Index("idx_exposure_subject", "subject_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, nullable=True, index=True)
    subject_id = Column(BigInteger, nullable=False, index=True)
    drug_name = Column(String(500), nullable=False)
    drug_role = Column(String(50), nullable=False, default="investigational")  # investigational / comparator / concomitant
    dose = Column(String(200), nullable=True)
    route = Column(String(100), nullable=True)
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    dose_changed = Column(Boolean, default=False, nullable=False)
    change_reason = Column(String(500), nullable=True)
    edc_record_key = Column(String(64), nullable=True)


# ── MedDRA 字典缓存 ──────────────────────────────────────────

class MedDRATerm(Base):
    """MedDRA 术语字典缓存"""
    __tablename__ = "meddra_terms"
    __table_args__ = (
        Index("idx_meddra_pt_soc", "pt_code", "soc_code"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    meddra_version = Column(String(20), nullable=False)
    llt_code = Column(String(20), nullable=True, index=True)
    llt_name = Column(String(200), nullable=True)
    pt_code = Column(String(20), nullable=True, index=True)
    pt_name = Column(String(200), nullable=True)
    hlt_code = Column(String(20), nullable=True)
    hlt_name = Column(String(200), nullable=True)
    hlgt_code = Column(String(20), nullable=True)
    hlgt_name = Column(String(200), nullable=True)
    soc_code = Column(String(20), nullable=True, index=True)
    soc_name = Column(String(200), nullable=True)
    # 主SOC标记
    primary_soc = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class WHODrugTerm(Base):
    """WHO Drug 字典缓存"""
    __tablename__ = "who_drug_terms"
    __table_args__ = (
        Index("idx_who_drug_name", "drug_name"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    who_version = Column(String(20), nullable=False)
    drug_code = Column(String(20), nullable=True, index=True)
    drug_name = Column(String(500), nullable=False)
    generic_name = Column(String(500), nullable=True)
    atc_code = Column(String(50), nullable=True)
    atc_name = Column(String(200), nullable=True)
    country = Column(String(100), nullable=True)
    created_at = Column(DateTime, server_default=func.now())


# ── 安全信号 ──────────────────────────────────────────

class SafetySignal(Base):
    __tablename__ = "safety_signals"
    __table_args__ = (
        Index("idx_signal_status_priority", "status", "priority"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    # 信号标识
    signal_number = Column(String(100), nullable=False, unique=True)
    signal_name = Column(String(500), nullable=False)
    # MedDRA 编码
    meddra_pt = Column(String(200), nullable=True)
    meddra_soc = Column(String(200), nullable=True)
    # 关联药物
    drug_name = Column(String(500), nullable=True)
    # 信号来源
    source = Column(String(100), nullable=True)  # spontaneous/clinical_trial/literature/other
    source_detail = Column(Text, nullable=True)
    # 统计指标
    prr = Column(Float, nullable=True)
    prr_ci_lower = Column(Float, nullable=True)
    prr_ci_upper = Column(Float, nullable=True)
    ror = Column(Float, nullable=True)
    ror_ci_lower = Column(Float, nullable=True)
    ror_ci_upper = Column(Float, nullable=True)
    bcpnn_ic = Column(Float, nullable=True)
    bcpnn_ic_lower = Column(Float, nullable=True)
    # 状态与优先级
    status = Column(SAEnum(SignalStatus), default=SignalStatus.detected, nullable=False)
    priority = Column(String(20), default="medium", nullable=False)  # low/medium/high/critical
    # 关联研究
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=True)
    # 评估信息
    validated_by = Column(BigInteger, nullable=True)
    validated_at = Column(DateTime, nullable=True)
    # 备注
    description = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    assessments = rel("SignalAssessment", back_populates="signal", lazy="select", cascade="all, delete-orphan")


class SignalAssessment(Base):
    """信号评估记录"""
    __tablename__ = "signal_assessments"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    signal_id = Column(BigInteger, ForeignKey("safety_signals.id"), nullable=False, index=True)
    assessment_type = Column(String(50), nullable=False)  # initial/follow_up/closure
    # 评估结论
    conclusion = Column(Text, nullable=True)
    recommendation = Column(Text, nullable=True)
    action_taken = Column(Text, nullable=True)
    # 评估人
    assessed_by = Column(BigInteger, nullable=True)
    assessed_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    signal = rel("SafetySignal", back_populates="assessments")


# ── 定期安全性报告 ──────────────────────────────────────────

class PeriodicSafetyReport(Base):
    """PSUR/DSUR 定期安全性报告"""
    __tablename__ = "periodic_safety_reports"
    __table_args__ = (
        Index("idx_psr_study_type", "study_id", "report_type"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=True, index=True)
    # 报告类型
    report_type = Column(SAEnum(ReportType), default=ReportType.psur, nullable=False)
    # 报告标识
    report_number = Column(String(100), nullable=False)
    title = Column(String(500), nullable=False)
    # 数据锁定周期
    data_lock_start = Column(DateTime, nullable=True)
    data_lock_end = Column(DateTime, nullable=True)
    # 报告内容 (JSON 结构化)
    content = Column(JSON, nullable=True)
    # 病例叙述汇总
    case_narratives_summary = Column(Text, nullable=True)
    # SOSI 分析
    sosi_analysis = Column(JSON, nullable=True)
    # 信号摘要
    signal_summary = Column(JSON, nullable=True)
    # RSI 更新
    rsi_update = Column(JSON, nullable=True)
    # 报告文件
    report_file_path = Column(String(500), nullable=True)
    # 状态
    status = Column(String(50), default="draft", nullable=False)  # draft/review/approved/submitted
    # 审核信息
    reviewed_by = Column(BigInteger, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    approved_by = Column(BigInteger, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    # 提交信息
    due_date = Column(DateTime, nullable=True)
    submission_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── 监管提交 ──────────────────────────────────────────

class SafetySubmission(Base):
    """安全报告监管提交记录"""
    __tablename__ = "safety_submissions"
    __table_args__ = (
        Index("idx_safety_sub_case_status", "case_id", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    case_id = Column(BigInteger, ForeignKey("icsr_cases.id"), nullable=True, index=True)
    report_id = Column(BigInteger, ForeignKey("periodic_safety_reports.id"), nullable=True)
    # 提交类型
    submission_type = Column(String(50), nullable=False)  # icsr_7day/icsr_15day/psur/dsur/other
    # 监管机构
    authority = Column(String(50), nullable=False)  # CDE/FDA/EMA/PMDA/other
    authority_country = Column(String(100), nullable=True)
    # 提交格式
    format = Column(String(50), nullable=True)  # e2b_r2/e2b_r3/pdf/other
    # E2B XML 内容
    e2b_xml = Column(Text, nullable=True)
    # 提交状态
    status = Column(SAEnum(SubmissionStatus), default=SubmissionStatus.draft, nullable=False)
    # 提交日期
    submission_date = Column(DateTime, nullable=True)
    # 确认信息
    acknowledgement_date = Column(DateTime, nullable=True)
    authority_reference = Column(String(200), nullable=True)
    # 截止日期（法规要求）
    regulatory_deadline = Column(DateTime, nullable=True)
    # 备注
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
