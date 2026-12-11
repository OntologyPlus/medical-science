import logging
from typing import Optional
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import func as sa_func

from app.models.rdms import (
    RDProject, ProjectStatus,
    RDTask, TaskStatus,
    RDMilestone, MilestoneType,
    GateReview, GateDecision,
    RDResource,
    RDBudget, RDBudgetItem, BudgetCategory,
    RDProgressReport,
)

logger = logging.getLogger(__name__)


class RDMS:
    """研发项目管理系统(RDMS)服务"""

    # ── 研发项目 ──────────────────────────────────────────

    def list_projects(
        self,
        db: Session,
        status: Optional[str] = None,
        therapeutic_area: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> list[dict]:
        """列出研发项目（分页）"""
        query = db.query(RDProject)

        if status:
            query = query.filter(RDProject.status == ProjectStatus(status))
        if therapeutic_area:
            query = query.filter(RDProject.therapeutic_area.ilike(f"%{therapeutic_area}%"))

        total = query.count()
        projects = (
            query
            .order_by(RDProject.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for p in projects:
            result.append({
                "id": p.id,
                "project_code": p.project_code,
                "name": p.name,
                "therapeutic_area": p.therapeutic_area,
                "project_type": p.project_type,
                "status": p.status.value if p.status else None,
                "priority": p.priority,
                "current_phase": p.current_phase,
                "progress_percent": p.progress_percent,
                "planned_start_date": p.planned_start_date,
                "planned_end_date": p.planned_end_date,
                "project_manager_id": p.project_manager_id,
                "sponsor": p.sponsor,
                "created_at": p.created_at,
            })
        return result

    def get_project(self, db: Session, project_id: int) -> Optional[dict]:
        """获取研发项目详情（含任务、里程碑、预算）"""
        project = db.query(RDProject).filter(RDProject.id == project_id).first()
        if not project:
            return None

        tasks = db.query(RDTask).filter(RDTask.project_id == project_id).order_by(RDTask.sort_order).all()
        milestones = db.query(RDMilestone).filter(RDMilestone.project_id == project_id).order_by(RDMilestone.planned_date).all()
        budgets = db.query(RDBudget).filter(RDBudget.project_id == project_id).all()

        return {
            "id": project.id,
            "project_code": project.project_code,
            "name": project.name,
            "description": project.description,
            "therapeutic_area": project.therapeutic_area,
            "project_type": project.project_type,
            "status": project.status.value if project.status else None,
            "priority": project.priority,
            "planned_start_date": project.planned_start_date,
            "actual_start_date": project.actual_start_date,
            "planned_end_date": project.planned_end_date,
            "actual_end_date": project.actual_end_date,
            "project_manager_id": project.project_manager_id,
            "sponsor": project.sponsor,
            "compound_id": project.compound_id,
            "current_phase": project.current_phase,
            "progress_percent": project.progress_percent,
            "notes": project.notes,
            "created_by": project.created_by,
            "created_at": project.created_at,
            "updated_at": project.updated_at,
            "tasks": [
                {
                    "id": t.id,
                    "project_id": t.project_id,
                    "parent_id": t.parent_id,
                    "name": t.name,
                    "description": t.description,
                    "wbs_code": t.wbs_code,
                    "status": t.status.value if t.status else None,
                    "progress_percent": t.progress_percent,
                    "planned_start": t.planned_start,
                    "planned_end": t.planned_end,
                    "actual_start": t.actual_start,
                    "actual_end": t.actual_end,
                    "estimated_hours": t.estimated_hours,
                    "actual_hours": t.actual_hours,
                    "depends_on": t.depends_on,
                    "assignee_id": t.assignee_id,
                    "assignee_name": t.assignee_name,
                    "sort_order": t.sort_order,
                    "notes": t.notes,
                    "created_by": t.created_by,
                    "created_at": t.created_at,
                    "updated_at": t.updated_at,
                }
                for t in tasks
            ],
            "milestones": [
                {
                    "id": m.id,
                    "project_id": m.project_id,
                    "name": m.name,
                    "milestone_type": m.milestone_type.value if m.milestone_type else None,
                    "description": m.description,
                    "planned_date": m.planned_date,
                    "actual_date": m.actual_date,
                    "is_completed": m.is_completed,
                    "task_id": m.task_id,
                    "notes": m.notes,
                    "created_at": m.created_at,
                    "updated_at": m.updated_at,
                }
                for m in milestones
            ],
            "budgets": [
                {
                    "id": b.id,
                    "project_id": b.project_id,
                    "name": b.name,
                    "year": b.year,
                    "total_budget": b.total_budget,
                    "total_spent": b.total_spent,
                    "currency": b.currency,
                    "notes": b.notes,
                    "created_by": b.created_by,
                    "created_at": b.created_at,
                    "updated_at": b.updated_at,
                }
                for b in budgets
            ],
        }

    def create_project(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建研发项目"""
        project = RDProject(
            project_code=data["project_code"],
            name=data["name"],
            description=data.get("description"),
            therapeutic_area=data.get("therapeutic_area"),
            project_type=data.get("project_type"),
            status=ProjectStatus(data["status"]) if data.get("status") else ProjectStatus.draft,
            priority=data.get("priority", "medium"),
            planned_start_date=data.get("planned_start_date"),
            actual_start_date=data.get("actual_start_date"),
            planned_end_date=data.get("planned_end_date"),
            actual_end_date=data.get("actual_end_date"),
            project_manager_id=data.get("project_manager_id"),
            sponsor=data.get("sponsor"),
            compound_id=data.get("compound_id"),
            current_phase=data.get("current_phase"),
            progress_percent=data.get("progress_percent", 0),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(project)
        db.commit()
        db.refresh(project)
        logger.info(f"RDProject created: id={project.id}, code={project.project_code}")
        return self.get_project(db, project.id)

    def update_project(self, db: Session, project_id: int, data: dict, user_id: Optional[int] = None) -> Optional[dict]:
        """更新研发项目"""
        project = db.query(RDProject).filter(RDProject.id == project_id).first()
        if not project:
            return None

        updatable_fields = [
            "project_code", "name", "description",
            "therapeutic_area", "project_type",
            "priority",
            "planned_start_date", "actual_start_date",
            "planned_end_date", "actual_end_date",
            "project_manager_id", "sponsor",
            "compound_id", "current_phase",
            "progress_percent", "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(project, field, data[field])

        if "status" in data:
            project.status = ProjectStatus(data["status"])

        db.commit()
        db.refresh(project)
        logger.info(f"RDProject updated: id={project_id}")
        return self.get_project(db, project.id)

    # ── 任务 (WBS) ──────────────────────────────────────────

    def list_tasks(self, db: Session, project_id: int, parent_id: Optional[int] = None) -> list[dict]:
        """列出项目任务"""
        query = db.query(RDTask).filter(RDTask.project_id == project_id)

        if parent_id is not None:
            query = query.filter(RDTask.parent_id == parent_id)

        tasks = query.order_by(RDTask.sort_order).all()

        result = []
        for t in tasks:
            result.append({
                "id": t.id,
                "project_id": t.project_id,
                "parent_id": t.parent_id,
                "name": t.name,
                "description": t.description,
                "wbs_code": t.wbs_code,
                "status": t.status.value if t.status else None,
                "progress_percent": t.progress_percent,
                "planned_start": t.planned_start,
                "planned_end": t.planned_end,
                "actual_start": t.actual_start,
                "actual_end": t.actual_end,
                "estimated_hours": t.estimated_hours,
                "actual_hours": t.actual_hours,
                "depends_on": t.depends_on,
                "assignee_id": t.assignee_id,
                "assignee_name": t.assignee_name,
                "sort_order": t.sort_order,
                "notes": t.notes,
                "created_by": t.created_by,
                "created_at": t.created_at,
                "updated_at": t.updated_at,
            })
        return result

    def create_task(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建任务"""
        task = RDTask(
            project_id=data["project_id"],
            parent_id=data.get("parent_id"),
            name=data["name"],
            description=data.get("description"),
            wbs_code=data.get("wbs_code"),
            status=TaskStatus(data["status"]) if data.get("status") else TaskStatus.not_started,
            progress_percent=data.get("progress_percent", 0),
            planned_start=data.get("planned_start"),
            planned_end=data.get("planned_end"),
            actual_start=data.get("actual_start"),
            actual_end=data.get("actual_end"),
            estimated_hours=data.get("estimated_hours"),
            actual_hours=data.get("actual_hours", 0),
            depends_on=data.get("depends_on"),
            assignee_id=data.get("assignee_id"),
            assignee_name=data.get("assignee_name"),
            sort_order=data.get("sort_order", 0),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        logger.info(f"RDTask created: id={task.id}, project_id={task.project_id}")
        return {
            "id": task.id,
            "project_id": task.project_id,
            "parent_id": task.parent_id,
            "name": task.name,
            "description": task.description,
            "wbs_code": task.wbs_code,
            "status": task.status.value if task.status else None,
            "progress_percent": task.progress_percent,
            "planned_start": task.planned_start,
            "planned_end": task.planned_end,
            "actual_start": task.actual_start,
            "actual_end": task.actual_end,
            "estimated_hours": task.estimated_hours,
            "actual_hours": task.actual_hours,
            "depends_on": task.depends_on,
            "assignee_id": task.assignee_id,
            "assignee_name": task.assignee_name,
            "sort_order": task.sort_order,
            "notes": task.notes,
            "created_by": task.created_by,
            "created_at": task.created_at,
            "updated_at": task.updated_at,
        }

    def update_task(self, db: Session, task_id: int, data: dict) -> Optional[dict]:
        """更新任务"""
        task = db.query(RDTask).filter(RDTask.id == task_id).first()
        if not task:
            return None

        updatable_fields = [
            "name", "description", "wbs_code",
            "progress_percent",
            "planned_start", "planned_end",
            "actual_start", "actual_end",
            "estimated_hours", "actual_hours",
            "depends_on",
            "assignee_id", "assignee_name",
            "sort_order", "parent_id",
            "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(task, field, data[field])

        if "status" in data:
            task.status = TaskStatus(data["status"])

        db.commit()
        db.refresh(task)
        logger.info(f"RDTask updated: id={task_id}")
        return {
            "id": task.id,
            "project_id": task.project_id,
            "parent_id": task.parent_id,
            "name": task.name,
            "description": task.description,
            "wbs_code": task.wbs_code,
            "status": task.status.value if task.status else None,
            "progress_percent": task.progress_percent,
            "planned_start": task.planned_start,
            "planned_end": task.planned_end,
            "actual_start": task.actual_start,
            "actual_end": task.actual_end,
            "estimated_hours": task.estimated_hours,
            "actual_hours": task.actual_hours,
            "depends_on": task.depends_on,
            "assignee_id": task.assignee_id,
            "assignee_name": task.assignee_name,
            "sort_order": task.sort_order,
            "notes": task.notes,
            "created_by": task.created_by,
            "created_at": task.created_at,
            "updated_at": task.updated_at,
        }

    # ── 里程碑 ──────────────────────────────────────────

    def list_milestones(self, db: Session, project_id: int) -> list[dict]:
        """列出项目里程碑"""
        milestones = (
            db.query(RDMilestone)
            .filter(RDMilestone.project_id == project_id)
            .order_by(RDMilestone.planned_date)
            .all()
        )

        result = []
        for m in milestones:
            result.append({
                "id": m.id,
                "project_id": m.project_id,
                "name": m.name,
                "milestone_type": m.milestone_type.value if m.milestone_type else None,
                "description": m.description,
                "planned_date": m.planned_date,
                "actual_date": m.actual_date,
                "is_completed": m.is_completed,
                "task_id": m.task_id,
                "notes": m.notes,
                "created_at": m.created_at,
                "updated_at": m.updated_at,
            })
        return result

    def create_milestone(self, db: Session, data: dict) -> dict:
        """创建里程碑"""
        milestone = RDMilestone(
            project_id=data["project_id"],
            name=data["name"],
            milestone_type=MilestoneType(data["milestone_type"]) if data.get("milestone_type") else MilestoneType.other,
            description=data.get("description"),
            planned_date=data.get("planned_date"),
            actual_date=data.get("actual_date"),
            is_completed=data.get("is_completed", False),
            task_id=data.get("task_id"),
            notes=data.get("notes"),
        )
        db.add(milestone)
        db.commit()
        db.refresh(milestone)
        logger.info(f"RDMilestone created: id={milestone.id}, project_id={milestone.project_id}")
        return {
            "id": milestone.id,
            "project_id": milestone.project_id,
            "name": milestone.name,
            "milestone_type": milestone.milestone_type.value if milestone.milestone_type else None,
            "description": milestone.description,
            "planned_date": milestone.planned_date,
            "actual_date": milestone.actual_date,
            "is_completed": milestone.is_completed,
            "task_id": milestone.task_id,
            "notes": milestone.notes,
            "created_at": milestone.created_at,
            "updated_at": milestone.updated_at,
        }

    # ── 阶段门控 ──────────────────────────────────────────

    def list_gate_reviews(self, db: Session, project_id: int) -> list[dict]:
        """列出项目阶段门控评审"""
        reviews = (
            db.query(GateReview)
            .filter(GateReview.project_id == project_id)
            .order_by(GateReview.review_date.desc())
            .all()
        )

        result = []
        for r in reviews:
            result.append({
                "id": r.id,
                "project_id": r.project_id,
                "gate_name": r.gate_name,
                "gate_phase": r.gate_phase,
                "review_date": r.review_date,
                "decision": r.decision.value if r.decision else None,
                "criteria": r.criteria,
                "findings": r.findings,
                "recommendations": r.recommendations,
                "conditions": r.conditions,
                "reviewers": r.reviewers,
                "document_path": r.document_path,
                "notes": r.notes,
                "created_by": r.created_by,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
            })
        return result

    def create_gate_review(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建阶段门控评审"""
        review = GateReview(
            project_id=data["project_id"],
            gate_name=data["gate_name"],
            gate_phase=data.get("gate_phase"),
            review_date=data.get("review_date"),
            decision=GateDecision(data["decision"]) if data.get("decision") else GateDecision.pending,
            criteria=data.get("criteria"),
            findings=data.get("findings"),
            recommendations=data.get("recommendations"),
            conditions=data.get("conditions"),
            reviewers=data.get("reviewers"),
            document_path=data.get("document_path"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(review)
        db.commit()
        db.refresh(review)
        logger.info(f"GateReview created: id={review.id}, project_id={review.project_id}")
        return {
            "id": review.id,
            "project_id": review.project_id,
            "gate_name": review.gate_name,
            "gate_phase": review.gate_phase,
            "review_date": review.review_date,
            "decision": review.decision.value if review.decision else None,
            "criteria": review.criteria,
            "findings": review.findings,
            "recommendations": review.recommendations,
            "conditions": review.conditions,
            "reviewers": review.reviewers,
            "document_path": review.document_path,
            "notes": review.notes,
            "created_by": review.created_by,
            "created_at": review.created_at,
            "updated_at": review.updated_at,
        }

    # ── 资源分配 ──────────────────────────────────────────

    def list_resources(self, db: Session, project_id: int) -> list[dict]:
        """列出项目资源分配"""
        resources = (
            db.query(RDResource)
            .filter(RDResource.project_id == project_id)
            .order_by(RDResource.created_at.desc())
            .all()
        )

        result = []
        for r in resources:
            result.append({
                "id": r.id,
                "project_id": r.project_id,
                "task_id": r.task_id,
                "resource_type": r.resource_type,
                "resource_name": r.resource_name,
                "allocation_percent": r.allocation_percent,
                "hours_allocated": r.hours_allocated,
                "hours_used": r.hours_used,
                "start_date": r.start_date,
                "end_date": r.end_date,
                "notes": r.notes,
                "created_at": r.created_at,
            })
        return result

    def create_resource(self, db: Session, data: dict) -> dict:
        """创建资源分配"""
        resource = RDResource(
            project_id=data["project_id"],
            task_id=data.get("task_id"),
            resource_type=data["resource_type"],
            resource_name=data["resource_name"],
            allocation_percent=data.get("allocation_percent"),
            hours_allocated=data.get("hours_allocated"),
            hours_used=data.get("hours_used", 0),
            start_date=data.get("start_date"),
            end_date=data.get("end_date"),
            notes=data.get("notes"),
        )
        db.add(resource)
        db.commit()
        db.refresh(resource)
        logger.info(f"RDResource created: id={resource.id}, project_id={resource.project_id}")
        return {
            "id": resource.id,
            "project_id": resource.project_id,
            "task_id": resource.task_id,
            "resource_type": resource.resource_type,
            "resource_name": resource.resource_name,
            "allocation_percent": resource.allocation_percent,
            "hours_allocated": resource.hours_allocated,
            "hours_used": resource.hours_used,
            "start_date": resource.start_date,
            "end_date": resource.end_date,
            "notes": resource.notes,
            "created_at": resource.created_at,
        }

    # ── 预算 ──────────────────────────────────────────

    def list_budgets(self, db: Session, project_id: int) -> list[dict]:
        """列出项目预算"""
        budgets = (
            db.query(RDBudget)
            .filter(RDBudget.project_id == project_id)
            .order_by(RDBudget.year.desc())
            .all()
        )

        result = []
        for b in budgets:
            result.append({
                "id": b.id,
                "project_id": b.project_id,
                "name": b.name,
                "year": b.year,
                "total_budget": b.total_budget,
                "total_spent": b.total_spent,
                "currency": b.currency,
                "notes": b.notes,
                "created_by": b.created_by,
                "created_at": b.created_at,
                "updated_at": b.updated_at,
            })
        return result

    def create_budget(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建项目预算"""
        budget = RDBudget(
            project_id=data["project_id"],
            name=data["name"],
            year=data.get("year"),
            total_budget=data.get("total_budget"),
            total_spent=data.get("total_spent", 0),
            currency=data.get("currency", "CNY"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(budget)
        db.commit()
        db.refresh(budget)
        logger.info(f"RDBudget created: id={budget.id}, project_id={budget.project_id}")
        return self.get_budget(db, budget.id)

    def get_budget(self, db: Session, budget_id: int) -> Optional[dict]:
        """获取预算详情（含预算项）"""
        budget = db.query(RDBudget).filter(RDBudget.id == budget_id).first()
        if not budget:
            return None

        items = db.query(RDBudgetItem).filter(RDBudgetItem.budget_id == budget_id).all()

        return {
            "id": budget.id,
            "project_id": budget.project_id,
            "name": budget.name,
            "year": budget.year,
            "total_budget": budget.total_budget,
            "total_spent": budget.total_spent,
            "currency": budget.currency,
            "notes": budget.notes,
            "created_by": budget.created_by,
            "created_at": budget.created_at,
            "updated_at": budget.updated_at,
            "items": [
                {
                    "id": i.id,
                    "budget_id": i.budget_id,
                    "category": i.category.value if i.category else None,
                    "description": i.description,
                    "planned_amount": i.planned_amount,
                    "actual_amount": i.actual_amount,
                    "variance": i.variance,
                    "notes": i.notes,
                    "created_at": i.created_at,
                }
                for i in items
            ],
        }

    # ── 进度报告 ──────────────────────────────────────────

    def create_progress_report(self, db: Session, data: dict, user_id: Optional[int] = None) -> dict:
        """创建进度报告"""
        report = RDProgressReport(
            project_id=data["project_id"],
            report_type=data["report_type"],
            period_start=data.get("period_start"),
            period_end=data.get("period_end"),
            summary=data.get("summary"),
            accomplishments=data.get("accomplishments"),
            issues=data.get("issues"),
            risks=data.get("risks"),
            next_steps=data.get("next_steps"),
            document_path=data.get("document_path"),
            created_by=user_id,
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        logger.info(f"RDProgressReport created: id={report.id}, project_id={report.project_id}")
        return {
            "id": report.id,
            "project_id": report.project_id,
            "report_type": report.report_type,
            "period_start": report.period_start,
            "period_end": report.period_end,
            "summary": report.summary,
            "accomplishments": report.accomplishments,
            "issues": report.issues,
            "risks": report.risks,
            "next_steps": report.next_steps,
            "document_path": report.document_path,
            "created_by": report.created_by,
            "created_at": report.created_at,
        }

    # ── 仪表盘 ──────────────────────────────────────────

    def get_dashboard(self, db: Session) -> dict:
        """RDMS 仪表盘聚合统计"""
        # 1. 项目统计
        total_projects = db.query(sa_func.count(RDProject.id)).scalar() or 0

        active_projects = (
            db.query(sa_func.count(RDProject.id))
            .filter(RDProject.status == ProjectStatus.active)
            .scalar()
        ) or 0

        completed_projects = (
            db.query(sa_func.count(RDProject.id))
            .filter(RDProject.status == ProjectStatus.completed)
            .scalar()
        ) or 0

        completion_rate = round(completed_projects / total_projects * 100, 1) if total_projects > 0 else 0

        # 2. 风险项目（on_hold 或高优先级）
        at_risk_count = (
            db.query(sa_func.count(RDProject.id))
            .filter(
                RDProject.status.in_([ProjectStatus.on_hold]),
            )
            .scalar()
        ) or 0

        # 3. 按状态分布
        status_dist = defaultdict(int)
        status_counts = (
            db.query(RDProject.status, sa_func.count(RDProject.id))
            .group_by(RDProject.status)
            .all()
        )
        for status, count in status_counts:
            status_dist[status.value if status else "unknown"] = count

        # 4. 按阶段分布
        phase_dist = defaultdict(int)
        phase_counts = (
            db.query(RDProject.current_phase, sa_func.count(RDProject.id))
            .filter(RDProject.current_phase.isnot(None))
            .group_by(RDProject.current_phase)
            .all()
        )
        for phase, count in phase_counts:
            phase_dist[phase] = count

        # 5. 预算概览
        total_budget = db.query(sa_func.coalesce(sa_func.sum(RDBudget.total_budget), 0)).scalar() or 0
        total_spent = db.query(sa_func.coalesce(sa_func.sum(RDBudget.total_spent), 0)).scalar() or 0

        return {
            "total_projects": total_projects,
            "active_projects": active_projects,
            "at_risk_count": at_risk_count,
            "completion_rate": completion_rate,
            "projects_by_status": dict(status_dist),
            "projects_by_phase": dict(phase_dist),
            "budget_overview": {
                "total_budget": total_budget,
                "total_spent": total_spent,
                "remaining": total_budget - total_spent,
                "utilization_rate": round(total_spent / total_budget * 100, 1) if total_budget > 0 else 0,
            },
        }


rdms_service = RDMS()
