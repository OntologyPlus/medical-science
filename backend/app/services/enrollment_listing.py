"""用已导入 Listing（受试者/访视/实验室/AE）对照结构化入排标准。不做 OCR、不编造结论。"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.monitoring import (
    Study, Subject, Visit, LabTest, AdverseEvent,
)

# 方案数字化模板待确认前：按适应症给可复核规则，并在结果中标明来源
PROTOCOL_CRITERIA = {
    "default": [
        {
            "criterion_id": "I-AGE",
            "type": "inclusion",
            "text": "年龄 18–75 岁（含）",
            "rule": "age_range",
            "min": 18,
            "max": 75,
        },
        {
            "criterion_id": "I-ALT",
            "type": "inclusion",
            "text": "筛选期 ALT ≤ 2×ULN（无参考上限时 ULN 按 40 U/L）",
            "rule": "lab_max_fold",
            "test_names": ["ALT", "alat", "谷丙"],
            "visit_needles": ["筛选"],
            "fold": 2.0,
            "default_uln": 40.0,
        },
        {
            "criterion_id": "I-AST",
            "type": "inclusion",
            "text": "筛选期 AST ≤ 2×ULN（无参考上限时 ULN 按 40 U/L）",
            "rule": "lab_max_fold",
            "test_names": ["AST", "asat", "谷草"],
            "visit_needles": ["筛选"],
            "fold": 2.0,
            "default_uln": 40.0,
        },
        {
            "criterion_id": "E-SAE-SCR",
            "type": "exclusion",
            "text": "筛选期未发生 SAE",
            "rule": "no_sae_screening",
        },
    ],
}


def _criteria_for_study(study: Optional[Study]) -> list[dict]:
    return list(PROTOCOL_CRITERIA["default"])


def _visit_is_screening(visit: Optional[Visit]) -> bool:
    if visit is None:
        return False
    name = (visit.visit_name or "").lower()
    return "筛选" in name or visit.visit_number == 1


def _lab_matches(test_name: str, needles: list[str]) -> bool:
    n = (test_name or "").lower()
    return any(x.lower() in n for x in needles)


def _eval_age(subject: Subject, spec: dict) -> tuple[str, str]:
    if subject.age is None:
        return "pending", "Listing 中无年龄，无法判断"
    lo, hi = spec["min"], spec["max"]
    if lo <= subject.age <= hi:
        return "met", f"年龄 {subject.age} 岁，在 {lo}–{hi} 岁范围内"
    return "not_met", f"年龄 {subject.age} 岁，超出 {lo}–{hi} 岁"


def _eval_lab_max_fold(db: Session, subject: Subject, spec: dict) -> tuple[str, str]:
    visits = db.query(Visit).filter(Visit.subject_id == subject.id).all()
    screening_ids = {v.id for v in visits if _visit_is_screening(v)}
    labs = db.query(LabTest).filter(LabTest.subject_id == subject.id).all()
    candidates = [
        lt for lt in labs
        if _lab_matches(lt.test_name or "", spec["test_names"])
        and (lt.visit_id in screening_ids or (not screening_ids and lt.visit_id is None))
    ]
    if not candidates:
        return "pending", "筛选期未找到该检验，无法判断（需补充 Listing 或源文件）"
    worst = None
    details = []
    for lt in candidates:
        uln = lt.reference_high if lt.reference_high else spec["default_uln"]
        if lt.value is None or not uln:
            continue
        limit = spec["fold"] * float(uln)
        details.append(f"{lt.test_name}={lt.value}（上限 {limit:g}）")
        if lt.value > limit:
            worst = lt
    if not details:
        return "pending", "有检验记录但无数值"
    if worst is not None:
        return "not_met", "；".join(details)
    return "met", "；".join(details)


def _eval_no_sae_screening(db: Session, subject: Subject) -> tuple[str, str]:
    visits = db.query(Visit).filter(Visit.subject_id == subject.id).all()
    screening = next((v for v in visits if _visit_is_screening(v)), None)
    aes = db.query(AdverseEvent).filter(
        AdverseEvent.subject_id == subject.id,
        AdverseEvent.is_sae.is_(True),
    ).all()
    if not aes:
        return "met", "无 SAE 记录"
    if screening and screening.actual_date:
        hit = [
            ae for ae in aes
            if ae.onset_date and ae.onset_date <= screening.actual_date
        ]
    elif screening:
        return "pending", "筛选期访视无实际日期，无法把 SAE 归到筛选期"
    else:
        return "pending", "无筛选期访视，无法判断筛选期 SAE"
    if hit:
        names = "、".join(ae.ae_name or "未命名" for ae in hit[:5])
        return "not_met", f"筛选期及之前的 SAE：{names}"
    return "met", "筛选期及之前无 SAE"


def _eval_one(db: Session, subject: Subject, spec: dict) -> tuple[str, str]:
    rule = spec.get("rule")
    if rule == "age_range":
        return _eval_age(subject, spec)
    if rule == "lab_max_fold":
        return _eval_lab_max_fold(db, subject, spec)
    if rule == "no_sae_screening":
        return _eval_no_sae_screening(db, subject)
    return "pending", "未实现的规则"


def check_from_listing(db: Session, study_id: int) -> dict:
    study = db.query(Study).filter(Study.id == study_id).first()
    if not study:
        raise ValueError(f"Study not found: id={study_id}")

    subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
    specs = _criteria_for_study(study)
    if not subjects:
        return {
            "method": "listing",
            "source": "已导入受试者/实验室/AE，非 OCR",
            "criteria": [
                {
                    "criterion_id": s["criterion_id"],
                    "text": s["text"],
                    "type": s["type"],
                    "status": "pending",
                    "reason": "尚无受试者 Listing",
                }
                for s in specs
            ],
            "subject_rows": [],
            "summary": "请先导入 EDC Listing。病历 OCR 未启用（无统一病历模板且未配置视觉识别时不会编造结论）。",
        }

    subject_rows = []
    rollup = {
        s["criterion_id"]: {"not_met": 0, "met": 0, "pending": 0, "reasons": []}
        for s in specs
    }

    for subj in subjects:
        row = {"subject_number": subj.subject_number, "results": []}
        for spec in specs:
            status, reason = _eval_one(db, subj, spec)
            rollup[spec["criterion_id"]][status] += 1
            if status == "not_met":
                rollup[spec["criterion_id"]]["reasons"].append(
                    f"{subj.subject_number}：{reason}"
                )
            row["results"].append({
                "criterion_id": spec["criterion_id"],
                "status": status,
                "reason": reason,
            })
        subject_rows.append(row)

    criteria = []
    for spec in specs:
        r = rollup[spec["criterion_id"]]
        if r["not_met"]:
            status = "not_met"
            reason = f"{r['not_met']} 例不满足。" + "；".join(r["reasons"][:5])
        elif r["pending"] and r["met"] == 0:
            status = "pending"
            reason = f"{r['pending']} 例数据不足，未判定"
        elif r["pending"]:
            status = "pending"
            reason = f"{r['met']} 例满足，{r['pending']} 例数据不足"
        else:
            status = "met"
            reason = f"{r['met']} 例均满足"
        criteria.append({
            "criterion_id": spec["criterion_id"],
            "text": spec["text"],
            "type": spec["type"],
            "status": status,
            "reason": reason,
        })

    not_met_n = sum(1 for c in criteria if c["status"] == "not_met")
    summary = (
        f"共 {len(subjects)} 例已导入受试者，按结构化入排规则复核；"
        f"{not_met_n} 条标准存在不符合。"
        "规则来自系统内置方案条款（非 OCR）。"
    )
    return {
        "method": "listing",
        "source": "listing",
        "criteria": criteria,
        "subject_rows": subject_rows,
        "summary": summary,
    }
