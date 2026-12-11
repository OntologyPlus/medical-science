from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class SiteStatus(str, enum.Enum):
    potential = "potential"
    pre_selected = "pre_selected"
    selected = "selected"
    activating = "activating"
    active = "active"
    suspended = "suspended"
    closed = "closed"


class VisitType(str, enum.Enum):
    siv = "SIV"          # 中心启动访视
    mv = "MV"            # 常规监查访视
    closeout = "closeout"  # 关闭访视
    co_monitoring = "co_monitoring"  # 共同监查
    for_cause = "for_cause"  # 有因监查


class VisitStatus(str, enum.Enum):
    planned = "planned"
    scheduled = "scheduled"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class ContractStatus(str, enum.Enum):
    draft = "draft"
    negotiating = "negotiating"
    signed = "signed"
    active = "active"
    expired = "expired"
    terminated = "terminated"


class RiskLevel(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class KRIStatus(str, enum.Enum):
    normal = "normal"
    watch = "watch"
    alert = "alert"
    action = "action"


# ── 研究中心 ──────────────────────────────────────────

class Site(Base):
    __tablename__ = "sites"
    __table_args__ = (
        Index("idx_site_study_status", "study_id", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    site_number = Column(String(50), nullable=False)
    site_name = Column(String(500), nullable=False)
    institution = Column(String(500), nullable=True)
    # 地理位置
    country = Column(String(100), nullable=True)
    province = Column(String(100), nullable=True)
    city = Column(String(200), nullable=True)
    address = Column(Text, nullable=True)
    # PI 信息
    pi_name = Column(String(200), nullable=True)
    pi_email = Column(String(200), nullable=True)
    pi_phone = Column(String(50), nullable=True)
    # 中心能力
    bed_count = Column(Integer, nullable=True)
    specialty = Column(String(200), nullable=True)
    # 状态
    status = Column(SAEnum(SiteStatus), default=SiteStatus.potential, nullable=False)
    # 入组目标
    enrollment_target = Column(Integer, nullable=True)
    # 关键日期
    selection_date = Column(DateTime, nullable=True)
    activation_date = Column(DateTime, nullable=True)
    closure_date = Column(DateTime, nullable=True)
    # 备注
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    contacts = rel("SiteContact", back_populates="site", lazy="select", cascade="all, delete-orphan")
    visits = rel("MonitoringVisit", back_populates="site", lazy="select", cascade="all, delete-orphan")
    contracts = rel("SiteContract", back_populates="site", lazy="select", cascade="all, delete-orphan")


class SiteContact(Base):
    __tablename__ = "site_contacts"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id = Column(BigInteger, ForeignKey("sites.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    role = Column(String(100), nullable=True)  # CRC/Sub-I/Pharmacist/Lab
    email = Column(String(200), nullable=True)
    phone = Column(String(50), nullable=True)
    is_primary = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    site = rel("Site", back_populates="contacts")


# ── 监查访视 ──────────────────────────────────────────

class MonitoringVisit(Base):
    __tablename__ = "monitoring_visits"
    __table_args__ = (
        Index("idx_visit_study_site_date", "study_id", "site_id", "planned_date"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    site_id = Column(BigInteger, ForeignKey("sites.id"), nullable=False, index=True)
    visit_type = Column(SAEnum(VisitType), default=VisitType.mv, nullable=False)
    status = Column(SAEnum(VisitStatus), default=VisitStatus.planned, nullable=False)
    # 计划与实际日期
    planned_date = Column(DateTime, nullable=True)
    actual_date = Column(DateTime, nullable=True)
    # 监查员
    monitor_id = Column(BigInteger, nullable=True)
    monitor_name = Column(String(200), nullable=True)
    # 访视内容
    visit_scope = Column(Text, nullable=True)
    visit_findings = Column(Text, nullable=True)
    action_items = Column(Text, nullable=True)
    # 访视报告
    report_file_path = Column(String(500), nullable=True)
    report_status = Column(String(50), nullable=True)  # draft/submitted/approved
    # 跟进
    follow_up_required = Column(Boolean, default=False, nullable=False)
    follow_up_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    site = rel("Site", back_populates="visits")
    findings = rel("VisitFinding", back_populates="visit", lazy="select", cascade="all, delete-orphan")


class VisitFinding(Base):
    __tablename__ = "visit_findings"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    visit_id = Column(BigInteger, ForeignKey("monitoring_visits.id"), nullable=False, index=True)
    category = Column(String(100), nullable=False)  # consent/eligibility/source_data/drug_accountability/safety
    severity = Column(String(20), nullable=True)  # minor/major/critical
    description = Column(Text, nullable=False)
    recommendation = Column(Text, nullable=True)
    capa_required = Column(Boolean, default=False, nullable=False)
    status = Column(String(50), default="open", nullable=False)  # open/in_progress/resolved/closed
    resolved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    visit = rel("MonitoringVisit", back_populates="findings")


# ── 中心合同与预算 ──────────────────────────────────────────

class SiteContract(Base):
    __tablename__ = "site_contracts"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id = Column(BigInteger, ForeignKey("sites.id"), nullable=False, index=True)
    contract_type = Column(String(50), nullable=False)  # clinical_trial_agreement/budget/addendum
    status = Column(SAEnum(ContractStatus), default=ContractStatus.draft, nullable=False)
    # 金额
    total_amount = Column(Float, nullable=True)
    currency = Column(String(10), default="CNY", nullable=True)
    # 合同文件
    contract_file_path = Column(String(500), nullable=True)
    # 签署日期
    signing_date = Column(DateTime, nullable=True)
    effective_date = Column(DateTime, nullable=True)
    expiry_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    site = rel("Site", back_populates="contracts")
    budget_items = rel("SiteBudgetItem", back_populates="contract", lazy="select", cascade="all, delete-orphan")


class SiteBudgetItem(Base):
    __tablename__ = "site_budget_items"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    contract_id = Column(BigInteger, ForeignKey("site_contracts.id"), nullable=False, index=True)
    category = Column(String(100), nullable=False)  # enrollment/visit/procedure/lab/drug/other
    description = Column(String(500), nullable=True)
    unit_price = Column(Float, nullable=True)
    quantity = Column(Integer, nullable=True)
    total = Column(Float, nullable=True)
    paid_amount = Column(Float, default=0, nullable=True)
    payment_status = Column(String(50), default="pending", nullable=True)  # pending/partial/paid
    created_at = Column(DateTime, server_default=func.now())

    contract = rel("SiteContract", back_populates="budget_items")


# ── 风险管理 (RBQM) ──────────────────────────────────────────

class RiskIndicator(Base):
    """关键风险指标定义"""
    __tablename__ = "risk_indicators"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    category = Column(String(100), nullable=False)  # enrollment/data_quality/safety/compliance/operational
    description = Column(Text, nullable=True)
    # 阈值
    watch_threshold = Column(Float, nullable=True)
    alert_threshold = Column(Float, nullable=True)
    action_threshold = Column(Float, nullable=True)
    # 计算方法
    calculation_method = Column(Text, nullable=True)
    unit = Column(String(50), nullable=True)
    # 频率
    review_frequency = Column(String(50), nullable=True)  # weekly/biweekly/monthly/quarterly
    is_active = Column(Boolean, default=True, nullable=False)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class RiskAssessment(Base):
    """风险评估记录"""
    __tablename__ = "risk_assessments"
    __table_args__ = (
        Index("idx_risk_assessment_indicator_date", "indicator_id", "assessment_date"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    indicator_id = Column(BigInteger, ForeignKey("risk_indicators.id"), nullable=False, index=True)
    site_id = Column(BigInteger, ForeignKey("sites.id"), nullable=True)
    assessment_date = Column(DateTime, nullable=False)
    # 测量值
    measured_value = Column(Float, nullable=True)
    status = Column(SAEnum(KRIStatus), default=KRIStatus.normal, nullable=False)
    risk_level = Column(SAEnum(RiskLevel), default=RiskLevel.low, nullable=False)
    # 分析
    trend = Column(String(20), nullable=True)  # improving/stable/worsening
    root_cause = Column(Text, nullable=True)
    mitigation_action = Column(Text, nullable=True)
    # 负责人
    responsible_person = Column(String(200), nullable=True)
    due_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
