import logging
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import func as sa_func

from app.models.qms import (
    CAPA, CAPAStatus, CAPASource,
    Deviation, DeviationClass, DeviationStatus,
    ChangeControl, ChangeStatus, ChangeImpact,
    OOSInvestigation,
    SOPDocument, SOPStatus,
    QualityMetric,
)

logger = logging.getLogger(__name__)


class QMSService:
    """质量管理系统(QMS)服务"""

    # ── CAPA ──────────────────────────────────────────

    def list_capas(
        self,
        db: Session,
        status: Optional[str] = None,
        source: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出CAPA（分页）"""
        query = db.query(CAPA)

        if status:
            query = query.filter(CAPA.status == CAPAStatus(status))
        if source:
            query = query.filter(CAPA.source == CAPASource(source))

        total = query.count()
        capas = (
            query
            .order_by(CAPA.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for c in capas:
            result.append({
                "id": c.id,
                "capa_number": c.capa_number,
                "title": c.title,
                "source": c.source.value if c.source else None,
                "is_corrective": c.is_corrective,
                "is_preventive": c.is_preventive,
                "status": c.status.value if c.status else None,
                "responsible_person": c.responsible_person,
                "due_date": c.due_date,
                "closure_date": c.closure_date,
                "created_at": c.created_at,
            })
        return result, total

    def get_capa(self, db: Session, capa_id: int) -> Optional[dict]:
        """获取CAPA详情"""
        capa = db.query(CAPA).filter(CAPA.id == capa_id).first()
        if not capa:
            return None

        return {
            "id": capa.id,
            "capa_number": capa.capa_number,
            "title": capa.title,
            "description": capa.description,
            "source": capa.source.value if capa.source else None,
            "source_reference": capa.source_reference,
            "is_corrective": capa.is_corrective,
            "is_preventive": capa.is_preventive,
            "status": capa.status.value if capa.status else None,
            "root_cause": capa.root_cause,
            "root_cause_method": capa.root_cause_method,
            "corrective_action": capa.corrective_action,
            "preventive_action": capa.preventive_action,
            "deviation_id": capa.deviation_id,
            "responsible_person": capa.responsible_person,
            "assignee_id": capa.assignee_id,
            "due_date": capa.due_date,
            "implementation_date": capa.implementation_date,
            "verification_date": capa.verification_date,
            "closure_date": capa.closure_date,
            "verification_method": capa.verification_method,
            "verification_result": capa.verification_result,
            "effectiveness_check": capa.effectiveness_check,
            "notes": capa.notes,
            "created_by": capa.created_by,
            "created_at": capa.created_at,
            "updated_at": capa.updated_at,
        }

    def create_capa(self, db: Session, data: dict, user_id: Optional[int] = None) -> CAPA:
        """创建CAPA"""
        capa = CAPA(
            capa_number=data["capa_number"],
            title=data["title"],
            description=data.get("description"),
            source=CAPASource(data["source"]) if data.get("source") else CAPASource.other,
            source_reference=data.get("source_reference"),
            is_corrective=data.get("is_corrective", True),
            is_preventive=data.get("is_preventive", False),
            status=CAPAStatus(data["status"]) if data.get("status") else CAPAStatus.open,
            root_cause=data.get("root_cause"),
            root_cause_method=data.get("root_cause_method"),
            corrective_action=data.get("corrective_action"),
            preventive_action=data.get("preventive_action"),
            deviation_id=data.get("deviation_id"),
            responsible_person=data.get("responsible_person"),
            assignee_id=data.get("assignee_id"),
            due_date=data.get("due_date"),
            implementation_date=data.get("implementation_date"),
            verification_date=data.get("verification_date"),
            closure_date=data.get("closure_date"),
            verification_method=data.get("verification_method"),
            verification_result=data.get("verification_result"),
            effectiveness_check=data.get("effectiveness_check"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(capa)
        db.commit()
        db.refresh(capa)
        logger.info(f"CAPA created: id={capa.id}, number={capa.capa_number}")
        return capa

    def update_capa(self, db: Session, capa_id: int, data: dict, user_id: Optional[int] = None) -> Optional[CAPA]:
        """更新CAPA"""
        capa = db.query(CAPA).filter(CAPA.id == capa_id).first()
        if not capa:
            return None

        updatable_fields = [
            "title", "description", "source_reference",
            "root_cause", "root_cause_method",
            "corrective_action", "preventive_action",
            "deviation_id", "responsible_person", "assignee_id",
            "due_date", "implementation_date", "verification_date", "closure_date",
            "verification_method", "verification_result", "effectiveness_check",
            "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(capa, field, data[field])

        if "source" in data:
            capa.source = CAPASource(data["source"])
        if "status" in data:
            capa.status = CAPAStatus(data["status"])
        if "is_corrective" in data:
            capa.is_corrective = data["is_corrective"]
        if "is_preventive" in data:
            capa.is_preventive = data["is_preventive"]

        db.commit()
        db.refresh(capa)
        logger.info(f"CAPA updated: id={capa_id}")
        return capa

    # ── 偏差 ──────────────────────────────────────────

    def list_deviations(
        self,
        db: Session,
        status: Optional[str] = None,
        deviation_class: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出偏差（分页）"""
        query = db.query(Deviation)

        if status:
            query = query.filter(Deviation.status == DeviationStatus(status))
        if deviation_class:
            query = query.filter(Deviation.deviation_class == DeviationClass(deviation_class))

        total = query.count()
        deviations = (
            query
            .order_by(Deviation.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for d in deviations:
            result.append({
                "id": d.id,
                "deviation_number": d.deviation_number,
                "title": d.title,
                "description": d.description,
                "deviation_class": d.deviation_class.value if d.deviation_class else None,
                "deviation_type": d.deviation_type,
                "status": d.status.value if d.status else None,
                "discovery_date": d.discovery_date,
                "discovery_location": d.discovery_location,
                "impact_assessment": d.impact_assessment,
                "impact_on_product": d.impact_on_product,
                "impact_on_patient": d.impact_on_patient,
                "investigation_summary": d.investigation_summary,
                "root_cause": d.root_cause,
                "capa_id": d.capa_id,
                "responsible_person": d.responsible_person,
                "due_date": d.due_date,
                "closure_date": d.closure_date,
                "notes": d.notes,
                "created_by": d.created_by,
                "created_at": d.created_at,
                "updated_at": d.updated_at,
            })
        return result, total

    def get_deviation(self, db: Session, deviation_id: int) -> Optional[dict]:
        """获取偏差详情"""
        deviation = db.query(Deviation).filter(Deviation.id == deviation_id).first()
        if not deviation:
            return None

        return {
            "id": deviation.id,
            "deviation_number": deviation.deviation_number,
            "title": deviation.title,
            "description": deviation.description,
            "deviation_class": deviation.deviation_class.value if deviation.deviation_class else None,
            "deviation_type": deviation.deviation_type,
            "status": deviation.status.value if deviation.status else None,
            "discovery_date": deviation.discovery_date,
            "discovery_location": deviation.discovery_location,
            "impact_assessment": deviation.impact_assessment,
            "impact_on_product": deviation.impact_on_product,
            "impact_on_patient": deviation.impact_on_patient,
            "investigation_summary": deviation.investigation_summary,
            "root_cause": deviation.root_cause,
            "capa_id": deviation.capa_id,
            "responsible_person": deviation.responsible_person,
            "due_date": deviation.due_date,
            "closure_date": deviation.closure_date,
            "notes": deviation.notes,
            "created_by": deviation.created_by,
            "created_at": deviation.created_at,
            "updated_at": deviation.updated_at,
        }

    def create_deviation(self, db: Session, data: dict, user_id: Optional[int] = None) -> Deviation:
        """创建偏差"""
        deviation = Deviation(
            deviation_number=data["deviation_number"],
            title=data["title"],
            description=data.get("description"),
            deviation_class=DeviationClass(data["deviation_class"]) if data.get("deviation_class") else DeviationClass.minor,
            deviation_type=data.get("deviation_type"),
            status=DeviationStatus(data["status"]) if data.get("status") else DeviationStatus.open,
            discovery_date=data.get("discovery_date"),
            discovery_location=data.get("discovery_location"),
            impact_assessment=data.get("impact_assessment"),
            impact_on_product=data.get("impact_on_product"),
            impact_on_patient=data.get("impact_on_patient"),
            investigation_summary=data.get("investigation_summary"),
            root_cause=data.get("root_cause"),
            capa_id=data.get("capa_id"),
            responsible_person=data.get("responsible_person"),
            due_date=data.get("due_date"),
            closure_date=data.get("closure_date"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(deviation)
        db.commit()
        db.refresh(deviation)
        logger.info(f"Deviation created: id={deviation.id}, number={deviation.deviation_number}")
        return deviation

    def update_deviation(self, db: Session, deviation_id: int, data: dict, user_id: Optional[int] = None) -> Optional[Deviation]:
        """更新偏差"""
        deviation = db.query(Deviation).filter(Deviation.id == deviation_id).first()
        if not deviation:
            return None

        updatable_fields = [
            "title", "description", "deviation_type",
            "discovery_date", "discovery_location",
            "impact_assessment", "impact_on_product", "impact_on_patient",
            "investigation_summary", "root_cause",
            "capa_id", "responsible_person",
            "due_date", "closure_date", "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(deviation, field, data[field])

        if "deviation_class" in data:
            deviation.deviation_class = DeviationClass(data["deviation_class"])
        if "status" in data:
            deviation.status = DeviationStatus(data["status"])

        db.commit()
        db.refresh(deviation)
        logger.info(f"Deviation updated: id={deviation_id}")
        return deviation

    # ── 变更控制 ──────────────────────────────────────────

    def list_changes(
        self,
        db: Session,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出变更控制（分页）"""
        query = db.query(ChangeControl)

        if status:
            query = query.filter(ChangeControl.status == ChangeStatus(status))

        total = query.count()
        changes = (
            query
            .order_by(ChangeControl.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for c in changes:
            result.append({
                "id": c.id,
                "change_number": c.change_number,
                "title": c.title,
                "description": c.description,
                "change_type": c.change_type,
                "status": c.status.value if c.status else None,
                "impact": c.impact.value if c.impact else None,
                "impact_assessment": c.impact_assessment,
                "affected_documents": c.affected_documents,
                "affected_systems": c.affected_systems,
                "proposed_by": c.proposed_by,
                "reviewed_by": c.reviewed_by,
                "approved_by": c.approved_by,
                "proposed_date": c.proposed_date,
                "approval_date": c.approval_date,
                "implementation_date": c.implementation_date,
                "closure_date": c.closure_date,
                "implementation_plan": c.implementation_plan,
                "implementation_result": c.implementation_result,
                "capa_required": c.capa_required,
                "capa_id": c.capa_id,
                "notes": c.notes,
                "created_by": c.created_by,
                "created_at": c.created_at,
                "updated_at": c.updated_at,
            })
        return result, total

    def get_change(self, db: Session, change_id: int) -> Optional[dict]:
        """获取变更控制详情"""
        change = db.query(ChangeControl).filter(ChangeControl.id == change_id).first()
        if not change:
            return None

        return {
            "id": change.id,
            "change_number": change.change_number,
            "title": change.title,
            "description": change.description,
            "change_type": change.change_type,
            "status": change.status.value if change.status else None,
            "impact": change.impact.value if change.impact else None,
            "impact_assessment": change.impact_assessment,
            "affected_documents": change.affected_documents,
            "affected_systems": change.affected_systems,
            "proposed_by": change.proposed_by,
            "reviewed_by": change.reviewed_by,
            "approved_by": change.approved_by,
            "proposed_date": change.proposed_date,
            "approval_date": change.approval_date,
            "implementation_date": change.implementation_date,
            "closure_date": change.closure_date,
            "implementation_plan": change.implementation_plan,
            "implementation_result": change.implementation_result,
            "capa_required": change.capa_required,
            "capa_id": change.capa_id,
            "notes": change.notes,
            "created_by": change.created_by,
            "created_at": change.created_at,
            "updated_at": change.updated_at,
        }

    def create_change(self, db: Session, data: dict, user_id: Optional[int] = None) -> ChangeControl:
        """创建变更控制"""
        change = ChangeControl(
            change_number=data["change_number"],
            title=data["title"],
            description=data.get("description"),
            change_type=data.get("change_type"),
            status=ChangeStatus(data["status"]) if data.get("status") else ChangeStatus.proposed,
            impact=ChangeImpact(data["impact"]) if data.get("impact") else ChangeImpact.medium,
            impact_assessment=data.get("impact_assessment"),
            affected_documents=data.get("affected_documents"),
            affected_systems=data.get("affected_systems"),
            proposed_by=data.get("proposed_by"),
            reviewed_by=data.get("reviewed_by"),
            approved_by=data.get("approved_by"),
            proposed_date=data.get("proposed_date"),
            approval_date=data.get("approval_date"),
            implementation_date=data.get("implementation_date"),
            closure_date=data.get("closure_date"),
            implementation_plan=data.get("implementation_plan"),
            implementation_result=data.get("implementation_result"),
            capa_required=data.get("capa_required", False),
            capa_id=data.get("capa_id"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(change)
        db.commit()
        db.refresh(change)
        logger.info(f"Change control created: id={change.id}, number={change.change_number}")
        return change

    def update_change(self, db: Session, change_id: int, data: dict, user_id: Optional[int] = None) -> Optional[ChangeControl]:
        """更新变更控制"""
        change = db.query(ChangeControl).filter(ChangeControl.id == change_id).first()
        if not change:
            return None

        updatable_fields = [
            "title", "description", "change_type",
            "impact_assessment", "affected_documents", "affected_systems",
            "proposed_by", "reviewed_by", "approved_by",
            "proposed_date", "approval_date", "implementation_date", "closure_date",
            "implementation_plan", "implementation_result",
            "capa_id", "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(change, field, data[field])

        if "status" in data:
            change.status = ChangeStatus(data["status"])
        if "impact" in data:
            change.impact = ChangeImpact(data["impact"])
        if "capa_required" in data:
            change.capa_required = data["capa_required"]

        db.commit()
        db.refresh(change)
        logger.info(f"Change control updated: id={change_id}")
        return change

    # ── OOS/OOT ──────────────────────────────────────────

    def list_oos(
        self,
        db: Session,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出OOS调查（分页）"""
        query = db.query(OOSInvestigation)

        if status:
            query = query.filter(OOSInvestigation.status == status)

        total = query.count()
        investigations = (
            query
            .order_by(OOSInvestigation.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for o in investigations:
            result.append({
                "id": o.id,
                "oos_number": o.oos_number,
                "title": o.title,
                "investigation_type": o.investigation_type,
                "product_name": o.product_name,
                "batch_number": o.batch_number,
                "test_name": o.test_name,
                "specification": o.specification,
                "result_value": o.result_value,
                "limit_value": o.limit_value,
                "unit": o.unit,
                "phase_i_findings": o.phase_i_findings,
                "phase_i_conclusion": o.phase_i_conclusion,
                "phase_ii_findings": o.phase_ii_findings,
                "phase_ii_conclusion": o.phase_ii_conclusion,
                "root_cause": o.root_cause,
                "is_confirmed_oos": o.is_confirmed_oos,
                "conclusion": o.conclusion,
                "capa_required": o.capa_required,
                "capa_id": o.capa_id,
                "status": o.status,
                "responsible_person": o.responsible_person,
                "due_date": o.due_date,
                "closure_date": o.closure_date,
                "notes": o.notes,
                "created_by": o.created_by,
                "created_at": o.created_at,
                "updated_at": o.updated_at,
            })
        return result, total

    def create_oos(self, db: Session, data: dict, user_id: Optional[int] = None) -> OOSInvestigation:
        """创建OOS调查"""
        oos = OOSInvestigation(
            oos_number=data["oos_number"],
            title=data["title"],
            investigation_type=data["investigation_type"],
            product_name=data.get("product_name"),
            batch_number=data.get("batch_number"),
            test_name=data.get("test_name"),
            specification=data.get("specification"),
            result_value=data.get("result_value"),
            limit_value=data.get("limit_value"),
            unit=data.get("unit"),
            phase_i_findings=data.get("phase_i_findings"),
            phase_i_conclusion=data.get("phase_i_conclusion"),
            phase_ii_findings=data.get("phase_ii_findings"),
            phase_ii_conclusion=data.get("phase_ii_conclusion"),
            root_cause=data.get("root_cause"),
            is_confirmed_oos=data.get("is_confirmed_oos"),
            conclusion=data.get("conclusion"),
            capa_required=data.get("capa_required", False),
            capa_id=data.get("capa_id"),
            status=data.get("status", "open"),
            responsible_person=data.get("responsible_person"),
            due_date=data.get("due_date"),
            closure_date=data.get("closure_date"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(oos)
        db.commit()
        db.refresh(oos)
        logger.info(f"OOS investigation created: id={oos.id}, number={oos.oos_number}")
        return oos

    def update_oos(self, db: Session, oos_id: int, data: dict, user_id: Optional[int] = None) -> Optional[OOSInvestigation]:
        """更新OOS调查"""
        oos = db.query(OOSInvestigation).filter(OOSInvestigation.id == oos_id).first()
        if not oos:
            return None

        updatable_fields = [
            "title", "investigation_type",
            "product_name", "batch_number", "test_name", "specification",
            "result_value", "limit_value", "unit",
            "phase_i_findings", "phase_i_conclusion",
            "phase_ii_findings", "phase_ii_conclusion",
            "root_cause", "conclusion",
            "capa_id", "responsible_person",
            "due_date", "closure_date", "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(oos, field, data[field])

        if "is_confirmed_oos" in data:
            oos.is_confirmed_oos = data["is_confirmed_oos"]
        if "capa_required" in data:
            oos.capa_required = data["capa_required"]
        if "status" in data:
            oos.status = data["status"]

        db.commit()
        db.refresh(oos)
        logger.info(f"OOS investigation updated: id={oos_id}")
        return oos

    # ── SOP ──────────────────────────────────────────

    def list_sops(
        self,
        db: Session,
        status: Optional[str] = None,
        category: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """列出SOP文档（分页）"""
        query = db.query(SOPDocument)

        if status:
            query = query.filter(SOPDocument.status == SOPStatus(status))
        if category:
            query = query.filter(SOPDocument.category == category)

        total = query.count()
        sops = (
            query
            .order_by(SOPDocument.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        result = []
        for s in sops:
            result.append({
                "id": s.id,
                "sop_number": s.sop_number,
                "title": s.title,
                "category": s.category,
                "version": s.version,
                "status": s.status.value if s.status else None,
                "content": s.content,
                "document_path": s.document_path,
                "author": s.author,
                "reviewer": s.reviewer,
                "approver": s.approver,
                "effective_date": s.effective_date,
                "review_date": s.review_date,
                "retirement_date": s.retirement_date,
                "training_required": s.training_required,
                "training_deadline_days": s.training_deadline_days,
                "notes": s.notes,
                "created_by": s.created_by,
                "created_at": s.created_at,
                "updated_at": s.updated_at,
            })
        return result, total

    def get_sop(self, db: Session, sop_id: int) -> Optional[dict]:
        """获取SOP文档详情"""
        sop = db.query(SOPDocument).filter(SOPDocument.id == sop_id).first()
        if not sop:
            return None

        return {
            "id": sop.id,
            "sop_number": sop.sop_number,
            "title": sop.title,
            "category": sop.category,
            "version": sop.version,
            "status": sop.status.value if sop.status else None,
            "content": sop.content,
            "document_path": sop.document_path,
            "author": sop.author,
            "reviewer": sop.reviewer,
            "approver": sop.approver,
            "effective_date": sop.effective_date,
            "review_date": sop.review_date,
            "retirement_date": sop.retirement_date,
            "training_required": sop.training_required,
            "training_deadline_days": sop.training_deadline_days,
            "notes": sop.notes,
            "created_by": sop.created_by,
            "created_at": sop.created_at,
            "updated_at": sop.updated_at,
        }

    def create_sop(self, db: Session, data: dict, user_id: Optional[int] = None) -> SOPDocument:
        """创建SOP文档"""
        sop = SOPDocument(
            sop_number=data["sop_number"],
            title=data["title"],
            category=data.get("category"),
            version=data.get("version", "1.0"),
            status=SOPStatus(data["status"]) if data.get("status") else SOPStatus.draft,
            content=data.get("content"),
            document_path=data.get("document_path"),
            author=data.get("author"),
            reviewer=data.get("reviewer"),
            approver=data.get("approver"),
            effective_date=data.get("effective_date"),
            review_date=data.get("review_date"),
            retirement_date=data.get("retirement_date"),
            training_required=data.get("training_required", True),
            training_deadline_days=data.get("training_deadline_days"),
            notes=data.get("notes"),
            created_by=user_id,
        )
        db.add(sop)
        db.commit()
        db.refresh(sop)
        logger.info(f"SOP document created: id={sop.id}, number={sop.sop_number}")
        return sop

    def update_sop(self, db: Session, sop_id: int, data: dict, user_id: Optional[int] = None) -> Optional[SOPDocument]:
        """更新SOP文档"""
        sop = db.query(SOPDocument).filter(SOPDocument.id == sop_id).first()
        if not sop:
            return None

        updatable_fields = [
            "title", "category", "version",
            "content", "document_path",
            "author", "reviewer", "approver",
            "effective_date", "review_date", "retirement_date",
            "training_deadline_days", "notes",
        ]
        for field in updatable_fields:
            if field in data:
                setattr(sop, field, data[field])

        if "status" in data:
            sop.status = SOPStatus(data["status"])
        if "training_required" in data:
            sop.training_required = data["training_required"]

        db.commit()
        db.refresh(sop)
        logger.info(f"SOP document updated: id={sop_id}")
        return sop

    # ── 仪表盘 ──────────────────────────────────────────

    def get_dashboard(self, db: Session) -> dict:
        """QMS仪表盘聚合统计"""
        # 1. 未关闭CAPA
        open_capas = (
            db.query(sa_func.count(CAPA.id))
            .filter(CAPA.status.in_([CAPAStatus.open, CAPAStatus.in_progress]))
            .scalar()
        ) or 0

        # 2. 未关闭偏差
        open_deviations = (
            db.query(sa_func.count(Deviation.id))
            .filter(Deviation.status.in_([
                DeviationStatus.open,
                DeviationStatus.under_investigation,
            ]))
            .scalar()
        ) or 0

        # 3. 未关闭变更
        open_changes = (
            db.query(sa_func.count(ChangeControl.id))
            .filter(ChangeControl.status.in_([
                ChangeStatus.proposed,
                ChangeStatus.under_review,
                ChangeStatus.approved,
            ]))
            .scalar()
        ) or 0

        # 4. 未关闭OOS
        open_oos = (
            db.query(sa_func.count(OOSInvestigation.id))
            .filter(OOSInvestigation.status.in_(["open", "in_progress"]))
            .scalar()
        ) or 0

        # 5. CAPA关闭率
        total_capas = db.query(sa_func.count(CAPA.id)).scalar() or 0
        closed_capas = (
            db.query(sa_func.count(CAPA.id))
            .filter(CAPA.status == CAPAStatus.closed)
            .scalar()
        ) or 0
        capa_closure_rate = round(closed_capas / total_capas * 100, 1) if total_capas > 0 else 0.0

        # 6. 偏差趋势（按月统计）
        deviation_trend = []
        deviation_by_month = (
            db.query(
                sa_func.DATE_FORMAT(Deviation.created_at, "%Y-%m-01").label("month"),
                sa_func.count(Deviation.id),
            )
            .filter(Deviation.created_at.isnot(None))
            .group_by("month")
            .order_by("month")
            .all()
        )
        for month, count in deviation_by_month:
            if month:
                deviation_trend.append({
                    "month": month,
                    "count": count,
                })

        # 7. 质量指标
        metrics = (
            db.query(QualityMetric)
            .order_by(QualityMetric.created_at.desc())
            .limit(20)
            .all()
        )
        quality_metrics = [
            {
                "id": m.id,
                "metric_name": m.metric_name,
                "category": m.category,
                "period": m.period,
                "target_value": m.target_value,
                "actual_value": m.actual_value,
                "unit": m.unit,
                "trend": m.trend,
                "notes": m.notes,
                "created_at": m.created_at,
            }
            for m in metrics
        ]

        return {
            "open_capas": open_capas,
            "open_deviations": open_deviations,
            "open_changes": open_changes,
            "open_oos": open_oos,
            "capa_closure_rate": capa_closure_rate,
            "deviation_trend": deviation_trend,
            "quality_metrics": quality_metrics,
        }


qms_service = QMSService()
