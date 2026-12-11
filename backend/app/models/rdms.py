from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index, JSON
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class ProjectStatus(str, enum.Enum):
    draft = "draft"
    active = "active"
    on_hold = "on_hold"
    completed = "completed"
    cancelled = "cancelled"


class TaskStatus(str, enum.Enum):
    not_started = "not_started"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"
    deferred = "deferred"


class MilestoneType(str, enum.Enum):
    target_discovery = "target_discovery"
    lead_identification = "lead_identification"
    lead_optimization = "lead_optimization"
    preclinical = "preclinical"
    ind_filing = "ind_filing"
    phase_i = "phase_i"
    phase_ii = "phase_ii"
    phase_iii = "phase_iii"
    nda_filing = "nda_filing"
    approval = "approval"
    launch = "launch"
    other = "other"


class GateDecision(str, enum.Enum):
    go = "go"
    no_go = "no_go"
    conditional = "conditional"
    pending = "pending"


class BudgetCategory(str, enum.Enum):
    personnel = "personnel"
    equipment = "equipment"
    material = "material"
    outsourcing = "outsourcing"
    travel = "travel"
    overhead = "overhead"
    other = "other"


# ── 研发项目 ──────────────────────────────────────────

class RDProject(Base):
    __tablename__ = "rd_projects"
    __table_args__ = (
        Index("idx_rd_project_status_priority", "status", "priority"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_code = Column(String(100), nullable=False, unique=True)
    name = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    # 项目分类
    therapeutic_area = Column(String(200), nullable=True)
    project_type = Column(String(50), nullable=True)  # small_molecule/biologic/medical_device/diagnostic
    # 状态与优先级
    status = Column(SAEnum(ProjectStatus), default=ProjectStatus.draft, nullable=False)
    priority = Column(String(20), default="medium", nullable=False)  # low/medium/high/critical
    # 日期
    planned_start_date = Column(DateTime, nullable=True)
    actual_start_date = Column(DateTime, nullable=True)
    planned_end_date = Column(DateTime, nullable=True)
    actual_end_date = Column(DateTime, nullable=True)
    # 负责人
    project_manager_id = Column(BigInteger, nullable=True)
    sponsor = Column(String(200), nullable=True)
    # 关联化合物/药物
    compound_id = Column(BigInteger, ForeignKey("compounds.id"), nullable=True)
    # 阶段
    current_phase = Column(String(50), nullable=True)
    # 进度
    progress_percent = Column(Float, default=0, nullable=True)
    # 备注
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    tasks = rel("RDTask", back_populates="project", lazy="select", cascade="all, delete-orphan")
    milestones = rel("RDMilestone", back_populates="project", lazy="select", cascade="all, delete-orphan")
    gate_reviews = rel("GateReview", back_populates="project", lazy="select", cascade="all, delete-orphan")
    resources = rel("RDResource", back_populates="project", lazy="select", cascade="all, delete-orphan")
    budgets = rel("RDBudget", back_populates="project", lazy="select", cascade="all, delete-orphan")


# ── 任务 (WBS) ──────────────────────────────────────────

class RDTask(Base):
    __tablename__ = "rd_tasks"
    __table_args__ = (
        Index("idx_rd_task_project_parent", "project_id", "parent_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, ForeignKey("rd_projects.id"), nullable=False, index=True)
    parent_id = Column(BigInteger, ForeignKey("rd_tasks.id"), nullable=True, index=True)
    # 任务信息
    name = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    wbs_code = Column(String(50), nullable=True)
    # 状态
    status = Column(SAEnum(TaskStatus), default=TaskStatus.not_started, nullable=False)
    progress_percent = Column(Float, default=0, nullable=True)
    # 日期
    planned_start = Column(DateTime, nullable=True)
    planned_end = Column(DateTime, nullable=True)
    actual_start = Column(DateTime, nullable=True)
    actual_end = Column(DateTime, nullable=True)
    # 工时
    estimated_hours = Column(Float, nullable=True)
    actual_hours = Column(Float, default=0, nullable=True)
    # 依赖
    depends_on = Column(JSON, nullable=True)  # [task_id1, task_id2, ...]
    # 负责人
    assignee_id = Column(BigInteger, nullable=True)
    assignee_name = Column(String(200), nullable=True)
    # 排序
    sort_order = Column(Integer, default=0, nullable=False)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    project = rel("RDProject", back_populates="tasks")
    children = rel("RDTask", backref="parent", remote_side=[id], lazy="select")


# ── 里程碑 ──────────────────────────────────────────

class RDMilestone(Base):
    __tablename__ = "rd_milestones"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, ForeignKey("rd_projects.id"), nullable=False, index=True)
    name = Column(String(500), nullable=False)
    milestone_type = Column(SAEnum(MilestoneType), default=MilestoneType.other, nullable=False)
    description = Column(Text, nullable=True)
    # 日期
    planned_date = Column(DateTime, nullable=True)
    actual_date = Column(DateTime, nullable=True)
    # 状态
    is_completed = Column(Boolean, default=False, nullable=False)
    # 关联任务
    task_id = Column(BigInteger, ForeignKey("rd_tasks.id"), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    project = rel("RDProject", back_populates="milestones")


# ── 阶段门控 ──────────────────────────────────────────

class GateReview(Base):
    __tablename__ = "gate_reviews"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, ForeignKey("rd_projects.id"), nullable=False, index=True)
    gate_name = Column(String(200), nullable=False)
    gate_phase = Column(String(50), nullable=True)
    # 评审日期
    review_date = Column(DateTime, nullable=True)
    # 决策
    decision = Column(SAEnum(GateDecision), default=GateDecision.pending, nullable=False)
    # 评审内容
    criteria = Column(JSON, nullable=True)  # 评审标准列表
    findings = Column(Text, nullable=True)
    recommendations = Column(Text, nullable=True)
    conditions = Column(Text, nullable=True)
    # 评审人
    reviewers = Column(JSON, nullable=True)  # [{id, name, role}]
    # 附件
    document_path = Column(String(500), nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    project = rel("RDProject", back_populates="gate_reviews")


# ── 资源分配 ──────────────────────────────────────────

class RDResource(Base):
    __tablename__ = "rd_resources"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, ForeignKey("rd_projects.id"), nullable=False, index=True)
    task_id = Column(BigInteger, ForeignKey("rd_tasks.id"), nullable=True)
    # 资源类型
    resource_type = Column(String(50), nullable=False)  # personnel/equipment/facility
    resource_name = Column(String(200), nullable=False)
    # 分配
    allocation_percent = Column(Float, nullable=True)
    hours_allocated = Column(Float, nullable=True)
    hours_used = Column(Float, default=0, nullable=True)
    # 日期范围
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    project = rel("RDProject", back_populates="resources")


# ── 预算 ──────────────────────────────────────────

class RDBudget(Base):
    __tablename__ = "rd_budgets"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, ForeignKey("rd_projects.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    year = Column(Integer, nullable=True)
    # 总预算
    total_budget = Column(Float, nullable=True)
    total_spent = Column(Float, default=0, nullable=True)
    currency = Column(String(10), default="CNY", nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    project = rel("RDProject", back_populates="budgets")
    items = rel("RDBudgetItem", back_populates="budget", lazy="select", cascade="all, delete-orphan")


class RDBudgetItem(Base):
    __tablename__ = "rd_budget_items"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    budget_id = Column(BigInteger, ForeignKey("rd_budgets.id"), nullable=False, index=True)
    category = Column(SAEnum(BudgetCategory), default=BudgetCategory.other, nullable=False)
    description = Column(String(500), nullable=True)
    planned_amount = Column(Float, nullable=True)
    actual_amount = Column(Float, default=0, nullable=True)
    variance = Column(Float, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    budget = rel("RDBudget", back_populates="items")


# ── 进度报告 ──────────────────────────────────────────

class RDProgressReport(Base):
    __tablename__ = "rd_progress_reports"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, ForeignKey("rd_projects.id"), nullable=False, index=True)
    report_type = Column(String(50), nullable=False)  # weekly/monthly/quarterly/ad_hoc
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)
    # 内容
    summary = Column(Text, nullable=True)
    accomplishments = Column(Text, nullable=True)
    issues = Column(Text, nullable=True)
    risks = Column(Text, nullable=True)
    next_steps = Column(Text, nullable=True)
    # 附件
    document_path = Column(String(500), nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
