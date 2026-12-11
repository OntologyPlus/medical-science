"""
CTCAE Grade 计算引擎
基于 CTCAE v5.0 标准计算实验室检查异常的严重程度分级
"""

from typing import Optional
from sqlalchemy.orm import Session

from app.models.monitoring import LabTest, AdverseEvent, Subject, AEGrade


CTCAE_THRESHOLDS = {
    "ALT": {
        "type": "ratio_uln",
        "grades": {
            1: (1.0, 3.0),
            2: (3.0, 5.0),
            3: (5.0, 20.0),
            4: (20.0, None),
            5: None,
        },
    },
    "AST": {
        "type": "ratio_uln",
        "grades": {
            1: (1.0, 3.0),
            2: (3.0, 5.0),
            3: (5.0, 20.0),
            4: (20.0, None),
            5: None,
        },
    },
    "WBC": {
        "type": "absolute_low",
        "grades": {
            1: (None, 3000),
            2: (2000, 3000),
            3: (1000, 2000),
            4: (None, 1000),
            5: None,
        },
    },
    "HGB": {
        "type": "absolute_low",
        "grades": {
            1: (None, 100),
            2: (80, 100),
            3: (65, 80),
            4: (None, 65),
            5: None,
        },
    },
    "PLT": {
        "type": "absolute_low",
        "grades": {
            1: (None, 150),
            2: (75, 150),
            3: (25, 75),
            4: (None, 25),
            5: None,
        },
    },
    "CREAT": {
        "type": "ratio_uln",
        "grades": {
            1: (1.0, 1.5),
            2: (1.5, 3.0),
            3: (3.0, None),
            4: None,
            5: None,
        },
    },
    "BUN": {
        "type": "ratio_uln",
        "grades": {
            1: (1.0, 2.0),
            2: (2.0, 5.0),
            3: (5.0, None),
            4: None,
            5: None,
        },
    },
}


def compute_grade(
    test_name: str,
    value: float,
    sex: Optional[str] = None,
    unit: Optional[str] = None,
    reference_high: Optional[float] = None,
    reference_low: Optional[float] = None,
) -> Optional[int]:
    test_name_upper = test_name.upper()
    thresholds = CTCAE_THRESHOLDS.get(test_name_upper)
    if not thresholds:
        return None

    ttype = thresholds["type"]
    grades = thresholds["grades"]

    if ttype == "ratio_uln":
        uln = reference_high
        if uln is None or uln <= 0:
            return None
        ratio = value / uln
        # Laboratory magnitude cannot infer a fatal outcome. Grade 5 is not
        # available for ALT/AST increased in the NCI CTCAE v5 term definition.
        for g in [4, 3, 2, 1]:
            rng = grades.get(g)
            if rng is None:
                continue
            low, high = rng
            if low is None and high is not None and ratio > high:
                return g
            if low is not None and high is None and ratio > low:
                return g
            if low is not None and high is not None and low < ratio <= high:
                return g

    elif ttype == "absolute_low":
        for g in [4, 3, 2, 1]:
            rng = grades.get(g)
            if rng is None:
                continue
            low, high = rng
            if low is None and high is not None and value < high:
                return g
            if low is not None and high is None and value < low:
                return g
            if low is not None and high is not None and low <= value < high:
                return g

    return None


def detect_lab_abnormalities(db: Session, study_id: int) -> list[dict]:
    subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
    if not subjects:
        return []

    subject_ids = [s.id for s in subjects]
    subject_map = {s.id: s for s in subjects}

    lab_tests = (
        db.query(LabTest)
        .filter(
            LabTest.subject_id.in_(subject_ids),
            LabTest.value.isnot(None),
        )
        .all()
    )

    abnormalities = []
    for lab in lab_tests:
        subject = subject_map.get(lab.subject_id)
        if not subject:
            continue

        grade = compute_grade(
            test_name=lab.test_name,
            value=lab.value,
            sex=subject.gender,
            unit=lab.unit,
            reference_high=lab.reference_high,
            reference_low=lab.reference_low,
        )

        is_abnormal = False
        if lab.reference_low is not None and lab.value < lab.reference_low:
            is_abnormal = True
        if lab.reference_high is not None and lab.value > lab.reference_high:
            is_abnormal = True
        if grade is not None and grade >= 1:
            is_abnormal = True

        if is_abnormal:
            abnormalities.append({
                "lab_test_id": lab.id,
                "subject_id": lab.subject_id,
                "subject_number": subject.subject_number,
                "arm_group": subject.arm_group,
                "test_name": lab.test_name,
                "test_code": lab.test_code,
                "value": lab.value,
                "unit": lab.unit,
                "reference_low": lab.reference_low,
                "reference_high": lab.reference_high,
                "ctcae_grade": grade,
                "existing_grade": lab.grade.value if lab.grade else None,
                "abnormal_flag": lab.abnormal_flag,
                "cs_flag": lab.cs_flag.value if lab.cs_flag else None,
                "visit_id": lab.visit_id,
            })

    return abnormalities


def detect_missing_ae_report(db: Session, subject_id: int) -> list[dict]:
    subject = db.query(Subject).filter(Subject.id == subject_id).first()
    if not subject:
        return []

    threshold_grade = 2

    lab_abnormalities = (
        db.query(LabTest)
        .filter(
            LabTest.subject_id == subject_id,
            LabTest.value.isnot(None),
        )
        .all()
    )

    significant_labs = []
    for lab in lab_abnormalities:
        grade = compute_grade(
            test_name=lab.test_name,
            value=lab.value,
            sex=subject.gender,
            unit=lab.unit,
            reference_high=lab.reference_high,
            reference_low=lab.reference_low,
        )
        if grade is not None and grade >= threshold_grade:
            cs = getattr(lab.cs_flag, "value", lab.cs_flag)
            if grade >= 3 or cs == "CS":
                significant_labs.append((lab, grade))

    if not significant_labs:
        return []

    aes = db.query(AdverseEvent).filter(
        AdverseEvent.subject_id == subject_id
    ).all()

    missing_reports = []
    for lab, grade in significant_labs:
        has_matching_ae = False
        lab_name_lower = (lab.test_name or "").lower()
        lab_code_lower = (lab.test_code or "").lower()

        ae_keywords = {
            "alt": ["alt", "alanine", "肝功", "转氨酶"],
            "ast": ["ast", "aspartate", "肝功", "转氨酶"],
            "wbc": ["wbc", "white blood", "白细胞", "leukopenia", "neutropenia"],
            "hgb": ["hgb", "hemoglobin", "血红蛋白", "anemia", "贫血"],
            "plt": ["plt", "platelet", "血小板", "thrombocytopenia"],
            "creat": ["creat", "creatinine", "肌酐", "renal"],
            "cr": ["creat", "creatinine", "肌酐", "renal"],
            "bun": ["bun", "urea", "尿素氮", "renal"],
            "白细胞": ["wbc", "白细胞", "leukopenia"],
            "血红蛋白": ["hgb", "血红蛋白", "贫血"],
            "血小板": ["plt", "血小板"],
            "肌酐": ["肌酐", "creat"],
        }

        for ae in aes:
            ae_text = f"{ae.ae_name} {ae.meddra_soc} {ae.meddra_pt}".lower()
            keywords = ae_keywords.get(lab_name_lower) or ae_keywords.get(lab_code_lower) or [lab_name_lower, lab_code_lower]
            if any(kw in ae_text for kw in keywords):
                has_matching_ae = True
                break

        if not has_matching_ae:
            missing_reports.append({
                "lab_test_id": lab.id,
                "subject_id": subject_id,
                "subject_number": subject.subject_number,
                "test_name": lab.test_name,
                "value": lab.value,
                "unit": lab.unit,
                "ctcae_grade": grade,
                "reference_low": lab.reference_low,
                "reference_high": lab.reference_high,
                "visit_id": lab.visit_id,
                "recommendation": f"建议为 {subject.subject_number} 的 {lab.test_name} 异常(Grade {grade})补充 AE 报告",
                "message": f"{lab.test_name}={lab.value}{lab.unit or ''}，CTCAE Grade {grade}，无对应 AE",
                "grade": grade,
            })

    return missing_reports


def compute_lab_population(db: Session, study_id: int, test_name: str) -> dict:
    from collections import defaultdict
    import statistics
    from app.models.monitoring import Visit
    from app.services.site_utils import site_display

    subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
    subj_ids = [s.id for s in subjects]
    if not subj_ids:
        return {"test_name": test_name, "visits": [], "by_site": []}

    labs = (
        db.query(LabTest)
        .filter(LabTest.subject_id.in_(subj_ids), LabTest.value.isnot(None))
        .all()
    )
    name_l = (test_name or "").lower()
    filtered = [
        lab for lab in labs
        if name_l in (lab.test_name or "").lower() or name_l in (lab.test_code or "").lower()
    ]
    visits_by_id = {
        v.id: v
        for v in db.query(Visit).filter(Visit.subject_id.in_(subj_ids)).all()
    }

    by_visit = defaultdict(list)
    by_site = defaultdict(lambda: {"n": 0, "abn": 0, "cs": 0, "name": ""})

    for lab in filtered:
        visit = visits_by_id.get(lab.visit_id)
        vlabel = (visit.visit_name if visit else None) or "未知访视"
        by_visit[vlabel].append(lab)
        subj = next((s for s in subjects if s.id == lab.subject_id), None)
        site_key, site_name = site_display(db, subj) if subj else ("", "")
        rec = by_site[site_key]
        rec["n"] += 1
        rec["name"] = site_name or site_key
        hi, lo = lab.reference_high, lab.reference_low
        abn = False
        if lab.value is not None:
            if hi is not None and lab.value > hi:
                abn = True
            if lo is not None and lab.value < lo:
                abn = True
        if abn:
            rec["abn"] += 1
        if lab.cs_flag and getattr(lab.cs_flag, "value", lab.cs_flag) in ("CS", "cs"):
            rec["cs"] += 1

    visits_out = []
    for label, rows in by_visit.items():
        vals = [r.value for r in rows if r.value is not None]
        abn = 0
        for r in rows:
            if r.reference_high is not None and r.value is not None and r.value > r.reference_high:
                abn += 1
            elif r.reference_low is not None and r.value is not None and r.value < r.reference_low:
                abn += 1
        visits_out.append({
            "visit": label,
            "n": len(vals),
            "mean": round(statistics.mean(vals), 2) if vals else None,
            "median": round(statistics.median(vals), 2) if vals else None,
            "abnormal_rate": round(abn / len(rows) * 100, 1) if rows else 0,
        })

    sites_out = []
    for sid, rec in by_site.items():
        n = rec["n"]
        sites_out.append({
            "site_id": sid,
            "site_name": rec["name"],
            "n": n,
            "abnormal_rate": round(rec["abn"] / n * 100, 1) if n else 0,
            "cs_rate": round(rec["cs"] / n * 100, 1) if n else 0,
        })
    return {"test_name": test_name, "visits": visits_out, "by_site": sites_out}
