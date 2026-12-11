import logging
from typing import Optional
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import func as sa_func

from app.models.ctms import (
    Site, SiteStatus,
    SiteContact,
    MonitoringVisit, VisitType, VisitStatus,
    VisitFinding,
    SiteContract, ContractStatus,
    SiteBudgetItem,
    RiskIndicator, RiskLevel, KRIStatus,
    RiskAssessment,
)
from app.models.monitoring import Study, Subject, SubjectStatus

logger = logging.getLogger(__name__)


class CtmService:
    """临床试验管理系统(CTMS)服务"""

    # ── 研究中心 ──────────────────────────────────────────

    def list_sites(
        self,
        db: Session,
        study_id: int,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出研究中心（分页）"""
        query = db.query(Site).filter(Site.study_id == study_id)

        if status:
            query = query.filter(Site.status == SiteStatus(status))

        total = query.count()
        sites = (
            query
            .order_by(Site.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for s in sites:
            result.append({
                "id": s.id,
                "study_id": s.study_id,
                "site_number": s.site_number,
                "site_name": s.site_name,
                "institution": s.institution,
                "country": s.country,
                "province": s.province,
                "city": s.city,
                "pi_name": s.pi_name,
                "status": s.status.value if s.status else None,
                "enrollment_target": s.enrollment_target,
                "activation_date": s.activation_date,
                "created_at": s.created_at,
            })
        return result, total

    def get_site(self, db: Session, site_id: int) -> Optional[dict]:
        """获取研究中心详情"""
        site = db.query(Site).filter(Site.id == site_id).first()
        if not site:
            return None

        contacts = db.query(SiteContact).filter(SiteContact.site_id == site_id).all()

        return {
            "id": site.id,
            "study_id": site.study_id,
            "site_number": site.site_number,
            "site_name": site.site_name,
            "institution": site.institution,
            "country": site.country,
            "province": site.province,
            "city": site.city,
            "address": site.address,
            "pi_name": site.pi_name,
            "pi_email": site.pi_email,
            "pi_phone": site.pi_phone,
            "bed_count": site.bed_count,
            "specialty": site.specialty,
            "status": site.status.value if site.status else None,
            "enrollment_target": site.enrollment_target,
            "selection_date": site.selection_date,
            "activation_date": site.activation_date,
            "closure_date": site.closure_date,
            "notes": site.notes,
            "created_by": site.created_by,
            "created_at": site.created_at,
            "updated_at": site.updated_at,
            "contacts": [
                {
                    "id": c.id,
                    "name": c.name,
                    "role": c.role,
                    "email": c.email,
                    "phone": c.phone,
                    "is_primary": c.is_primary,
                }
                for c in contacts
            ],
        }

    def create_site(self, db: Session, data: dict, user_id: Optional[int] = None) -> Site:
        """创建研究中心"""
        site = Site(
            study_id=data["study_id"],
            site_number=data.get("site_number"),
            site_name=data["site_name"],
            institution=data.get("institution"),
            country=data.get("country"),
            province=data.get("province"),
            city=data.get("city"),
            address=data.get("address"),
            pi_name=data.get("pi_name"),
            pi_email=data.get("pi_email"),
            pi_phone=data.get("pi_phone"),
            bed_count=data.get("bed_count"),
            specialty=data.get("specialty"),
            status=SiteStatus(data["status"]) if data.get("status") else SiteStatus.potential,
            enrollment_target=data.get("enrollment_target"),
            selection_date=data.get("selection_date"),
            activation_date=data.get("activation_date"),
            closure_date=data.get("closure_date"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(site)
        db.commit()
        db.refresh(site)
        logger.info(f"Site created: id={site.id}, name={site.site_name}")
        return site

    def update_site(self, db: Session, site_id: int, data: dict) -> Optional[Site]:
        """更新研究中心"""
        site = db.query(Site).filter(Site.id == site_id).first()
        if not site:
            return None

        updatable_fields = [
            "site_number", "site_name", "institution",
            "country", "province", "city", "address",
            "pi_name", "pi_email", "pi_phone",
            "bed_count", "specialty",
            "enrollment_target",
            "selection_date", "activation_date", "closure_date",
            "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(site, field, data[field])

        if "status" in data:
            site.status = SiteStatus(data["status"])

        db.commit()
        db.refresh(site)
        logger.info(f"Site updated: id={site_id}")
        return site

    def get_site_enrollment(self, db: Session, site_id: int) -> Optional[dict]:
        """获取中心入组数据"""
        site = db.query(Site).filter(Site.id == site_id).first()
        if not site:
            return None

        # 通过 Subject 关联 study 获取入组信息
        # Site 本身没有直接关联 Subject，按 study_id 统计
        total_enrolled = (
            db.query(sa_func.count(Subject.id))
            .filter(
                Subject.study_id == site.study_id,
                Subject.status == SubjectStatus.enrolled,
            )
            .scalar()
        ) or 0

        total_subjects = (
            db.query(sa_func.count(Subject.id))
            .filter(Subject.study_id == site.study_id)
            .scalar()
        ) or 0

        target = site.enrollment_target or 0
        enrollment_rate = round(total_enrolled / target * 100, 1) if target > 0 else 0

        return {
            "site_id": site_id,
            "site_name": site.site_name,
            "enrollment_target": target,
            "total_enrolled": total_enrolled,
            "total_subjects": total_subjects,
            "enrollment_rate": enrollment_rate,
        }

    # ── 中心联系人 ──────────────────────────────────────────

    def add_contact(self, db: Session, site_id: int, data: dict) -> SiteContact:
        """添加中心联系人"""
        contact = SiteContact(
            site_id=site_id,
            name=data["name"],
            role=data.get("role"),
            email=data.get("email"),
            phone=data.get("phone"),
            is_primary=data.get("is_primary", False),
        )
        db.add(contact)
        db.commit()
        db.refresh(contact)
        logger.info(f"Site contact added: id={contact.id}, site_id={site_id}")
        return contact

    def update_contact(self, db: Session, contact_id: int, data: dict) -> Optional[SiteContact]:
        """更新中心联系人"""
        contact = db.query(SiteContact).filter(SiteContact.id == contact_id).first()
        if not contact:
            return None

        updatable_fields = ["name", "role", "email", "phone", "is_primary"]
        for field in updatable_fields:
            if field in data:
                setattr(contact, field, data[field])

        db.commit()
        db.refresh(contact)
        logger.info(f"Site contact updated: id={contact_id}")
        return contact

    def delete_contact(self, db: Session, contact_id: int) -> bool:
        """删除中心联系人"""
        contact = db.query(SiteContact).filter(SiteContact.id == contact_id).first()
        if not contact:
            return False

        db.delete(contact)
        db.commit()
        logger.info(f"Site contact deleted: id={contact_id}")
        return True

    # ── 监查访视 ──────────────────────────────────────────

    def list_visits(
        self,
        db: Session,
        study_id: int,
        site_id: Optional[int] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出监查访视（分页）"""
        query = db.query(MonitoringVisit).filter(MonitoringVisit.study_id == study_id)

        if site_id:
            query = query.filter(MonitoringVisit.site_id == site_id)
        if status:
            query = query.filter(MonitoringVisit.status == VisitStatus(status))

        total = query.count()
        visits = (
            query
            .order_by(MonitoringVisit.planned_date.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for v in visits:
            result.append({
                "id": v.id,
                "study_id": v.study_id,
                "site_id": v.site_id,
                "visit_type": v.visit_type.value if v.visit_type else None,
                "status": v.status.value if v.status else None,
                "planned_date": v.planned_date,
                "actual_date": v.actual_date,
                "monitor_name": v.monitor_name,
                "follow_up_required": v.follow_up_required,
                "created_at": v.created_at,
            })
        return result, total

    def get_visit(self, db: Session, visit_id: int) -> Optional[dict]:
        """获取监查访视详情"""
        visit = db.query(MonitoringVisit).filter(MonitoringVisit.id == visit_id).first()
        if not visit:
            return None

        findings = db.query(VisitFinding).filter(VisitFinding.visit_id == visit_id).all()

        return {
            "id": visit.id,
            "study_id": visit.study_id,
            "site_id": visit.site_id,
            "visit_type": visit.visit_type.value if visit.visit_type else None,
            "status": visit.status.value if visit.status else None,
            "planned_date": visit.planned_date,
            "actual_date": visit.actual_date,
            "monitor_id": visit.monitor_id,
            "monitor_name": visit.monitor_name,
            "visit_scope": visit.visit_scope,
            "visit_findings": visit.visit_findings,
            "action_items": visit.action_items,
            "report_file_path": visit.report_file_path,
            "report_status": visit.report_status,
            "follow_up_required": visit.follow_up_required,
            "follow_up_date": visit.follow_up_date,
            "notes": visit.notes,
            "created_by": visit.created_by,
            "created_at": visit.created_at,
            "updated_at": visit.updated_at,
            "findings": [
                {
                    "id": f.id,
                    "category": f.category,
                    "severity": f.severity,
                    "description": f.description,
                    "recommendation": f.recommendation,
                    "capa_required": f.capa_required,
                    "status": f.status,
                    "resolved_at": f.resolved_at,
                }
                for f in findings
            ],
        }

    def create_visit(self, db: Session, data: dict, user_id: Optional[int] = None) -> MonitoringVisit:
        """创建监查访视"""
        visit = MonitoringVisit(
            study_id=data["study_id"],
            site_id=data["site_id"],
            visit_type=VisitType(data["visit_type"]) if data.get("visit_type") else VisitType.mv,
            status=VisitStatus(data["status"]) if data.get("status") else VisitStatus.planned,
            planned_date=data.get("planned_date"),
            actual_date=data.get("actual_date"),
            monitor_id=data.get("monitor_id"),
            monitor_name=data.get("monitor_name"),
            visit_scope=data.get("visit_scope"),
            visit_findings=data.get("visit_findings"),
            action_items=data.get("action_items"),
            report_file_path=data.get("report_file_path"),
            report_status=data.get("report_status"),
            follow_up_required=data.get("follow_up_required", False),
            follow_up_date=data.get("follow_up_date"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(visit)
        db.commit()
        db.refresh(visit)
        logger.info(f"Monitoring visit created: id={visit.id}, study_id={visit.study_id}, site_id={visit.site_id}")
        return visit

    def update_visit(self, db: Session, visit_id: int, data: dict) -> Optional[MonitoringVisit]:
        """更新监查访视"""
        visit = db.query(MonitoringVisit).filter(MonitoringVisit.id == visit_id).first()
        if not visit:
            return None

        updatable_fields = [
            "planned_date", "actual_date",
            "monitor_id", "monitor_name",
            "visit_scope", "visit_findings", "action_items",
            "report_file_path", "report_status",
            "follow_up_required", "follow_up_date",
            "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(visit, field, data[field])

        if "visit_type" in data:
            visit.visit_type = VisitType(data["visit_type"])
        if "status" in data:
            visit.status = VisitStatus(data["status"])

        db.commit()
        db.refresh(visit)
        logger.info(f"Monitoring visit updated: id={visit_id}")
        return visit

    # ── 访视发现 ──────────────────────────────────────────

    def add_finding(self, db: Session, visit_id: int, data: dict) -> VisitFinding:
        """添加访视发现"""
        finding = VisitFinding(
            visit_id=visit_id,
            category=data["category"],
            severity=data.get("severity"),
            description=data["description"],
            recommendation=data.get("recommendation"),
            capa_required=data.get("capa_required", False),
            status=data.get("status", "open"),
        )
        db.add(finding)
        db.commit()
        db.refresh(finding)
        logger.info(f"Visit finding added: id={finding.id}, visit_id={visit_id}")
        return finding

    def update_finding(self, db: Session, finding_id: int, data: dict) -> Optional[VisitFinding]:
        """更新访视发现"""
        finding = db.query(VisitFinding).filter(VisitFinding.id == finding_id).first()
        if not finding:
            return None

        updatable_fields = [
            "category", "severity", "description",
            "recommendation", "capa_required", "status", "resolved_at",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(finding, field, data[field])

        db.commit()
        db.refresh(finding)
        logger.info(f"Visit finding updated: id={finding_id}")
        return finding

    # ── 中心合同 ──────────────────────────────────────────

    def list_contracts(self, db: Session, site_id: int) -> list[dict]:
        """列出中心合同"""
        contracts = (
            db.query(SiteContract)
            .filter(SiteContract.site_id == site_id)
            .order_by(SiteContract.created_at.desc())
            .all()
        )

        result = []
        for c in contracts:
            result.append({
                "id": c.id,
                "site_id": c.site_id,
                "contract_type": c.contract_type,
                "status": c.status.value if c.status else None,
                "total_amount": c.total_amount,
                "currency": c.currency,
                "signing_date": c.signing_date,
                "effective_date": c.effective_date,
                "expiry_date": c.expiry_date,
                "created_at": c.created_at,
            })
        return result

    def create_contract(self, db: Session, data: dict, user_id: Optional[int] = None) -> SiteContract:
        """创建中心合同"""
        contract = SiteContract(
            site_id=data["site_id"],
            contract_type=data["contract_type"],
            status=ContractStatus(data["status"]) if data.get("status") else ContractStatus.draft,
            total_amount=data.get("total_amount"),
            currency=data.get("currency", "CNY"),
            contract_file_path=data.get("contract_file_path"),
            signing_date=data.get("signing_date"),
            effective_date=data.get("effective_date"),
            expiry_date=data.get("expiry_date"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(contract)
        db.commit()
        db.refresh(contract)
        logger.info(f"Site contract created: id={contract.id}, site_id={contract.site_id}")
        return contract

    def get_contract(self, db: Session, contract_id: int) -> Optional[dict]:
        """获取合同详情（含预算项）"""
        contract = db.query(SiteContract).filter(SiteContract.id == contract_id).first()
        if not contract:
            return None

        budget_items = (
            db.query(SiteBudgetItem)
            .filter(SiteBudgetItem.contract_id == contract_id)
            .all()
        )

        return {
            "id": contract.id,
            "site_id": contract.site_id,
            "contract_type": contract.contract_type,
            "status": contract.status.value if contract.status else None,
            "total_amount": contract.total_amount,
            "currency": contract.currency,
            "contract_file_path": contract.contract_file_path,
            "signing_date": contract.signing_date,
            "effective_date": contract.effective_date,
            "expiry_date": contract.expiry_date,
            "notes": contract.notes,
            "created_by": contract.created_by,
            "created_at": contract.created_at,
            "updated_at": contract.updated_at,
            "budget_items": [
                {
                    "id": b.id,
                    "category": b.category,
                    "description": b.description,
                    "unit_price": b.unit_price,
                    "quantity": b.quantity,
                    "total": b.total,
                    "paid_amount": b.paid_amount,
                    "payment_status": b.payment_status,
                }
                for b in budget_items
            ],
        }

    # ── 风险管理 ──────────────────────────────────────────

    def list_indicators(self, db: Session, study_id: int) -> list[dict]:
        """列出风险指标"""
        indicators = (
            db.query(RiskIndicator)
            .filter(RiskIndicator.study_id == study_id, RiskIndicator.is_active == True)
            .order_by(RiskIndicator.created_at.desc())
            .all()
        )

        result = []
        for ind in indicators:
            result.append({
                "id": ind.id,
                "study_id": ind.study_id,
                "name": ind.name,
                "category": ind.category,
                "description": ind.description,
                "watch_threshold": ind.watch_threshold,
                "alert_threshold": ind.alert_threshold,
                "action_threshold": ind.action_threshold,
                "calculation_method": ind.calculation_method,
                "unit": ind.unit,
                "review_frequency": ind.review_frequency,
                "is_active": ind.is_active,
                "created_at": ind.created_at,
            })
        return result

    def create_indicator(self, db: Session, data: dict, user_id: Optional[int] = None) -> RiskIndicator:
        """创建风险指标"""
        indicator = RiskIndicator(
            study_id=data["study_id"],
            name=data["name"],
            category=data["category"],
            description=data.get("description"),
            watch_threshold=data.get("watch_threshold"),
            alert_threshold=data.get("alert_threshold"),
            action_threshold=data.get("action_threshold"),
            calculation_method=data.get("calculation_method"),
            unit=data.get("unit"),
            review_frequency=data.get("review_frequency"),
            is_active=data.get("is_active", True),
            created_by=user_id,
        )
        db.add(indicator)
        db.commit()
        db.refresh(indicator)
        logger.info(f"Risk indicator created: id={indicator.id}, name={indicator.name}")
        return indicator

    def create_assessment(self, db: Session, data: dict, user_id: Optional[int] = None) -> RiskAssessment:
        """创建风险评估"""
        assessment = RiskAssessment(
            indicator_id=data["indicator_id"],
            site_id=data.get("site_id"),
            assessment_date=data["assessment_date"],
            measured_value=data.get("measured_value"),
            status=KRIStatus(data["status"]) if data.get("status") else KRIStatus.normal,
            risk_level=RiskLevel(data["risk_level"]) if data.get("risk_level") else RiskLevel.low,
            trend=data.get("trend"),
            root_cause=data.get("root_cause"),
            mitigation_action=data.get("mitigation_action"),
            responsible_person=data.get("responsible_person"),
            due_date=data.get("due_date"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(assessment)
        db.commit()
        db.refresh(assessment)
        logger.info(f"Risk assessment created: id={assessment.id}, indicator_id={assessment.indicator_id}")
        return assessment

    def list_assessments(self, db: Session, indicator_id: int) -> list[dict]:
        """列出风险评估记录"""
        assessments = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.indicator_id == indicator_id)
            .order_by(RiskAssessment.assessment_date.desc())
            .all()
        )

        result = []
        for a in assessments:
            result.append({
                "id": a.id,
                "indicator_id": a.indicator_id,
                "site_id": a.site_id,
                "assessment_date": a.assessment_date,
                "measured_value": a.measured_value,
                "status": a.status.value if a.status else None,
                "risk_level": a.risk_level.value if a.risk_level else None,
                "trend": a.trend,
                "root_cause": a.root_cause,
                "mitigation_action": a.mitigation_action,
                "responsible_person": a.responsible_person,
                "due_date": a.due_date,
                "notes": a.notes,
                "created_by": a.created_by,
                "created_at": a.created_at,
            })
        return result

    # ── 仪表盘 ──────────────────────────────────────────

    def get_dashboard(self, db: Session, study_id: int) -> dict:
        """CTMS 仪表盘聚合统计"""
        # 1. 中心统计
        total_sites = (
            db.query(sa_func.count(Site.id))
            .filter(Site.study_id == study_id)
            .scalar()
        ) or 0

        active_sites = (
            db.query(sa_func.count(Site.id))
            .filter(Site.study_id == study_id, Site.status == SiteStatus.active)
            .scalar()
        ) or 0

        # 中心状态分布
        site_status_dist = defaultdict(int)
        status_counts = (
            db.query(Site.status, sa_func.count(Site.id))
            .filter(Site.study_id == study_id)
            .group_by(Site.status)
            .all()
        )
        for status, count in status_counts:
            site_status_dist[status.value if status else "unknown"] = count

        # 2. 入组数据
        total_enrollment_target = (
            db.query(sa_func.coalesce(sa_func.sum(Site.enrollment_target), 0))
            .filter(Site.study_id == study_id)
            .scalar()
        ) or 0

        total_enrolled = (
            db.query(sa_func.count(Subject.id))
            .filter(Subject.study_id == study_id, Subject.status == SubjectStatus.enrolled)
            .scalar()
        ) or 0

        enrollment_rate = round(total_enrolled / total_enrollment_target * 100, 1) if total_enrollment_target > 0 else 0

        # 入组趋势（按月）
        enrollment_trend = []
        enrollment_by_month = (
            db.query(
                sa_func.DATE_FORMAT(Subject.enrollment_date, "%Y-%m-01").label("month"),
                sa_func.count(Subject.id),
            )
            .filter(
                Subject.study_id == study_id,
                Subject.enrollment_date.isnot(None),
            )
            .group_by("month")
            .order_by("month")
            .all()
        )
        for month, count in enrollment_by_month:
            if month:
                enrollment_trend.append({
                    "month": month[:7],
                    "count": count,
                })

        # 3. 待处理访视
        pending_visits = (
            db.query(sa_func.count(MonitoringVisit.id))
            .filter(
                MonitoringVisit.study_id == study_id,
                MonitoringVisit.status.in_([VisitStatus.planned, VisitStatus.scheduled]),
            )
            .scalar()
        ) or 0

        # 4. 未关闭发现
        open_findings = (
            db.query(sa_func.count(VisitFinding.id))
            .join(MonitoringVisit, VisitFinding.visit_id == MonitoringVisit.id)
            .filter(
                MonitoringVisit.study_id == study_id,
                VisitFinding.status.in_(["open", "in_progress"]),
            )
            .scalar()
        ) or 0

        # 5. 活跃风险
        active_risks = (
            db.query(sa_func.count(sa_func.distinct(RiskIndicator.id)))
            .filter(
                RiskIndicator.study_id == study_id,
                RiskIndicator.is_active == True,
            )
            .scalar()
        ) or 0

        # 6. 风险热力图（按指标×中心）
        risk_heatmap = []
        indicators = (
            db.query(RiskIndicator)
            .filter(RiskIndicator.study_id == study_id, RiskIndicator.is_active == True)
            .all()
        )
        sites = db.query(Site).filter(Site.study_id == study_id).all()

        for indicator in indicators:
            for site in sites:
                latest_assessment = (
                    db.query(RiskAssessment)
                    .filter(
                        RiskAssessment.indicator_id == indicator.id,
                        RiskAssessment.site_id == site.id,
                    )
                    .order_by(RiskAssessment.assessment_date.desc())
                    .first()
                )
                if latest_assessment:
                    risk_heatmap.append({
                        "indicator_id": indicator.id,
                        "indicator_name": indicator.name,
                        "site_id": site.id,
                        "site_name": site.site_name,
                        "risk_level": latest_assessment.risk_level.value if latest_assessment.risk_level else None,
                        "measured_value": latest_assessment.measured_value,
                        "status": latest_assessment.status.value if latest_assessment.status else None,
                    })

        return {
            "study_id": study_id,
            "total_sites": total_sites,
            "active_sites": active_sites,
            "enrollment": {
                "target": total_enrollment_target,
                "enrolled": total_enrolled,
                "rate": enrollment_rate,
            },
            "pending_visits": pending_visits,
            "open_findings": open_findings,
            "active_risks": active_risks,
            "site_status_distribution": dict(site_status_dist),
            "enrollment_trend": enrollment_trend,
            "risk_heatmap": risk_heatmap,
        }


ctms_service = CtmService()
