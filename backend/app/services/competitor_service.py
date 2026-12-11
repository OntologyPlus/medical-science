import logging
from typing import Optional
from datetime import datetime, timedelta
from collections import defaultdict

from sqlalchemy.orm import Session
from sqlalchemy import func as sa_func, or_

from app.models.competitor import (
    Drug, ClinicalTrial, Milestone, RegulatoryInfo,
    DrugPhase, TrialStatus, MilestoneEventType, Region, Agency,
    RegulatoryActionType,
)
from app.services.crawler.clinicaltrials_gov import clinicaltrials_crawler
from app.services.crawler.regulatory import regulatory_crawler

logger = logging.getLogger(__name__)


class CompetitorService:
    """竞品情报服务"""

    # ──────────────────── Drug CRUD ────────────────────

    def add_drug(self, db: Session, data: dict) -> Drug:
        """新增药物"""
        phase = DrugPhase(data["phase"]) if data.get("phase") else None
        drug = Drug(
            name=data["name"],
            name_en=data.get("name_en"),
            target=data.get("target"),
            manufacturer=data.get("manufacturer"),
            phase=phase,
            indications=data.get("indications"),
            approval_dates=data.get("approval_dates"),
            description=data.get("description"),
        )
        db.add(drug)
        db.commit()
        db.refresh(drug)
        logger.info(f"Drug created: id={drug.id}, name={drug.name}")
        return drug

    def update_drug(self, db: Session, drug_id: int, data: dict) -> Optional[Drug]:
        """更新药物"""
        drug = db.query(Drug).filter(Drug.id == drug_id).first()
        if not drug:
            return None
        for key, value in data.items():
            if hasattr(drug, key) and value is not None:
                setattr(drug, key, value)
        db.commit()
        db.refresh(drug)
        return drug

    def delete_drug(self, db: Session, drug_id: int):
        """删除药物（及其关联数据）"""
        from app.models.competitor import ClinicalTrial, Milestone, RegulatoryInfo
        drug = db.query(Drug).filter(Drug.id == drug_id).first()
        if not drug:
            return
        db.query(ClinicalTrial).filter(ClinicalTrial.drug_id == drug_id).delete()
        db.query(Milestone).filter(Milestone.drug_id == drug_id).delete()
        db.query(RegulatoryInfo).filter(RegulatoryInfo.drug_id == drug_id).delete()
        db.delete(drug)
        db.commit()

    def list_drugs(
        self,
        db: Session,
        target: Optional[str] = None,
        phase: Optional[str] = None,
        disease_area: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Drug], int]:
        """药物列表（带筛选）"""
        query = db.query(Drug)

        if target:
            query = query.filter(Drug.target.ilike(f"%{target}%"))
        if phase:
            query = query.filter(Drug.phase == DrugPhase(phase))
        if disease_area:
            # disease_area 映射到 indications JSON 字段
            query = query.filter(
                Drug.indications.cast(sa_func.JSON).as_string().ilike(f"%{disease_area}%")
            )

        total = query.count()
        drugs = (
            query
            .order_by(Drug.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return drugs, total

    def get_drug_detail(self, db: Session, drug_id: int) -> Optional[dict]:
        """药物详情（含试验数、里程碑数）"""
        drug = db.query(Drug).filter(Drug.id == drug_id).first()
        if not drug:
            return None

        trial_count = db.query(sa_func.count(ClinicalTrial.id)).filter(
            ClinicalTrial.drug_id == drug_id
        ).scalar() or 0

        milestone_count = db.query(sa_func.count(Milestone.id)).filter(
            Milestone.drug_id == drug_id
        ).scalar() or 0

        return {
            "id": drug.id,
            "name": drug.name,
            "name_en": drug.name_en,
            "target": drug.target,
            "manufacturer": drug.manufacturer,
            "phase": drug.phase.value if drug.phase else None,
            "indications": drug.indications,
            "approval_dates": drug.approval_dates,
            "description": drug.description,
            "trial_count": trial_count,
            "milestone_count": milestone_count,
            "created_at": drug.created_at,
            "updated_at": drug.updated_at,
        }

    # ──────────────────── Trial CRUD ────────────────────

    def add_trial(self, db: Session, data: dict) -> ClinicalTrial:
        """新增临床试验"""
        phase = DrugPhase(data["phase"]) if data.get("phase") else None
        status = TrialStatus(data["status"]) if data.get("status") else None
        start_date = self._parse_date(data.get("start_date"))

        trial = ClinicalTrial(
            drug_id=data["drug_id"],
            nct_number=data.get("nct_number"),
            title=data["title"],
            phase=phase,
            design=data.get("design"),
            enrollment_count=data.get("enrollment_count"),
            primary_endpoints=data.get("primary_endpoints"),
            secondary_endpoints=data.get("secondary_endpoints"),
            inclusion_criteria=data.get("inclusion_criteria"),
            exclusion_criteria=data.get("exclusion_criteria"),
            start_date=start_date,
            status=status,
        )
        db.add(trial)
        db.commit()
        db.refresh(trial)
        logger.info(f"Trial created: id={trial.id}, nct={trial.nct_number}")
        return trial

    def list_trials(
        self,
        db: Session,
        drug_id: Optional[int] = None,
        phase: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[ClinicalTrial]:
        """试验列表"""
        query = db.query(ClinicalTrial)

        if drug_id is not None:
            query = query.filter(ClinicalTrial.drug_id == drug_id)
        if phase:
            query = query.filter(ClinicalTrial.phase == DrugPhase(phase))
        if status:
            query = query.filter(ClinicalTrial.status == TrialStatus(status))

        return query.order_by(ClinicalTrial.start_date.desc()).all()

    def get_trial_detail(self, db: Session, trial_id: int) -> Optional[dict]:
        """试验详情"""
        trial = db.query(ClinicalTrial).filter(ClinicalTrial.id == trial_id).first()
        if not trial:
            return None

        return {
            "id": trial.id,
            "drug_id": trial.drug_id,
            "nct_number": trial.nct_number,
            "title": trial.title,
            "phase": trial.phase.value if trial.phase else None,
            "design": trial.design,
            "enrollment_count": trial.enrollment_count,
            "primary_endpoints": trial.primary_endpoints,
            "secondary_endpoints": trial.secondary_endpoints,
            "inclusion_criteria": trial.inclusion_criteria,
            "exclusion_criteria": trial.exclusion_criteria,
            "start_date": trial.start_date,
            "completion_date": trial.completion_date,
            "status": trial.status.value if trial.status else None,
            "results_available": trial.results_available,
            "created_at": trial.created_at,
            "updated_at": trial.updated_at,
        }

    # ──────────────────── Milestone ────────────────────

    def add_milestone(
        self,
        db: Session,
        drug_id: int,
        event_type: str,
        event_date: Optional[str],
        description: Optional[str],
        region: Optional[str],
    ) -> Milestone:
        """新增里程碑事件"""
        milestone = Milestone(
            drug_id=drug_id,
            event_type=MilestoneEventType(event_type),
            event_date=self._parse_date(event_date),
            description=description,
            region=Region(region) if region else None,
        )
        db.add(milestone)
        db.commit()
        db.refresh(milestone)
        logger.info(f"Milestone created: id={milestone.id}, drug={drug_id}, type={event_type}")
        return milestone

    def get_milestones(self, db: Session, drug_id: int) -> list[Milestone]:
        """获取药物开发时间线"""
        return (
            db.query(Milestone)
            .filter(Milestone.drug_id == drug_id)
            .order_by(Milestone.event_date.desc())
            .all()
        )

    # ──────────────────── Regulatory Info ────────────────────

    def add_regulatory_info(
        self,
        db: Session,
        drug_id: int,
        agency: str,
        action_type: str,
        action_date: Optional[str],
        description: Optional[str],
    ) -> RegulatoryInfo:
        """新增监管信息"""
        reg_info = RegulatoryInfo(
            drug_id=drug_id,
            agency=Agency(agency),
            action_type=RegulatoryActionType(action_type),
            action_date=self._parse_date(action_date),
            description=description,
        )
        db.add(reg_info)
        db.commit()
        db.refresh(reg_info)
        logger.info(f"Regulatory info created: id={reg_info.id}, drug={drug_id}")
        return reg_info

    def get_regulatory_info(self, db: Session, drug_id: int) -> list[RegulatoryInfo]:
        """获取药物监管信息"""
        return (
            db.query(RegulatoryInfo)
            .filter(RegulatoryInfo.drug_id == drug_id)
            .order_by(RegulatoryInfo.action_date.desc())
            .all()
        )

    # ──────────────────── Analysis ────────────────────

    def get_target_drug_map(self, db: Session, target: str) -> list[dict]:
        """靶点药物地图：获取某个靶点的所有药物"""
        drugs = db.query(Drug).filter(
            Drug.target.ilike(f"%{target}%")
        ).order_by(Drug.phase, Drug.name).all()

        result = []
        for drug in drugs:
            trials = db.query(ClinicalTrial).filter(
                ClinicalTrial.drug_id == drug.id
            ).all()

            milestones = db.query(Milestone).filter(
                Milestone.drug_id == drug.id
            ).order_by(Milestone.event_date.desc()).all()

            result.append({
                "id": drug.id,
                "name": drug.name,
                "name_en": drug.name_en,
                "manufacturer": drug.manufacturer,
                "phase": drug.phase.value if drug.phase else None,
                "indications": drug.indications,
                "trial_count": len(trials),
                "latest_milestone": {
                    "event_type": milestones[0].event_type.value if milestones else None,
                    "event_date": milestones[0].event_date if milestones else None,
                    "description": milestones[0].description if milestones else None,
                } if milestones else None,
            })
        return result

    def get_competitive_analysis(self, db: Session, target: str) -> dict:
        """靶点竞争格局分析"""
        drugs = db.query(Drug).filter(
            Drug.target.ilike(f"%{target}%")
        ).all()

        phase_distribution = defaultdict(int)
        drug_details = []

        for drug in drugs:
            phase_val = drug.phase.value if drug.phase else "unknown"
            phase_distribution[phase_val] += 1

            # 获取关键结果（最近的里程碑或试验结果）
            trial = (
                db.query(ClinicalTrial)
                .filter(ClinicalTrial.drug_id == drug.id)
                .filter(ClinicalTrial.results_available == True)
                .order_by(ClinicalTrial.completion_date.desc())
                .first()
            )

            key_results = None
            if trial:
                key_results = {
                    "trial_title": trial.title,
                    "phase": trial.phase.value if trial.phase else None,
                    "enrollment": trial.enrollment_count,
                    "endpoints": trial.primary_endpoints,
                }

            drug_details.append({
                "name": drug.name,
                "phase": phase_val,
                "manufacturer": drug.manufacturer,
                "key_results": key_results,
            })

        return {
            "target": target,
            "drugs": drug_details,
            "drug_count": len(drugs),
            "phase_distribution": dict(phase_distribution),
        }

    def generate_monthly_report(
        self,
        db: Session,
        disease_area: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> dict:
        """生成月度竞品报告"""
        # 默认报告最近一个月
        if not date_from:
            date_from = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        if not date_to:
            date_to = datetime.now().strftime("%Y-%m-%d")

        from_dt = self._parse_date(date_from) or datetime.now() - timedelta(days=30)
        to_dt = self._parse_date(date_to) or datetime.now()

        # 1. 新试验
        new_trials = (
            db.query(ClinicalTrial)
            .filter(ClinicalTrial.created_at >= from_dt)
            .filter(ClinicalTrial.created_at <= to_dt)
            .all()
        )

        # 2. 阶段变化（通过里程碑追踪）
        phase_changes = (
            db.query(Milestone)
            .filter(Milestone.event_date >= from_dt)
            .filter(Milestone.event_date <= to_dt)
            .filter(
                Milestone.event_type.in_([
                    MilestoneEventType.ind,
                    MilestoneEventType.nda,
                    MilestoneEventType.phase_start,
                    MilestoneEventType.approval,
                ])
            )
            .all()
        )

        # 3. 监管更新
        regulatory_updates = (
            db.query(RegulatoryInfo)
            .filter(RegulatoryInfo.action_date >= from_dt)
            .filter(RegulatoryInfo.action_date <= to_dt)
            .all()
        )

        # 4. 关键事件汇总
        all_drugs = db.query(Drug).all()
        if disease_area:
            needle = disease_area.lower()
            all_drugs = [
                d for d in all_drugs
                if needle in (d.name or "").lower()
                or needle in (d.target or "").lower()
                or needle in str(d.indications or "").lower()
            ]
        key_events = []
        for drug in all_drugs:
            ms = (
                db.query(Milestone)
                .filter(Milestone.drug_id == drug.id)
                .filter(Milestone.event_date >= from_dt)
                .filter(Milestone.event_date <= to_dt)
                .order_by(Milestone.event_date.desc())
                .all()
            )
            for m in ms:
                key_events.append({
                    "drug_name": drug.name,
                    "event_type": m.event_type.value,
                    "event_date": m.event_date,
                    "description": m.description,
                    "region": m.region.value if m.region else None,
                })

        period = f"{date_from} to {date_to}"

        return {
            "period": period,
            "new_trials": [
                {
                    "id": t.id,
                    "nct_number": t.nct_number,
                    "title": t.title,
                    "drug_id": t.drug_id,
                    "phase": t.phase.value if t.phase else None,
                    "status": t.status.value if t.status else None,
                }
                for t in new_trials
            ],
            "phase_changes": [
                {
                    "drug_id": pc.drug_id,
                    "event_type": pc.event_type.value,
                    "event_date": pc.event_date,
                    "description": pc.description,
                }
                for pc in phase_changes
            ],
            "regulatory_updates": [
                {
                    "drug_id": ru.drug_id,
                    "agency": ru.agency.value,
                    "action_type": ru.action_type.value,
                    "action_date": ru.action_date,
                    "description": ru.description,
                }
                for ru in regulatory_updates
            ],
            "key_events": key_events,
        }

    # ──────────────────── Sync from ClinicalTrials.gov ────────────────────

    def sync_from_ctgov(self, db: Session, nct_id: str, drug_id: Optional[int] = None) -> dict:
        """从 ClinicalTrials.gov 同步试验数据"""
        trial_data = clinicaltrials_crawler.get_trial_detail(nct_id)
        if not trial_data:
            return {"message": f"未在 ClinicalTrials.gov 找到 {nct_id}", "synced_count": 0}

        existing = db.query(ClinicalTrial).filter(
            ClinicalTrial.nct_number == nct_id
        ).first()

        phase_val = None
        if trial_data.get("phase"):
            try:
                phase_val = DrugPhase(trial_data["phase"])
            except ValueError:
                pass

        status_val = None
        if trial_data.get("status"):
            try:
                status_val = TrialStatus(trial_data["status"])
            except ValueError:
                pass

        if existing:
            from app.services.governance_hooks import safe_detect_conflict

            incoming = {
                "title": trial_data.get("title"),
                "enrollment_count": trial_data.get("enrollment_count"),
                "status": status_val.value if status_val else None,
                "start_date": trial_data.get("start_date"),
                "completion_date": trial_data.get("completion_date"),
            }
            current = {
                "title": existing.title,
                "enrollment_count": existing.enrollment_count,
                "status": existing.status.value if existing.status else None,
                "start_date": existing.start_date,
                "completion_date": existing.completion_date,
            }
            conflicts = []
            for field, new_val in incoming.items():
                if new_val in (None, ""):
                    continue
                old_val = current.get(field)
                if old_val in (None, ""):
                    continue
                hit = safe_detect_conflict(
                    db,
                    entity_type="clinical_trial",
                    entity_key=nct_id,
                    field_name=field,
                    source_a="manual",
                    value_a=old_val,
                    recorded_at_a=existing.updated_at,
                    source_b="ctgov",
                    value_b=new_val,
                )
                if hit:
                    conflicts.append(hit)
                    if hit.get("resolved_source") == "manual":
                        incoming[field] = None

            if incoming.get("title"):
                existing.title = incoming["title"]
            existing.phase = phase_val or existing.phase
            existing.design = trial_data.get("design", existing.design)
            if incoming.get("enrollment_count") is not None:
                existing.enrollment_count = incoming["enrollment_count"]
            existing.primary_endpoints = trial_data.get("primary_endpoints", existing.primary_endpoints)
            existing.secondary_endpoints = trial_data.get("secondary_endpoints", existing.secondary_endpoints)
            if incoming.get("status") and status_val:
                existing.status = status_val
            if incoming.get("start_date"):
                existing.start_date = incoming["start_date"]
            if incoming.get("completion_date"):
                existing.completion_date = incoming["completion_date"]
            existing.results_available = trial_data.get("results_available", existing.results_available)
            db.commit()
            db.refresh(existing)
            logger.info(f"Trial updated: {nct_id}")
            return {
                "message": f"Trial {nct_id} updated",
                "synced_count": 1,
                "conflicts": len(conflicts),
            }
        else:
            target_drug_id = drug_id
            if not target_drug_id:
                first_drug = db.query(Drug).order_by(Drug.id.asc()).first()
                target_drug_id = first_drug.id if first_drug else None
            if not target_drug_id:
                return {
                    "message": f"无法导入 {nct_id}：请先创建药物，或在同步时传入 drug_id",
                    "synced_count": 0,
                }
            trial = ClinicalTrial(
                drug_id=target_drug_id,
                nct_number=nct_id,
                title=trial_data.get("title", ""),
                phase=phase_val,
                design=trial_data.get("design"),
                enrollment_count=trial_data.get("enrollment_count"),
                primary_endpoints=trial_data.get("primary_endpoints"),
                secondary_endpoints=trial_data.get("secondary_endpoints"),
                start_date=trial_data.get("start_date"),
                completion_date=trial_data.get("completion_date"),
                status=status_val,
                results_available=trial_data.get("results_available", False),
            )
            db.add(trial)
            db.commit()
            db.refresh(trial)
            logger.info(f"Trial synced from CT.gov: {nct_id}")
            return {"message": f"Trial {nct_id} synced", "synced_count": 1}

    def batch_sync_trials(
        self,
        db: Session,
        drug_ids: Optional[list[int]] = None,
        condition: Optional[str] = None,
        nct_ids: Optional[list[str]] = None,
    ) -> dict:
        """批量同步多个试验"""
        synced = 0
        errors = []

        # 如果提供了 drug_ids，查找关联的试验 NCT 编号
        nct_ids = set(nct_ids or [])
        if drug_ids:
            trials = db.query(ClinicalTrial).filter(
                ClinicalTrial.drug_id.in_(drug_ids),
                ClinicalTrial.nct_number.isnot(None),
            ).all()
            nct_ids = {t.nct_number for t in trials if t.nct_number}

        # 如果提供了 condition，从 CT.gov 搜索
        if condition:
            search_results = clinicaltrials_crawler.search_trials(
                condition=condition, limit=50
            )
            nct_ids.update(
                r["nct_id"] for r in search_results if r.get("nct_id")
            )

        if not nct_ids:
            return {
                "message": "No trials to sync. Provide drug_ids or condition.",
                "synced_count": 0,
                "errors": errors,
            }

        for nct_id in nct_ids:
            try:
                link_drug = drug_ids[0] if drug_ids else None
                result = self.sync_from_ctgov(db, nct_id, drug_id=link_drug)
                synced += result.get("synced_count", 0)
            except Exception as e:
                errors.append(f"Failed to sync {nct_id}: {str(e)}")
                logger.error(f"Batch sync error for {nct_id}: {e}")

        return {
            "message": f"Batch sync completed. {synced} trials synced.",
            "synced_count": synced,
            "errors": errors,
        }

    # ──────────────────── Helpers ────────────────────

    @staticmethod
    def _parse_date(date_str: Optional[str]) -> Optional[datetime]:
        """解析日期字符串为 datetime"""
        if not date_str:
            return None
        if isinstance(date_str, datetime):
            return date_str
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m", "%Y"):
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        return None


competitor_service = CompetitorService()
