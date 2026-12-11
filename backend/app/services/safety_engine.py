"""
安全性监测计算引擎
实现需求文档 2.1.1.2: 安全性监测全部功能
- 受试者级别 AE 列表与跟踪
- AE→SAE 升级时间线
- 人群级别安全性统计（TEAE/TRAE/SAE 发生率按 arm group）
- AE 图谱（SOC+PT 分布、Top20 PT）
- AE 趋势分析（环比预警）
- 中心/分组对比森林图数据（含 95% CI）
"""

import math
import statistics
from collections import defaultdict
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import func as sa_func

from app.models.monitoring import (
    Study, Subject, Visit, AdverseEvent, AEGrade, AERelationship
)
from app.services.site_utils import site_display


def _compute_confidence_interval(rate: float, n: int, confidence: float = 0.95) -> tuple[float, float]:
    from app.services.clinical_statistics import wilson
    return tuple(wilson(rate, n, confidence))


def _detect_site_anomaly(site_rate: float, overall_rate: float, overall_std: float) -> dict:
    if overall_std <= 0:
        return {"is_anomaly": False, "reason": "std_zero", "z_score": 0.0}

    z_score = abs(site_rate - overall_rate) / overall_std

    if z_score > 3.0:
        return {"is_anomaly": True, "reason": "critical", "z_score": round(z_score, 2)}
    if z_score > 2.0:
        return {"is_anomaly": True, "reason": "warning", "z_score": round(z_score, 2)}

    return {"is_anomaly": False, "reason": "normal", "z_score": round(z_score, 2)}


class SafetyEngine:

    def get_subject_ae_list(
        self,
        db: Session,
        subject_id: int,
        soc: Optional[str] = None,
        grade: Optional[int] = None,
        serious: Optional[bool] = None,
    ) -> list[dict]:
        subject = db.query(Subject).filter(Subject.id == subject_id).first()
        if not subject:
            return []

        query = db.query(AdverseEvent).filter(AdverseEvent.subject_id == subject_id)

        if soc:
            query = query.filter(AdverseEvent.meddra_soc.ilike(f"%{soc}%"))

        if grade is not None:
            grade_enum = AEGrade(grade)
            query = query.filter(AdverseEvent.severity_grade == grade_enum)

        if serious is not None:
            query = query.filter(AdverseEvent.is_sae == serious)

        aes = query.order_by(AdverseEvent.onset_date.desc()).all()

        results = []
        for ae in aes:
            results.append({
                "id": ae.id,
                "subject_id": ae.subject_id,
                "subject_number": subject.subject_number,
                "arm_group": subject.arm_group,
                "ae_name": ae.ae_name,
                "meddra_soc": ae.meddra_soc,
                "meddra_pt": ae.meddra_pt,
                "original_description": ae.ae_name,
                "onset_date": ae.onset_date,
                "end_date": ae.end_date,
                "severity_grade": ae.severity_grade.value if ae.severity_grade else None,
                "is_sae": ae.is_sae,
                "is_aesi": ae.is_aesi,
                "relationship": ae.relationship.value if ae.relationship else None,
                "action_taken": ae.action_taken,
                "outcome": ae.outcome,
            })

        return results

    def get_subject_aes_tracking(self, db: Session, subject_id: int) -> dict:
        subject = db.query(Subject).filter(Subject.id == subject_id).first()
        if not subject:
            return {}

        aes = db.query(AdverseEvent).filter(
            AdverseEvent.subject_id == subject_id
        ).order_by(AdverseEvent.onset_date).all()

        if not aes:
            return {
                "subject_id": subject_id,
                "subject_number": subject.subject_number,
                "arm_group": subject.arm_group,
                "ae_count": 0,
                "sae_count": 0,
                "aesi_count": 0,
                "ongoing_aes": [],
                "resolved_aes": [],
                "grade_distribution": {},
                "soc_distribution": {},
                "aes_list": [],
            }

        ongoing = []
        resolved = []
        grade_dist = defaultdict(int)
        soc_dist = defaultdict(int)
        aes_list = []

        for ae in aes:
            ae_dict = {
                "id": ae.id,
                "ae_name": ae.ae_name,
                "meddra_soc": ae.meddra_soc,
                "meddra_pt": ae.meddra_pt,
                "onset_date": ae.onset_date,
                "end_date": ae.end_date,
                "severity_grade": ae.severity_grade.value if ae.severity_grade else None,
                "is_sae": ae.is_sae,
                "is_aesi": ae.is_aesi,
                "relationship": ae.relationship.value if ae.relationship else None,
                "action_taken": ae.action_taken,
                "outcome": ae.outcome,
                "status": "resolved" if ae.end_date else "ongoing",
            }
            aes_list.append(ae_dict)

            if ae.end_date:
                resolved.append(ae_dict)
            else:
                ongoing.append(ae_dict)

            if ae.severity_grade:
                grade_key = f"Grade {ae.severity_grade.value}"
                grade_dist[grade_key] += 1

            if ae.meddra_soc:
                soc_dist[ae.meddra_soc] += 1

        return {
            "subject_id": subject_id,
            "subject_number": subject.subject_number,
            "arm_group": subject.arm_group,
            "ae_count": len(aes),
            "sae_count": sum(1 for ae in aes if ae.is_sae),
            "aesi_count": sum(1 for ae in aes if ae.is_aesi),
            "ongoing_count": len(ongoing),
            "resolved_count": len(resolved),
            "ongoing_aes": ongoing,
            "resolved_aes": resolved,
            "grade_distribution": dict(grade_dist),
            "soc_distribution": dict(soc_dist),
            "aes_list": aes_list,
        }

    def _upgrade_pair(self, db: Session, sae: AdverseEvent, subject: Subject) -> dict:
        parent = None
        if sae.parent_ae_id:
            parent = db.query(AdverseEvent).filter(AdverseEvent.id == sae.parent_ae_id).first()
        if parent is None:
            pt = (sae.meddra_pt or sae.ae_name or "").strip()
            candidates = (
                db.query(AdverseEvent)
                .filter(
                    AdverseEvent.subject_id == sae.subject_id,
                    AdverseEvent.id != sae.id,
                    AdverseEvent.is_sae == False,
                )
                .all()
            )
            for c in candidates:
                same = (c.meddra_pt or c.ae_name or "").strip() == pt
                earlier = True
                if c.onset_date and sae.onset_date:
                    earlier = c.onset_date <= sae.onset_date
                if same and earlier:
                    parent = c
                    break
        days = None
        if parent and parent.onset_date and sae.onset_date:
            days = (sae.onset_date - parent.onset_date).days
        summary = (
            f"{parent.onset_date.date() if parent and parent.onset_date else '?'} 首次 AE"
            f" → {sae.onset_date.date() if sae.onset_date else '?'} SAE"
            + (f"（间隔 {days} 天）" if days is not None else "")
        )
        return {
            "subject_id": subject.id,
            "subject_number": subject.subject_number,
            "arm_group": subject.arm_group,
            "ae_name": sae.ae_name,
            "meddra_pt": sae.meddra_pt,
            "parent_ae_id": parent.id if parent else None,
            "parent_onset": parent.onset_date if parent else None,
            "parent_grade": parent.severity_grade.value if parent and parent.severity_grade else None,
            "sae_id": sae.id,
            "onset_date": sae.onset_date,
            "end_date": sae.end_date,
            "severity_grade": sae.severity_grade.value if sae.severity_grade else None,
            "is_sae": True,
            "is_aesi": sae.is_aesi,
            "relationship": sae.relationship.value if sae.relationship else None,
            "action_taken": sae.action_taken,
            "outcome": sae.outcome,
            "upgrade_event": "AE_to_SAE",
            "duration_days": days,
            "timeline_summary": summary,
        }

    def get_ae_sae_upgrade_timeline(self, db: Session, subject_id: int) -> list[dict]:
        subject = db.query(Subject).filter(Subject.id == subject_id).first()
        if not subject:
            return []
        saes = db.query(AdverseEvent).filter(
            AdverseEvent.subject_id == subject_id,
            AdverseEvent.is_sae == True,
        ).order_by(AdverseEvent.onset_date).all()
        return [self._upgrade_pair(db, ae, subject) for ae in saes]

    def get_study_ae_sae_upgrades(self, db: Session, study_id: int) -> list[dict]:
        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
        out = []
        seen = set()
        for subj in subjects:
            for row in self.get_ae_sae_upgrade_timeline(db, subj.id):
                if not row.get("parent_ae_id"):
                    continue
                key = row.get("sae_id")
                if key in seen:
                    continue
                seen.add(key)
                out.append(row)
        return out

    def compute_population_safety(self, db: Session, study_id: int) -> dict:
        from app.services.clinical_statistics import safety_analysis
        return safety_analysis(db, study_id)[0]

    def compute_ae_spectrum(self, db: Session, study_id: int) -> dict:
        from app.services.clinical_statistics import safety_analysis
        x = safety_analysis(db, study_id)[0]
        n = x["exposed_subjects"]
        return {"study_id": study_id, "total_subjects": n, "spectrum": [{**r, "subjects": r["subject_count"], "rate": round(r["subject_count"]/n*100, 1) if n else None} for r in x["pt_top20"]], "pt_top20": x["pt_top20"], "denominator_note": x["denominator_note"]}

    def compute_ae_trend(self, db: Session, study_id: int, period: str = "month") -> dict:
        from app.services.clinical_statistics import safety_trend
        return safety_trend(db, study_id, period)

    def compute_site_ae_compare(self, db: Session, study_id: int) -> dict:
        from app.services.clinical_statistics import site_comparison
        return site_comparison(db, study_id)


safety_engine = SafetyEngine()
