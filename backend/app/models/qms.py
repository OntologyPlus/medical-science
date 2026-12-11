from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class CAPAStatus(str, enum.Enum):
    open = "open"
    in_progress = "in_progress"
    implemented = "implemented"
    verified = "verified"
    closed = "closed"


class CAPASource(str, enum.Enum):
    deviation = "deviation"
    complaint = "complaint"
    audit = "audit"
    oos = "oos"
    management_review = "management_review"
    other = "other"


class DeviationClass(str, enum.Enum):
    minor = "minor"
    major = "major"
    critical = "critical"


class DeviationStatus(str, enum.Enum):
    open = "open"
    under_investigation = "under_investigation"
    investigation_complete = "investigation_complete"
    capa_initiated = "capa_initiated"
    closed = "closed"


class ChangeStatus(str, enum.Enum):
    proposed = "proposed"
    under_review = "under_review"
    approved = "approved"
    implemented = "implemented"
    closed = "closed"


class ChangeImpact(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"


class SOPStatus(str, enum.Enum):
    draft = "draft"
    under_review = "under_review"
    approved = "approved"
    effective = "effective"
    retired = "retired"


# ── CAPA ──────────────────────────────────────────

class CAPA(Base):
    __tablename__ = "capas"
    __table_args__ = (
        Index("idx_capa_status_source", "status", "source"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    capa_number = Column(String(100), nullable=False, unique=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    # 来源
    source = Column(SAEnum(CAPASource), default=CAPASource.other, nullable=False)
    source_reference = Column(String(200), nullable=True)
    # 类型
    is_corrective = Column(Boolean, default=True, nullable=False)
    is_preventive = Column(Boolean, default=False, nullable=False)
    # 状态
    status = Column(SAEnum(CAPAStatus), default=CAPAStatus.open, nullable=False)
    # 根因分析
    root_cause = Column(Text, nullable=True)
    root_cause_method = Column(String(100), nullable=True)  # 5why/fishbone/8d/other
    # 措施
    corrective_action = Column(Text, nullable=True)
    preventive_action = Column(Text, nullable=True)
    # 关联
    deviation_id = Column(BigInteger, nullable=True)
    # 负责人
    responsible_person = Column(String(200), nullable=True)
    assignee_id = Column(BigInteger, nullable=True)
    # 日期
    due_date = Column(DateTime, nullable=True)
    implementation_date = Column(DateTime, nullable=True)
    verification_date = Column(DateTime, nullable=True)
    closure_date = Column(DateTime, nullable=True)
    # 验证
    verification_method = Column(Text, nullable=True)
    verification_result = Column(Text, nullable=True)
    effectiveness_check = Column(Text, nullable=True)
    # 备注
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── 偏差 ──────────────────────────────────────────

class Deviation(Base):
    __tablename__ = "deviations"
    __table_args__ = (
        Index("idx_deviation_status_class", "status", "deviation_class"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    deviation_number = Column(String(100), nullable=False, unique=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    # 分类
    deviation_class = Column(SAEnum(DeviationClass), default=DeviationClass.minor, nullable=False)
    deviation_type = Column(String(50), nullable=True)  # planned/unplanned
    # 状态
    status = Column(SAEnum(DeviationStatus), default=DeviationStatus.open, nullable=False)
    # 发现信息
    discovery_date = Column(DateTime, nullable=True)
    discovery_location = Column(String(200), nullable=True)
    # 影响评估
    impact_assessment = Column(Text, nullable=True)
    impact_on_product = Column(String(50), nullable=True)  # none/minor/significant/unknown
    impact_on_patient = Column(String(50), nullable=True)
    # 调查
    investigation_summary = Column(Text, nullable=True)
    root_cause = Column(Text, nullable=True)
    # CAPA关联
    capa_id = Column(BigInteger, nullable=True)
    # 负责人
    responsible_person = Column(String(200), nullable=True)
    # 日期
    due_date = Column(DateTime, nullable=True)
    closure_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── 变更控制 ──────────────────────────────────────────

class ChangeControl(Base):
    __tablename__ = "change_controls"
    __table_args__ = (
        Index("idx_change_status_impact", "status", "impact"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    change_number = Column(String(100), nullable=False, unique=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    # 变更类型
    change_type = Column(String(50), nullable=True)  # process/document/equipment/facility/material/other
    # 状态
    status = Column(SAEnum(ChangeStatus), default=ChangeStatus.proposed, nullable=False)
    # 影响评估
    impact = Column(SAEnum(ChangeImpact), default=ChangeImpact.medium, nullable=False)
    impact_assessment = Column(Text, nullable=True)
    affected_documents = Column(JSON, nullable=True)
    affected_systems = Column(JSON, nullable=True)
    # 审批
    proposed_by = Column(String(200), nullable=True)
    reviewed_by = Column(String(200), nullable=True)
    approved_by = Column(String(200), nullable=True)
    # 日期
    proposed_date = Column(DateTime, nullable=True)
    approval_date = Column(DateTime, nullable=True)
    implementation_date = Column(DateTime, nullable=True)
    closure_date = Column(DateTime, nullable=True)
    # 实施
    implementation_plan = Column(Text, nullable=True)
    implementation_result = Column(Text, nullable=True)
    # CAPA关联
    capa_required = Column(Boolean, default=False, nullable=False)
    capa_id = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── OOS/OOT ──────────────────────────────────────────

class OOSInvestigation(Base):
    __tablename__ = "oos_investigations"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    oos_number = Column(String(100), nullable=False, unique=True)
    title = Column(String(500), nullable=False)
    # 类型
    investigation_type = Column(String(20), nullable=False)  # oos/oot
    # 产品/样品信息
    product_name = Column(String(200), nullable=True)
    batch_number = Column(String(100), nullable=True)
    test_name = Column(String(200), nullable=True)
    specification = Column(String(200), nullable=True)
    result_value = Column(Float, nullable=True)
    limit_value = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    # 调查
    phase_i_findings = Column(Text, nullable=True)
    phase_i_conclusion = Column(Text, nullable=True)
    phase_ii_findings = Column(Text, nullable=True)
    phase_ii_conclusion = Column(Text, nullable=True)
    root_cause = Column(Text, nullable=True)
    # 结论
    is_confirmed_oos = Column(Boolean, nullable=True)
    conclusion = Column(Text, nullable=True)
    # CAPA
    capa_required = Column(Boolean, default=False, nullable=False)
    capa_id = Column(BigInteger, nullable=True)
    # 状态
    status = Column(String(50), default="open", nullable=False)
    responsible_person = Column(String(200), nullable=True)
    due_date = Column(DateTime, nullable=True)
    closure_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── SOP ──────────────────────────────────────────

class SOPDocument(Base):
    __tablename__ = "sop_documents"
    __table_args__ = (
        Index("idx_sop_status_category", "status", "category"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    sop_number = Column(String(100), nullable=False, unique=True)
    title = Column(String(500), nullable=False)
    category = Column(String(100), nullable=True)  # general/analytical/production/safety/quality/other
    # 版本
    version = Column(String(20), default="1.0", nullable=False)
    # 状态
    status = Column(SAEnum(SOPStatus), default=SOPStatus.draft, nullable=False)
    # 内容
    content = Column(Text, nullable=True)
    document_path = Column(String(500), nullable=True)
    # 审批
    author = Column(String(200), nullable=True)
    reviewer = Column(String(200), nullable=True)
    approver = Column(String(200), nullable=True)
    # 日期
    effective_date = Column(DateTime, nullable=True)
    review_date = Column(DateTime, nullable=True)
    retirement_date = Column(DateTime, nullable=True)
    # 培训要求
    training_required = Column(Boolean, default=True, nullable=False)
    training_deadline_days = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ── 质量指标 ──────────────────────────────────────────

class QualityMetric(Base):
    __tablename__ = "quality_metrics"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    metric_name = Column(String(200), nullable=False)
    category = Column(String(100), nullable=True)  # capa/deviation/change/oos/training/audit
    period = Column(String(20), nullable=True)  # 2025-Q1, 2025-01, etc.
    # 值
    target_value = Column(Float, nullable=True)
    actual_value = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    # 趋势
    trend = Column(String(20), nullable=True)  # improving/stable/worsening
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
