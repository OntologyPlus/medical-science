"""医学监察待办：把已实现规则收成一条可处理队列。"""
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.monitoring import AdverseEvent, Study, Subject
from app.services.efficacy_engine import efficacy_engine
from app.services.pd_service import PDType, pd_service
from app.services.safety_engine import safety_engine
from app.services.site_utils import site_display
from app.services.ctcae_engine import detect_missing_ae_report
from app.services.aesi_service import list_terms


def _item(
    *,
    key: str,
    category: str,
    rule_code: str,
    severity: str,
    title: str,
    evidence: str,
    action: str,
    subject: Optional[Subject],
    study_id: int,
    db: Session,
    tab: str,
    visit_name: str | None = None,
) -> dict:
    site_key, site_name = site_display(db, subject) if subject else ("", "")
    return {
        "id": key,
        "category": category,
        "rule_code": rule_code,
        "severity": severity,
        "title": title,
        "evidence": evidence,
        "suggested_action": action,
        "subject_id": subject.id if subject else None,
        "subject_number": subject.subject_number if subject else None,
        "site_name": site_name or site_key,
        "target_tab": tab,
        "visit_name": visit_name,
        "identified_at": datetime.now().isoformat(),
        "study_id": study_id,
    }


def build_monitor_queue(db: Session, study_id: int) -> dict:
    study = db.query(Study).filter(Study.id == study_id).first()
    if not study:
        return {"study_id": study_id, "items": [], "counts": {}}

    subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
    by_id = {s.id: s for s in subjects}
    items: list[dict] = []

    for alert in efficacy_engine.detect_efficacy_alerts(db, study_id):
        subj = by_id.get(alert.subject_id)
        items.append(_item(
            key=f"eff-{alert.alert_type}-{alert.subject_id}-{alert.endpoint_name}-{alert.visit}",
            category="efficacy",
            rule_code=alert.alert_type,
            severity=alert.severity or "warning",
            title=alert.message,
            evidence=f"终点 {alert.endpoint_name}，访视 {alert.visit}，值 {alert.value}",
            action="打开疗效个例图核对基线与后续访视",
            subject=subj,
            study_id=study_id,
            db=db,
            tab="efficacy",
            visit_name=alert.visit,
        ))

    for pd in pd_service.get_all_pds(db, study_id):
        subj = by_id.get(pd.get("subject_id"))
        sev = "critical" if pd.get("pd_type") in (PDType.PROHIBITED_CM, PDType.RANDOMIZATION_VIOLATION) else "warning"
        items.append(_item(
            key=f"pd-{pd.get('pd_type')}-{pd.get('subject_id')}-{pd.get('pd_description')}",
            category="pd",
            rule_code=pd.get("pd_type") or "pd",
            severity=sev,
            title=pd.get("pd_description") or "方案偏离",
            evidence=f"类型 {pd.get('pd_type')}，访视 {pd.get('visit_name') or '-'}",
            action="在方案偏离页核对源数据并记录查询",
            subject=subj,
            study_id=study_id,
            db=db,
            tab="pd",
            visit_name=pd.get("visit_name"),
        ))

    for up in safety_engine.get_study_ae_sae_upgrades(db, study_id):
        subj = by_id.get(up.get("subject_id"))
        items.append(_item(
            key=f"sae-up-{up.get('sae_id')}",
            category="safety",
            rule_code="ae_to_sae",
            severity="critical",
            title=f"{up.get('subject_number')} {up.get('ae_name')} 由 AE 升级为 SAE",
            evidence=up.get("timeline_summary") or "",
            action="核 24 小时报告时钟，并在个例安全性查看时间线",
            subject=subj,
            study_id=study_id,
            db=db,
            tab="safety",
        ))

    aesi_terms = list_terms(db, study_id)
    if aesi_terms:
        aes = (
            db.query(AdverseEvent)
            .join(Subject)
            .filter(Subject.study_id == study_id, AdverseEvent.is_aesi == True)
            .all()
        )
        for ae in aes:
            subj = by_id.get(ae.subject_id)
            items.append(_item(
                key=f"aesi-{ae.id}",
                category="safety",
                rule_code="aesi",
                severity="warning",
                title=f"{subj.subject_number if subj else ae.subject_id} AESI：{ae.ae_name}",
                evidence=f"PT {ae.meddra_pt or '-'}，Grade {ae.severity_grade.value if ae.severity_grade else '-'}",
                action="对照 AESI 清单确认处置与随访",
                subject=subj,
                study_id=study_id,
                db=db,
                tab="safety",
            ))

    for subj in subjects:
        for miss in detect_missing_ae_report(db, subj.id):
            items.append(_item(
                key=f"lab-miss-{subj.id}-{miss.get('lab_test_id')}",
                category="lab",
                rule_code="lab_cs_no_ae",
                severity="warning",
                title=f"{subj.subject_number} 实验室异常可能漏报 AE",
                evidence=miss.get("message") or f"{miss.get('test_name')} Grade {miss.get('grade')}",
                action="核对实验室页与 AE 列表是否应补录 CS",
                subject=subj,
                study_id=study_id,
                db=db,
                tab="lab",
            ))

    from app.services.lab_review import lab_review_rows

    lab_review_titles = {
        "revised": "检验记录已修订",
        "missing_reference": "参考区间待核对",
        "unmapped_reference": "原始参考区间已填写，标准化结果待核对",
    }
    for lab, key, evidence in lab_review_rows(db, study_id):
        title = f"{lab.test_name} {lab_review_titles[evidence['rule']]}"
        action = ("请数据管理核对原始参考区间和字段映射"
                  if evidence["rule"] == "unmapped_reference"
                  else "核对原始结果、单位及参考区间，确认是否需要向中心质疑")
        item = _item(
            key=key, category="lab", rule_code="lab_reference_review", severity="warning",
            title=title,
            evidence=f"{evidence['sheet']} · 第 {evidence['row']} 行",
            action=action,
            subject=by_id[lab.subject_id], study_id=study_id, db=db, tab="lab",
            visit_name=evidence["visit"],
        )
        item["evidence_snapshot"] = evidence
        items.append(item)

    site_cmp = safety_engine.compute_site_ae_compare(db, study_id)
    for site in site_cmp.get("sites") or []:
        sae_a = site.get("sae_anomaly") or {}
        if sae_a.get("reason") == "critical" or (sae_a.get("is_anomaly") and sae_a.get("z_score", 0) >= 2):
            items.append(_item(
                key=f"site-sae-{site.get('site_id')}",
                category="safety",
                rule_code="site_sae_outlier",
                severity="critical" if sae_a.get("reason") == "critical" else "warning",
                title=f"中心 {site.get('site_name')} SAE 发生率偏离总体",
                evidence=f"SAE {site.get('sae_rate')}%，z={sae_a.get('z_score')}",
                action="打开分中心森林图，核对评估偏倚或人群差异",
                subject=None,
                study_id=study_id,
                db=db,
                tab="safety",
            ))

    from app.services.query_service import handled_hashes, signal_hash, draft_wording

    handled = handled_hashes(db, study_id)
    pending = [it for it in items if signal_hash(it["id"]) not in handled]
    for it in pending:
        it["draft_wording"] = draft_wording(it)

    counts: dict[str, int] = {}
    for it in pending:
        counts[it["severity"]] = counts.get(it["severity"], 0) + 1
        counts[it["category"]] = counts.get(it["category"], 0) + 1

    pending.sort(key=lambda x: (0 if x["severity"] == "critical" else 1, x["category"], x.get("subject_number") or ""))
    return {
        "study_id": study_id,
        "blind_status": study.blind_status.value if study.blind_status else None,
        "aesi_term_count": len(aesi_terms),
        "item_count": len(pending),
        "handled_count": len(items) - len(pending),
        "counts": counts,
        "items": pending,
    }
