"""实验室安全性视图：Shift 表与 eDISH（Hy's Law 筛查）。"""
from __future__ import annotations

from collections import defaultdict
from typing import Optional

from sqlalchemy.orm import Session

from app.models.monitoring import LabTest, Subject, Visit
from app.services.ctcae_engine import compute_grade
from app.services.monitoring_rules import exposure_start, is_baseline_visit
from app.services.ae_review_service import study_day


LIVER_ALIASES = {
    "ALT": {"ALT", "ALT/SGPT", "ALANINE AMINOTRANSFERASE", "SGPT"},
    "AST": {"AST", "AST/SGOT", "ASPARTATE AMINOTRANSFERASE", "SGOT"},
    "TBILI": {"TBILI", "TBIL", "BILI", "BILIRUBIN", "TOTAL BILIRUBIN", "总胆红素"},
    "ALP": {"ALP", "ALKPHOS", "ALKALINE PHOSPHATASE", "碱性磷酸酶"},
}


def _norm_name(name: str | None) -> str:
    return (name or "").strip().upper()


def _match_liver(name: str | None) -> Optional[str]:
    n = _norm_name(name)
    for key, aliases in LIVER_ALIASES.items():
        if n in aliases or any(a in n for a in aliases if len(a) > 3):
            return key
    return None


def _xuln(value: Optional[float], uln: Optional[float]) -> Optional[float]:
    if value is None or uln is None or uln <= 0:
        return None
    return round(value / uln, 3)


def _as_int_grade(raw) -> Optional[int]:
    """Normalize CTCAE grade to int (AEGrade is str Enum; DB/ORM may yield str or int)."""
    if raw is None:
        return None
    if hasattr(raw, "value"):
        raw = raw.value
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _grade_for(lab: LabTest, subject: Subject) -> Optional[int]:
    if lab.grade is not None:
        return _as_int_grade(lab.grade)
    if lab.value is None:
        return None
    return compute_grade(
        test_name=lab.test_name,
        value=lab.value,
        sex=subject.gender,
        unit=lab.unit,
        reference_high=lab.reference_high,
        reference_low=lab.reference_low,
    )


def compute_lab_shift_table(db: Session, study_id: int, test_name: Optional[str] = None) -> dict:
    """基线 CTCAE 级别 → 治疗期最差级别交叉表。"""
    subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
    if not subjects:
        return {"study_id": study_id, "test_name": test_name, "matrix": [], "rows": [], "empty_reason": "no_data"}

    subject_map = {s.id: s for s in subjects}
    q = (
        db.query(LabTest, Visit, Subject)
        .join(Subject, LabTest.subject_id == Subject.id)
        .outerjoin(Visit, LabTest.visit_id == Visit.id)
        .filter(Subject.study_id == study_id, LabTest.value.isnot(None))
    )
    if test_name:
        q = q.filter(LabTest.test_name.ilike(f"%{test_name}%"))
    rows = q.all()

    by_subject_test: dict[tuple[int, str], list] = defaultdict(list)
    for lab, visit, subj in rows:
        by_subject_test[(subj.id, lab.test_name)].append((lab, visit, subj))

    grades = ["0", "1", "2", "3", "4", "Missing"]
    matrix = {b: {t: 0 for t in grades} for b in grades}
    detail_rows = []
    for (sid, tname), items in by_subject_test.items():
        subj = subject_map[sid]
        baseline_grade = None
        worst_on_tx = None
        baseline_found = False
        for lab, visit, _ in items:
            g = _grade_for(lab, subj)
            is_base = is_baseline_visit(visit) if visit else False
            if is_base and not baseline_found:
                baseline_grade = g
                baseline_found = True
                continue
            if not is_base:
                if g is None:
                    continue
                if worst_on_tx is None or g > worst_on_tx:
                    worst_on_tx = g
        b_key = "Missing" if baseline_grade is None else str(baseline_grade if baseline_grade is not None else 0)
        if baseline_grade == 0 or (baseline_found and baseline_grade is None):
            b_key = "Missing" if baseline_grade is None else "0"
        if not baseline_found:
            b_key = "Missing"
        elif baseline_grade is not None:
            b_key = str(baseline_grade)
        else:
            b_key = "Missing"
        t_key = "Missing" if worst_on_tx is None else str(worst_on_tx)
        if b_key not in matrix:
            b_key = "Missing"
        if t_key not in matrix[b_key]:
            t_key = "Missing"
        matrix[b_key][t_key] += 1
        detail_rows.append({
            "subject_id": sid,
            "subject_number": subj.subject_number,
            "test_name": tname,
            "baseline_grade": baseline_grade,
            "worst_treatment_grade": worst_on_tx,
            "baseline_missing": not baseline_found,
        })

    table = [
        {"baseline_grade": b, **{f"to_{t}": matrix[b][t] for t in grades}, "total": sum(matrix[b].values())}
        for b in grades
        if sum(matrix[b].values())
    ]
    return {
        "study_id": study_id,
        "test_name": test_name,
        "grade_levels": grades,
        "matrix": table,
        "subject_rows": detail_rows,
        "note": "基线取方案/规则认定的基线访视；治疗期取非基线访视中最高 CTCAE 等级。等级缺失单独计入 Missing。",
    }


def compute_edish(db: Session, study_id: int) -> dict:
    """eDISH：峰值 ALT/AST ×ULN vs 总胆红素 ×ULN，标注 Hy's Law 象限。"""
    subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
    subject_map = {s.id: s for s in subjects}
    labs = (
        db.query(LabTest, Visit, Subject)
        .join(Subject, LabTest.subject_id == Subject.id)
        .outerjoin(Visit, LabTest.visit_id == Visit.id)
        .filter(Subject.study_id == study_id, LabTest.value.isnot(None))
        .all()
    )

    peaks: dict[int, dict] = defaultdict(lambda: {
        "alt_xuln": None, "ast_xuln": None, "tbili_xuln": None, "alp_xuln": None,
        "alt_lab_id": None, "ast_lab_id": None, "tbili_lab_id": None,
    })
    for lab, visit, subj in labs:
        kind = _match_liver(lab.test_name)
        if not kind:
            continue
        ratio = _xuln(lab.value, lab.reference_high)
        if ratio is None:
            continue
        bucket = peaks[subj.id]
        key = {"ALT": "alt_xuln", "AST": "ast_xuln", "TBILI": "tbili_xuln", "ALP": "alp_xuln"}[kind]
        id_key = {"ALT": "alt_lab_id", "AST": "ast_lab_id", "TBILI": "tbili_lab_id", "ALP": None}[kind]
        current = bucket[key]
        if current is None or ratio > current:
            bucket[key] = ratio
            if id_key:
                bucket[id_key] = lab.id
            bucket[f"{key}_visit"] = visit.visit_name if visit else None
            first = exposure_start(subj)
            bucket[f"{key}_study_day"] = study_day(lab.created_at if hasattr(lab, "created_at") else None, first, "day")

    points = []
    for sid, vals in peaks.items():
        subj = subject_map.get(sid)
        if not subj:
            continue
        amino = max(v for v in (vals["alt_xuln"], vals["ast_xuln"]) if v is not None) if any(
            v is not None for v in (vals["alt_xuln"], vals["ast_xuln"])
        ) else None
        tbili = vals["tbili_xuln"]
        if amino is None or tbili is None:
            continue
        hys = amino > 3 and tbili > 2
        cholestasis = tbili > 2 and amino <= 3
        temple = amino > 3 and tbili <= 2
        points.append({
            "subject_id": sid,
            "subject_number": subj.subject_number,
            "aminotransferase_xuln": amino,
            "alt_xuln": vals["alt_xuln"],
            "ast_xuln": vals["ast_xuln"],
            "tbili_xuln": tbili,
            "alp_xuln": vals["alp_xuln"],
            "quadrant": "hys_law" if hys else "cholestasis" if cholestasis else "temples_corollary" if temple else "normal",
            "possible_hys_law": hys,
            "alt_lab_id": vals["alt_lab_id"],
            "ast_lab_id": vals["ast_lab_id"],
            "tbili_lab_id": vals["tbili_lab_id"],
            "note": "峰值法筛查；需结合时序、ALP 及其他原因由医学复核",
        })

    return {
        "study_id": study_id,
        "points": points,
        "thresholds": {"aminotransferase_xuln": 3, "tbili_xuln": 2},
        "counts": {
            "total": len(points),
            "possible_hys_law": sum(1 for p in points if p["possible_hys_law"]),
            "cholestasis": sum(1 for p in points if p["quadrant"] == "cholestasis"),
            "temples_corollary": sum(1 for p in points if p["quadrant"] == "temples_corollary"),
        },
        "note": "eDISH 为筛查视图，不替代医学肝毒性判定。点击个例可回到受试者时间轴核对。",
    }
