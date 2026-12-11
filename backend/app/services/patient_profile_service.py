"""
Patient Profile 聚合引擎
聚合受试者全维度数据，生成可用于导出和审查的结构化档案
"""

from html import escape
from sqlalchemy.orm import Session

from app.models.monitoring import (
    Subject, Visit, LabTest, AdverseEvent, EfficacyEndpoint,
    MedicalHistory, ConcomitantMedication, Study,
)
from app.models.pharmacovigilance import DrugExposure
from app.models.user import User
from app.services.blind_service import can_view_arm_labels
from app.services.ctcae_engine import compute_grade
from app.services.monitoring_rules import exposure_start
from app.services.ae_review_service import study_day
from app.services.site_utils import site_display


def build_patient_profile(db: Session, study_id: int, subject_id: int) -> dict:
    subject = (
        db.query(Subject)
        .filter(Subject.id == subject_id, Subject.study_id == study_id)
        .first()
    )
    if not subject:
        return {}

    visits = (
        db.query(Visit)
        .filter(Visit.subject_id == subject_id)
        .order_by(Visit.visit_number)
        .all()
    )

    lab_rows = (
        db.query(LabTest, Visit)
        .outerjoin(Visit, LabTest.visit_id == Visit.id)
        .filter(LabTest.subject_id == subject_id)
        .order_by(LabTest.created_at.desc())
        .all()
    )

    aes = (
        db.query(AdverseEvent)
        .filter(AdverseEvent.subject_id == subject_id)
        .order_by(AdverseEvent.onset_date)
        .all()
    )

    efficacy_endpoints = (
        db.query(EfficacyEndpoint, Visit)
        .outerjoin(Visit, EfficacyEndpoint.visit_id == Visit.id)
        .filter(EfficacyEndpoint.subject_id == subject_id)
        .order_by(Visit.visit_number)
        .all()
    )

    mh_rows = (
        db.query(MedicalHistory)
        .filter(MedicalHistory.subject_id == subject_id)
        .order_by(MedicalHistory.id)
        .all()
    )
    cm_rows = (
        db.query(ConcomitantMedication)
        .filter(ConcomitantMedication.subject_id == subject_id)
        .order_by(ConcomitantMedication.id)
        .all()
    )
    exposures = (
        db.query(DrugExposure)
        .filter(DrugExposure.subject_id == subject_id)
        .order_by(DrugExposure.start_date)
        .all()
    )

    site_number, site_name = site_display(db, subject)

    first_dose = exposure_start(subject)
    profile = {
        "subject_id": subject.id,
        "study_id": study_id,
        "basic_info": _build_basic_info(subject, site_number, site_name),
        "drug_exposure": _build_drug_exposure(visits, exposures),
        "visit_completion": _build_visit_completion(visits),
        "efficacy_data": _build_efficacy_data(efficacy_endpoints),
        "ae_records": _build_ae_records(aes),
        "lab_abnormalities": _build_lab_abnormalities(lab_rows, subject),
        "medical_history": _build_medical_history(mh_rows),
        "concomitant_medications": _build_concomitant_medications(cm_rows),
        "unified_timeline": build_unified_timeline(
            subject, first_dose, exposures, aes, cm_rows, lab_rows,
        ),
        "first_dose_date": first_dose,
        "study_day_anchor": "first_dose" if first_dose else None,
    }

    return profile


def build_unified_timeline(subject, first_dose, exposures, aes, cm_rows, lab_rows) -> dict:
    """给药、AE、合并用药、关键实验室同轴，研究日以首剂为第 1 天。"""
    events = []
    for e in exposures:
        start_day = study_day(e.start_date, first_dose, "day")
        end_day = study_day(e.end_date, first_dose, "day") if e.end_date else None
        events.append({
            "type": "exposure",
            "title": e.drug_name or "试验用药",
            "description": " / ".join(filter(None, [e.dose, e.route, e.change_reason if e.dose_changed else None])),
            "start_date": e.start_date.isoformat() if e.start_date else None,
            "end_date": e.end_date.isoformat() if e.end_date else None,
            "study_day_start": start_day,
            "study_day_end": end_day,
            "dose_changed": bool(e.dose_changed),
        })
        if e.dose_changed and e.start_date:
            events.append({
                "type": "dose_adjustment",
                "title": f"剂量调整：{e.drug_name}",
                "description": e.change_reason or e.dose or "",
                "start_date": e.start_date.isoformat(),
                "end_date": None,
                "study_day_start": start_day,
                "study_day_end": start_day,
            })
    for ae in aes:
        if getattr(ae, "deleted_at", None):
            continue
        start_day = study_day(ae.onset_date, first_dose, ae.onset_precision)
        end_day = study_day(ae.end_date, first_dose, "day") if ae.end_date else None
        events.append({
            "type": "ae",
            "title": ae.ae_name,
            "description": f"PT {ae.meddra_pt or '-'} · G{ae.severity_grade.value if ae.severity_grade else '-'}{' · SAE' if ae.is_sae else ''}",
            "start_date": ae.onset_date.isoformat() if ae.onset_date else None,
            "end_date": ae.end_date.isoformat() if ae.end_date else None,
            "study_day_start": start_day,
            "study_day_end": end_day,
            "ae_id": ae.id,
            "is_sae": ae.is_sae,
            "grade": ae.severity_grade.value if ae.severity_grade else None,
        })
    for cm in cm_rows:
        start_day = study_day(cm.start_date, first_dose, "day")
        end_day = study_day(cm.end_date, first_dose, "day") if cm.end_date else None
        events.append({
            "type": "concomitant",
            "title": cm.drug_name,
            "description": " · ".join(filter(None, [cm.dose, cm.frequency, cm.indication])),
            "start_date": cm.start_date.isoformat() if cm.start_date else None,
            "end_date": cm.end_date.isoformat() if cm.end_date else None,
            "study_day_start": start_day,
            "study_day_end": end_day,
        })
    key_labs = {"ALT", "AST", "TBILI", "TBIL", "BILI", "CREAT", "HGB", "PLT", "WBC"}
    for lab, visit in lab_rows:
        name_u = (lab.test_name or "").upper()
        if not any(k in name_u for k in key_labs):
            continue
        # 实验室优先用访视实际日期
        lab_date = None
        if visit is not None:
            lab_date = visit.actual_date or visit.planned_date
        lab_date = lab_date or lab.created_at
        day = study_day(lab_date, first_dose, "day")
        events.append({
            "type": "lab",
            "title": lab.test_name,
            "description": f"{lab.value}{(' ' + lab.unit) if lab.unit else ''}"
            + (f" (ULN {lab.reference_high})" if lab.reference_high else ""),
            "start_date": lab_date.isoformat() if lab_date else None,
            "end_date": None,
            "study_day_start": day,
            "study_day_end": day,
            "value": lab.value,
            "reference_high": lab.reference_high,
            "visit_name": visit.visit_name if visit else None,
        })

    events.sort(key=lambda e: (
        e.get("study_day_start") is None,
        e.get("study_day_start") if e.get("study_day_start") is not None else 10**9,
        e.get("start_date") or "",
    ))
    return {
        "anchor": "first_dose" if first_dose else "calendar",
        "first_dose_date": first_dose.isoformat() if first_dose else None,
        "subject_number": subject.subject_number,
        "events": events,
        "note": "有实际首剂时研究日以首剂为第 1 天；日期精度不足时研究日为空。",
    }


def apply_profile_blind(profile: dict, user: User | None, study: Study | None) -> dict:
    if not profile:
        return profile
    if can_view_arm_labels(user, study):
        return profile
    basic = dict(profile.get("basic_info") or {})
    basic.pop("arm_group", None)
    exposure = profile["drug_exposure"]
    timeline = profile["unified_timeline"]
    return {
        **profile,
        "basic_info": basic,
        "drug_exposure": {
            **exposure,
            "records": [
                {"start_date": row["start_date"], "end_date": row["end_date"]}
                for row in exposure["records"]
            ],
            "dose_adjustments": [],
        },
        "unified_timeline": {
            **timeline,
            "events": [
                {**event, "title": "试验用药", "description": "", "dose_changed": False}
                if event["type"] == "exposure" else event
                for event in timeline["events"] if event["type"] != "dose_adjustment"
            ],
        },
    }


def _build_basic_info(subject: Subject, site_number: str, site_name: str) -> dict:
    return {
        "subject_number": subject.subject_number,
        "age": subject.age,
        "gender": subject.gender,
        "arm_group": subject.arm_group,
        "enrollment_date": subject.enrollment_date,
        "first_visit_date": subject.first_visit_date,
        "last_visit_date": subject.last_visit_date,
        "status": subject.status.value if subject.status else None,
        "site_number": site_number,
        "site_name": site_name,
    }


def _build_drug_exposure(visits: list[Visit], exposures: list[DrugExposure]) -> dict:
    dated_visits = [v for v in visits if v.actual_date or v.planned_date]
    visit_count = len([v for v in visits if v.actual_date])
    adjustments = [
        {
            "drug_name": e.drug_name,
            "dose": e.dose,
            "reason": e.change_reason,
        }
        for e in exposures
        if e.dose_changed
    ]
    records = [
        {
            "drug_name": e.drug_name,
            "dose": e.dose,
            "route": e.route,
            "start_date": e.start_date,
            "end_date": e.end_date,
            "dose_changed": e.dose_changed,
            "change_reason": e.change_reason,
        }
        for e in exposures
    ]

    start_date = None
    end_date = None
    if exposures:
        starts = [e.start_date for e in exposures if e.start_date]
        ends = [e.end_date for e in exposures if e.end_date]
        start_date = min(starts) if starts else None
        end_date = max(ends) if ends else None
    if start_date is None and dated_visits:
        start_date = min(v.actual_date or v.planned_date for v in dated_visits)
        end_date = max(v.actual_date or v.planned_date for v in dated_visits)

    duration_days = (end_date - start_date).days if start_date and end_date else None

    return {
        "start_date": start_date,
        "end_date": end_date,
        "duration_days": duration_days,
        "treatment_duration": f"{duration_days} 天" if duration_days is not None else None,
        "total_visits": visit_count or len(dated_visits),
        "visit_count": visit_count or len(dated_visits),
        "dose_adjustments": adjustments,
        "records": records,
    }


def _build_visit_completion(visits: list[Visit]) -> dict:
    planned = [v for v in visits if v.status.value == "planned" or v.planned_date]
    completed = [v for v in visits if v.status.value == "completed" or v.actual_date]

    visit_details = []
    for v in visits:
        visit_details.append({
            "visit_name": v.visit_name,
            "visit_number": v.visit_number,
            "planned_date": v.planned_date,
            "actual_date": v.actual_date,
            "status": v.status.value if v.status else None,
            "completed": (v.status.value == "completed") if v.status else bool(v.actual_date),
            "days_from_planned": v.days_from_planned,
        })

    return {
        "total_planned": len(planned),
        "total_completed": len(completed),
        "completion_rate": round(
            len(completed) / len(planned) * 100, 1
        ) if planned else 0,
        "visits": visit_details,
    }


def _build_efficacy_data(
    efficacy_endpoints: list[tuple[EfficacyEndpoint, Visit | None]],
) -> list[dict]:
    results = []
    for ep, visit in efficacy_endpoints:
        results.append({
            "endpoint_id": ep.id,
            "endpoint_name": ep.endpoint_name,
            "endpoint": ep.endpoint_name,
            "endpoint_type": ep.endpoint_type.value if ep.endpoint_type else None,
            "visit_name": visit.visit_name if visit else None,
            "visit": visit.visit_name if visit else None,
            "visit_number": visit.visit_number if visit else None,
            "value": ep.value,
            "unit": ep.unit,
        })
    return results


def _grade_number(grade) -> int | None:
    if grade is None:
        return None
    val = grade.value if hasattr(grade, "value") else str(grade)
    digits = "".join(ch for ch in str(val) if ch.isdigit())
    return int(digits) if digits else None


def _build_ae_records(aes: list[AdverseEvent]) -> list[dict]:
    results = []
    for ae in aes:
        grade_n = _grade_number(ae.severity_grade)
        resolved = bool(ae.end_date)
        results.append({
            "ae_id": ae.id,
            "ae_name": ae.ae_name,
            "term": ae.ae_name,
            "meddra_soc": ae.meddra_soc,
            "meddra_pt": ae.meddra_pt,
            "onset_date": ae.onset_date,
            "end_date": ae.end_date,
            "severity_grade": ae.severity_grade.value if ae.severity_grade else None,
            "grade": grade_n,
            "is_sae": ae.is_sae,
            "serious": ae.is_sae,
            "is_aesi": ae.is_aesi,
            "relationship": ae.relationship.value if ae.relationship else None,
            "action_taken": ae.action_taken,
            "outcome": ae.outcome,
            "resolved": resolved,
            "status": "resolved" if resolved else "ongoing",
        })
    return results


def _build_lab_abnormalities(lab_rows: list[tuple[LabTest, Visit | None]], subject: Subject) -> list[dict]:
    results = []
    for lab, visit in lab_rows:
        ctcae_grade = compute_grade(
            test_name=lab.test_name,
            value=lab.value,
            sex=subject.gender,
            unit=lab.unit,
            reference_high=lab.reference_high,
            reference_low=lab.reference_low,
        )

        is_abnormal = False
        if lab.reference_low is not None and lab.value is not None and lab.value < lab.reference_low:
            is_abnormal = True
        if lab.reference_high is not None and lab.value is not None and lab.value > lab.reference_high:
            is_abnormal = True
        if ctcae_grade is not None and ctcae_grade >= 1:
            is_abnormal = True

        grade_n = ctcae_grade if ctcae_grade is not None else _grade_number(lab.grade)
        visit_name = visit.visit_name if visit else None
        results.append({
            "lab_test_id": lab.id,
            "test_name": lab.test_name,
            "test_code": lab.test_code,
            "value": lab.value,
            "unit": lab.unit,
            "reference_low": lab.reference_low,
            "reference_high": lab.reference_high,
            "is_abnormal": is_abnormal,
            "ctcae_grade": ctcae_grade,
            "grade": grade_n,
            "existing_grade": lab.grade.value if lab.grade else None,
            "abnormal_flag": lab.abnormal_flag,
            "cs_flag": lab.cs_flag.value if lab.cs_flag else None,
            "visit_id": lab.visit_id,
            "visit_name": visit_name,
            "visit": visit_name,
        })
    return [r for r in results if r["is_abnormal"]]


def _build_medical_history(rows: list[MedicalHistory]) -> list[dict]:
    return [
        {
            "id": r.id,
            "category": r.category,
            "condition_name": r.condition_name,
            "start_date": r.start_date,
            "ongoing": r.ongoing,
        }
        for r in rows
    ]


def _build_concomitant_medications(rows: list[ConcomitantMedication]) -> list[dict]:
    return [
        {
            "id": r.id,
            "drug_name": r.drug_name,
            "dose": r.dose,
            "frequency": r.frequency,
            "indication": r.indication,
            "start_date": r.start_date,
            "end_date": r.end_date,
        }
        for r in rows
    ]


def render_patient_profile_html(profile: dict) -> str:
    basic = profile.get("basic_info") or {}
    visits = profile.get("visit_completion") or {}
    aes = profile.get("ae_records") or []
    if isinstance(aes, dict):
        aes = aes.get("events") or aes.get("adverse_events") or []
    labs = profile.get("lab_abnormalities") or []
    efficacy = profile.get("efficacy_data") or []
    exposure = profile.get("drug_exposure") or {}
    mh = profile.get("medical_history") or []
    if isinstance(mh, dict):
        mh = mh.get("conditions") or []
    cms = profile.get("concomitant_medications") or []
    if isinstance(cms, dict):
        cms = cms.get("medications") or []
    rows_ae = "".join(
        f"<tr><td>{escape(str(a.get('ae_name') or a.get('term') or ''))}</td>"
        f"<td>{escape(str(a.get('severity_grade') or a.get('grade') or ''))}</td>"
        f"<td>{'SAE' if a.get('is_sae') or a.get('serious') else ''}</td></tr>"
        for a in aes
    )
    rows_mh = "".join(
        f"<tr><td>{escape(str(m.get('category') or ''))}</td>"
        f"<td>{escape(str(m.get('condition_name') or ''))}</td>"
        f"<td>{'持续' if m.get('ongoing') else ''}</td></tr>"
        for m in mh
    )
    rows_cm = "".join(
        f"<tr><td>{escape(str(c.get('drug_name') or ''))}</td>"
        f"<td>{escape(str(c.get('dose') or ''))}</td>"
        f"<td>{escape(str(c.get('indication') or ''))}</td></tr>"
        for c in cms
    )
    adj = exposure.get("dose_adjustments") or []
    adj_txt = "；".join(
        f"{a.get('drug_name')} {a.get('dose') or ''} {a.get('reason') or ''}".strip()
        for a in adj
    ) if isinstance(adj, list) else escape(str(adj))
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>Patient Profile {escape(str(basic.get('subject_number') or ''))}</title>
<style>body{{font-family:sans-serif;margin:24px}} table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ccc;padding:6px;text-align:left}}</style></head><body>
<h1>受试者画像 {escape(str(basic.get('subject_number') or ''))}</h1>
<p>中心 {escape(str(basic.get('site_name') or basic.get('site_number') or ''))}
 / 年龄 {escape(str(basic.get('age') or ''))} / 性别 {escape(str(basic.get('gender') or ''))}
 / 分组 {escape(str(basic.get('arm_group') or ''))}</p>
<p>入组 {escape(str(basic.get('enrollment_date') or ''))}</p>
<h2>药物暴露</h2>
<p>疗程 {escape(str(exposure.get('treatment_duration') or exposure.get('duration_days') or ''))}
 ；剂量调整 {escape(adj_txt or '无')}</p>
<h2>访视</h2><pre>{escape(str(visits))}</pre>
<h2>疗效</h2><pre>{escape(str(efficacy))}</pre>
<h2>不良事件</h2><table><tr><th>名称</th><th>分级</th><th>SAE</th></tr>{rows_ae}</table>
<h2>实验室异常</h2><pre>{escape(str(labs))}</pre>
<h2>既往病史</h2><table><tr><th>类别</th><th>诊断</th><th>持续</th></tr>{rows_mh or '<tr><td colspan=3>无登记</td></tr>'}</table>
<h2>合并用药</h2><table><tr><th>药物</th><th>剂量</th><th>适应症</th></tr>{rows_cm or '<tr><td colspan=3>无登记</td></tr>'}</table>
</body></html>"""
