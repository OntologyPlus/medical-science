import logging
from datetime import datetime, date
from typing import Optional
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import func as sa_func

from app.models.monitoring import (
    Study, Subject, Visit, VisitStatus, LabTest, AdverseEvent,
    ConcomitantMedication, BlindStatus,
)
from app.models.pharmacovigilance import DrugExposure
from app.services.site_utils import site_display

logger = logging.getLogger(__name__)


# 方案禁止合并用药清单（可配置）
PROHIBITED_CM_LIST = [
    "Warfarin",
    "Methotrexate",
    "Cyclosporine",
    "Tacrolimus",
    "Rifampin",
    "Rifampicin",
    "Phenytoin",
    "Carbamazepine",
    "Ketoconazole",
    "Itraconazole",
    "Erythromycin",
    "Clarithromycin",
    "St. John's Wort",
    "Grapefruit",
    "Amiodarone",
    "Digoxin",
    "Lithium",
    "Clopidogrel",
]

# 与种子/导入访视对齐：用可匹配的检验名称关键词（中英文）
VISIT_ASSESSMENT_PLAN = {
    "V1": ["ALT", "AST"],
    "V2": ["ALT", "AST"],
    "V3": ["ALT", "AST"],
    "V4": ["ALT"],
    "V5": ["ALT"],
    "V6": ["ALT"],
}

VISIT_NAME_TO_LABEL = (
    ("筛选", "V1"),
    ("基线", "V2"),
    ("第4周", "V3"),
    ("week 4", "V3"),
    ("第8周", "V4"),
    ("week 8", "V4"),
    ("第12周", "V5"),
    ("第16周", "V6"),
    ("第24周", "V7"),
    ("随访", "V8"),
)

LAB_NAME_ALIASES = {
    "alt": ["alt", "alat", "谷丙"],
    "ast": ["ast", "asat", "谷草"],
    "wbc": ["wbc", "白细胞", "white blood"],
}

# 访视超窗阈值（天）


class PDType:
    ELIGIBILITY = "eligibility"
    VISIT_WINDOW = "visit_window"
    PROHIBITED_CM = "prohibited_cm"
    MISSING_ASSESSMENT = "missing_assessment"
    DOSE_DEVIATION = "dose_deviation"
    RANDOMIZATION_VIOLATION = "randomization_violation"


ALL_PD_TYPES = [
    PDType.ELIGIBILITY,
    PDType.VISIT_WINDOW,
    PDType.PROHIBITED_CM,
    PDType.MISSING_ASSESSMENT,
    PDType.DOSE_DEVIATION,
    PDType.RANDOMIZATION_VIOLATION,
]


def _make_pd_record(
    subject_id: int,
    study_id: int,
    pd_type: str,
    description: str,
    visit_name: Optional[str] = None,
    planned_date: Optional[datetime] = None,
    actual_date: Optional[datetime] = None,
    window_days: Optional[int] = None,
) -> dict:
    """创建标准化的 PD 记录字典"""
    return {
        "subject_id": subject_id,
        "study_id": study_id,
        "pd_type": pd_type,
        "pd_description": description,
        "visit_name": visit_name,
        "planned_date": planned_date,
        "actual_date": actual_date,
        "window_days": window_days,
        "identified_at": datetime.now(),
    }


class PDService:
    """Protocol Deviation (方案偏离) 分析服务"""

    def identify_subject_pds(self, db: Session, subject_id: int) -> list[dict]:
        """识别单个受试者的所有 PD"""
        subject = db.query(Subject).filter(Subject.id == subject_id).first()
        if not subject:
            return []

        pds = []
        pds.extend(self._check_prohibited_cm(db, subject))
        pds.extend(self._check_missing_assessments(db, subject))
        pds.extend(self._check_visit_window_violations(db, subject))
        pds.extend(self._check_dose_deviations(db, subject))
        pds.extend(self._check_randomization_mismatch(db, subject))
        pds.extend(self._check_eligibility(db, subject))

        # 为每个 PD 记录分配 id
        for idx, pd in enumerate(pds, start=1):
            pd["id"] = idx
            pd["subject_number"] = subject.subject_number

        return pds

    def get_all_pds(self, db: Session, study_id: int) -> list[dict]:
        """获取研究所有 PD 记录"""
        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
        all_pds = []
        for subject in subjects:
            pds = self.identify_subject_pds(db, subject.id)
            all_pds.extend(pds)
        for idx, pd in enumerate(all_pds, start=1):
            pd["id"] = idx
        return all_pds

    def get_population_pd_summary(self, db: Session, study_id: int) -> dict:
        """获取研究级别 PD 汇总统计"""
        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
        if not subjects:
            return self._empty_summary()

        all_pds = []
        pd_by_site = defaultdict(int)
        pd_per_subject = defaultdict(int)

        for subject in subjects:
            subject_pds = self.identify_subject_pds(db, subject.id)
            all_pds.extend(subject_pds)
            pd_per_subject[subject.id] = len(subject_pds)

            site_key, site_name = site_display(db, subject)
            pd_by_site[site_key] += len(subject_pds)

        pd_count_by_type = defaultdict(int)
        for pd in all_pds:
            pd_count_by_type[pd["pd_type"]] += 1

        # 高频 PD 类型（按数量降序）
        top_pd_types = sorted(
            pd_count_by_type.items(), key=lambda x: x[1], reverse=True
        )
        top_pd_types_list = [
            {"pd_type": t, "count": c} for t, c in top_pd_types
        ]

        total_pds = len(all_pds)
        total_subjects = len(subjects)
        avg_pds = round(total_pds / total_subjects, 2) if total_subjects > 0 else 0

        return {
            "total_pds": total_pds,
            "pd_count_by_type": dict(pd_count_by_type),
            "pd_count_by_site": dict(pd_by_site),
            "top_pd_types": top_pd_types_list,
            "avg_pds_per_subject": avg_pds,
            "pd_per_subject_detail": dict(pd_per_subject),
        }

    def get_pd_by_type(
        self, db: Session, study_id: int, pd_type: str
    ) -> list[dict]:
        """按 PD 类型筛选"""
        if pd_type not in ALL_PD_TYPES:
            return []

        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
        results = []
        pd_id = 1

        for subject in subjects:
            subject_pds = self.identify_subject_pds(db, subject.id)
            for pd in subject_pds:
                if pd["pd_type"] == pd_type:
                    pd_with_subject = {**pd, "id": pd_id, "subject_number": subject.subject_number}
                    results.append(pd_with_subject)
                    pd_id += 1

        return results

    def get_pd_by_site(self, db: Session, study_id: int) -> list[dict]:
        """按中心/组别获取 PD 统计（用于中心比较）"""
        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
        if not subjects:
            return []

        site_data = defaultdict(lambda: {
            "subjects": [],
            "pd_count": 0,
            "pd_by_type": defaultdict(int),
            "pd_details": [],
            "site_name": "",
        })

        pd_id = 1
        for subject in subjects:
            site_key, site_name = site_display(db, subject)
            site_data[site_key]["subjects"].append(subject.id)
            site_data[site_key]["site_name"] = site_name

            subject_pds = self.identify_subject_pds(db, subject.id)
            site_data[site_key]["pd_count"] += len(subject_pds)

            for pd in subject_pds:
                pd_with_subject = {**pd, "id": pd_id, "subject_number": subject.subject_number}
                site_data[site_key]["pd_details"].append(pd_with_subject)
                site_data[site_key]["pd_by_type"][pd["pd_type"]] += 1
                pd_id += 1

        results = []
        for site_id, data in site_data.items():
            n = len(data["subjects"])
            results.append({
                "site_id": site_id,
                "site_name": data.get("site_name") or site_id,
                "subject_count": n,
                "pd_count": data["pd_count"],
                "pd_rate_per_subject": round(data["pd_count"] / n, 2) if n > 0 else 0,
                "pd_by_type": dict(data["pd_by_type"]),
            })

        return results

    # ---- 内部检测方法 ----

    def _check_prohibited_cm(self, db: Session, subject: Subject) -> list[dict]:
        """检查方案禁止的合并用药（CM 域，不是 AE 名称）"""
        pds = []
        cms = db.query(ConcomitantMedication).filter(
            ConcomitantMedication.subject_id == subject.id
        ).all()

        for cm in cms:
            name = (cm.drug_name or "").lower()
            for prohibited in PROHIBITED_CM_LIST:
                if prohibited.lower() in name:
                    pds.append(_make_pd_record(
                        subject_id=subject.id,
                        study_id=subject.study_id,
                        pd_type=PDType.PROHIBITED_CM,
                        description=f"使用了方案禁止的合并用药: {cm.drug_name}",
                    ))
                    break

        return pds

    def _check_missing_assessments(self, db: Session, subject: Subject) -> list[dict]:
        """检查缺失检查：按访视计划检查应有但缺失的 LabTest"""
        pds = []
        visits = (
            db.query(Visit)
            .filter(
                Visit.subject_id == subject.id,
                Visit.status == VisitStatus.completed,
            )
            .order_by(Visit.visit_number)
            .all()
        )

        for visit in visits:
            visit_label = self._get_visit_label(visit.visit_name, visit.visit_number)
            expected_tests = VISIT_ASSESSMENT_PLAN.get(visit_label, [])
            if not expected_tests:
                continue

            # 获取该访视实际完成的 LabTest
            completed_tests = set()
            lab_tests = db.query(LabTest).filter(
                LabTest.subject_id == subject.id,
                LabTest.visit_id == visit.id,
            ).all()
            for lt in lab_tests:
                completed_tests.add((lt.test_name or "").lower())

            # 检查缺失
            for expected in expected_tests:
                found = any(self._lab_name_matches(expected, ct) for ct in completed_tests)
                if not found:
                    pds.append(_make_pd_record(
                        subject_id=subject.id,
                        study_id=subject.study_id,
                        pd_type=PDType.MISSING_ASSESSMENT,
                        description=f"访视 {visit.visit_name} 缺失检查项目: {expected}",
                        visit_name=visit.visit_name,
                        planned_date=visit.planned_date,
                        actual_date=visit.actual_date,
                    ))

        return pds

    def _check_visit_window_violations(self, db: Session, subject: Subject) -> list[dict]:
        from app.models.agent_runtime import ClinicalRulePackage
        from app.services.clinical_review import visit_finding

        package = db.query(ClinicalRulePackage).filter_by(study_id=subject.study_id, active=True).first()
        windows = package.definition.get("visit_windows", {}) if package else {}
        if not windows:
            return []
        pds = []
        for visit in subject.visits:
            rule = windows.get(visit.visit_name)
            if rule is None:
                continue
            finding = visit_finding(subject, visit, visit.visit_name, rule, date.today(), package.version)
            if finding and finding["status"] == "outside_window":
                start, end = (date.fromisoformat(finding[field]) for field in ("window_start", "window_end"))
                actual = visit.actual_date.date()
                pds.append(_make_pd_record(
                    subject_id=subject.id,
                    study_id=subject.study_id,
                    pd_type=PDType.VISIT_WINDOW,
                    description=f"访视 {visit.visit_name} 超窗（允许 {start} 至 {end}，规则 {package.version}）",
                    visit_name=visit.visit_name,
                    planned_date=visit.planned_date,
                    actual_date=visit.actual_date,
                    window_days=max((start - actual).days, (actual - end).days),
                ))

        return pds

    def _check_dose_deviations(self, db: Session, subject: Subject) -> list[dict]:
        """检查试验用药剂量调整（来自暴露记录，不编造未登记的偏离）"""
        pds = []
        exposures = (
            db.query(DrugExposure)
            .filter(
                DrugExposure.subject_id == subject.id,
                DrugExposure.dose_changed == True,
            )
            .all()
        )
        for ex in exposures:
            reason = f"，原因: {ex.change_reason}" if ex.change_reason else ""
            pds.append(_make_pd_record(
                subject_id=subject.id,
                study_id=subject.study_id,
                pd_type=PDType.DOSE_DEVIATION,
                description=f"试验用药剂量调整: {ex.drug_name} {ex.dose or ''}{reason}".strip(),
            ))
        return pds

    def _check_randomization_mismatch(self, db: Session, subject: Subject) -> list[dict]:
        """非盲态：试验用药暴露与随机分组标签不符。盲态研究不产出此警示以免破盲。"""
        study = db.query(Study).filter(Study.id == subject.study_id).first()
        if not study or study.blind_status != BlindStatus.unblinded:
            return []
        arm = (subject.arm_group or "").strip()
        if not arm:
            return []
        exposures = (
            db.query(DrugExposure)
            .filter(
                DrugExposure.subject_id == subject.id,
                DrugExposure.drug_role.in_(["investigational", "comparator"]),
            )
            .all()
        )
        if not exposures:
            return []
        names = " ".join((ex.drug_name or "") for ex in exposures)
        # 分组写了产品名，但暴露记录中均未出现该产品关键词
        tokens = [t for t in ("产品A", "产品B", "产品C", "安慰剂") if t in arm]
        if not tokens:
            return []
        missing = [t for t in tokens if t not in names]
        if not missing:
            return []
        return [_make_pd_record(
            subject_id=subject.id,
            study_id=subject.study_id,
            pd_type=PDType.RANDOMIZATION_VIOLATION,
            description=f"分组为「{arm}」，试验用药记录为「{names.strip() or '无'}」，与分组不符",
        )]

    def _check_eligibility(self, db: Session, subject: Subject) -> list[dict]:
        """检查入排标准偏离（基于现有数据的简单启发式检测）"""
        pds = []

        # 检查年龄（假设研究纳入 18-75 岁）
        if subject.age is not None:
            if subject.age < 18 or subject.age > 75:
                pds.append(_make_pd_record(
                    subject_id=subject.id,
                    study_id=subject.study_id,
                    pd_type=PDType.ELIGIBILITY,
                    description=f"受试者年龄 {subject.age} 岁超出入排标准范围 (18-75 岁)",
                ))

        # 检查严重不良事件在筛选期出现（假设 V1 为 screening）
        screening_visit = (
            db.query(Visit)
            .filter(
                Visit.subject_id == subject.id,
                Visit.visit_number == 1,
            )
            .first()
        )
        if screening_visit:
            sae_at_screening = db.query(AdverseEvent).filter(
                AdverseEvent.subject_id == subject.id,
                AdverseEvent.is_sae == True,
                AdverseEvent.onset_date.isnot(None),
                AdverseEvent.onset_date <= screening_visit.actual_date
                if screening_visit.actual_date else True,
            ).first()
            if sae_at_screening:
                pds.append(_make_pd_record(
                    subject_id=subject.id,
                    study_id=subject.study_id,
                    pd_type=PDType.ELIGIBILITY,
                    description=f"筛选期出现 SAE: {sae_at_screening.ae_name}",
                    visit_name=screening_visit.visit_name,
                ))

        return pds

    def _empty_summary(self) -> dict:
        """返回空的汇总数据"""
        return {
            "total_pds": 0,
            "pd_count_by_type": {t: 0 for t in ALL_PD_TYPES},
            "pd_count_by_site": {},
            "top_pd_types": [],
            "avg_pds_per_subject": 0,
            "pd_per_subject_detail": {},
        }

    def _lab_name_matches(self, expected: str, actual: str) -> bool:
        exp = (expected or "").lower()
        act = (actual or "").lower()
        aliases = LAB_NAME_ALIASES.get(exp, [exp])
        return any(alias in act or act in alias for alias in aliases)

    def _get_visit_label(self, visit_name: Optional[str], visit_number: Optional[int]) -> str:
        """将中文访视名或序号映射为 V1…"""
        name = (visit_name or "").strip()
        name_lower = name.lower()
        for needle, label in VISIT_NAME_TO_LABEL:
            if needle.lower() in name_lower:
                return label
        if visit_number:
            return f"V{visit_number}"
        if name:
            for i in range(1, 20):
                if f"V{i}" in name or f"v{i}" in name_lower:
                    return f"V{i}"
        return name or "Unknown"


pd_service = PDService()
