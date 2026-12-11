"""监察 Query 闭环：待办 → 开查询 / 驳回误报 → 中心回复 → 关闭。不物理删除。"""
from __future__ import annotations

import hashlib
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies.audit_context import AuditContext
from app.models.monitoring import AdverseEvent, AeReviewRecord, AeReviewStatus, MonitorQuery, MonitorQueryStatus, Subject
from app.models.operation_log import OperationLog
from app.services.ae_review_service import find_edc_batch
from app.services.operation_log_service import operation_log_service


DOMAIN_BY_CATEGORY = {
    "efficacy": "EG",
    "safety": "AE",
    "pd": "DV",
    "lab": "LB",
}


def signal_hash(signal_ref: str) -> str:
    return hashlib.sha256((signal_ref or "").encode("utf-8")).hexdigest()


def draft_wording(item: dict) -> str:
    subj = item.get("subject_number") or "该受试者"
    evidence = item.get("evidence") or ""
    title = item.get("title") or ""
    rule = item.get("rule_code") or ""
    templates = {
        "prohibited_cm": f"请确认 {subj} 的合并用药记录：{title}。若属实请说明适应症、起止日期及是否已按方案停药；若为录入错误请更正 CM 域。依据：{evidence}",
        "ae_to_sae": f"请确认 {subj} 是否由 AE 升级为 SAE：{title}。请补充首次获知日期、是否已按 24 小时报告，并核对 AE/SAE 页一致性。依据：{evidence}",
        "lab_cs_no_ae": f"请核对 {subj} 实验室 CS 异常是否漏报 AE：{evidence}。请补录 AE 或说明研究者判定为 NCS 的理由。",
        "randomization_violation": f"请解释 {subj} 实际用药与随机分组不符：{title}。请核对应药记录与随机化系统。",
        "aesi": f"请确认 {subj} 的 AESI 随访与处置：{title}。依据：{evidence}",
        "dose_deviation": f"请说明 {subj} 剂量调整原因及是否已记录在暴露页：{title}",
        "visit_window": f"请确认 {subj} 访视超窗原因：{title}",
        "missing_assessment": f"请补充或说明缺失检查：{title}",
        "lab_reference_review": "请核实该条检验记录的参考区间，并按中心原始检验报告补充或更正。",
    }
    return templates.get(rule, f"请就下列监察发现回复：{title}。依据：{evidence}。建议：{item.get('suggested_action') or ''}")


def _to_dict(row: MonitorQuery, subject_number: str | None, actions: list[dict]) -> dict:
    return {
        "id": row.id,
        "study_id": row.study_id,
        "subject_id": row.subject_id,
        "subject_number": subject_number,
        "signal_ref": row.signal_ref,
        "domain": row.domain,
        "visit_name": row.visit_name,
        "rule_code": row.rule_code,
        "title": row.title,
        "evidence": row.evidence,
        "evidence_snapshot": row.evidence_snapshot,
        "wording": row.wording,
        "site_name": row.site_name,
        "status": row.status if isinstance(row.status, str) else (row.status.value if row.status else None),
        "site_response": row.site_response,
        "close_reason": row.close_reason,
        "disposition_reason": row.disposition_reason,
        "source_ae_id": row.source_ae_id,
        "record_version": row.record_version,
        "import_batch_id": row.import_batch_id,
        "external_query_number": row.external_query_number,
        "created_by": row.created_by,
        "updated_by": row.updated_by,
        "actions": actions,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "answered_at": row.answered_at.isoformat() if row.answered_at else None,
        "closed_at": row.closed_at.isoformat() if row.closed_at else None,
    }


def query_actions(
    db: Session, study_id: int, query_ids: list[int], through_batch_id: int | None = None,
) -> dict[int, list[dict]]:
    if not query_ids:
        return {}
    # Scope these logs through their study Query. They have no notebook to authorize against.
    log = OperationLog.__table__.c
    logs = db.execute(
        select(log.id, log.target_id, log.operation_type, log.user_id, log.finished_at, log.after_data)
        .join(MonitorQuery, MonitorQuery.id == log.target_id)
        .where(MonitorQuery.study_id == study_id, log.target_type == "monitor_query",
               log.target_id.in_(query_ids), log.operation_result == "SUCCESS")
        .order_by(log.id)
    ).all()
    actions: dict[int, list[dict]] = {}
    for log in logs:
        batch_id = log.after_data["import_batch_id"]
        if through_batch_id is not None and batch_id is not None and batch_id > through_batch_id:
            continue
        actions.setdefault(log.target_id, []).append({
            "id": log.id,
            "status": log.operation_type,
            "user_id": log.user_id,
            "at": log.finished_at.isoformat() + "Z",
            "import_batch_id": batch_id,
        })
    return actions


def handled_hashes(db: Session, study_id: int) -> set[str]:
    rows = db.query(MonitorQuery.signal_hash).filter(MonitorQuery.study_id == study_id).all()
    return {r[0] for r in rows}


def list_queries(db: Session, study_id: int, status: str | None = None) -> list[dict]:
    q = db.query(MonitorQuery).filter(MonitorQuery.study_id == study_id)
    if status:
        q = q.filter(MonitorQuery.status == status)
    rows = q.order_by(MonitorQuery.created_at.desc()).all()
    subj_ids = [r.subject_id for r in rows if r.subject_id]
    nums = {}
    if subj_ids:
        for s in db.query(Subject).filter(Subject.id.in_(subj_ids)).all():
            nums[s.id] = s.subject_number
    actions = query_actions(db, study_id, [row.id for row in rows])
    return [_to_dict(r, nums.get(r.subject_id), actions.get(r.id, [])) for r in rows]


def create_from_signal(db: Session, study_id: int, item: dict, user_id: int | None, *, dismiss: bool, reason: str | None) -> dict:
    ref = item.get("signal_ref") or item.get("id") or ""
    mapping_review = item.get("mapping_review") is True
    if mapping_review and (not dismiss or not isinstance(ref, str) or not ref.startswith("lab-reference:")):
        raise ValueError("只有检验待办可退回映射复核")
    if isinstance(ref, str) and ref.startswith("lab-reference:"):
        from app.services.monitor_queue import build_monitor_queue
        candidate = next((row for row in build_monitor_queue(db, study_id)["items"] if row["id"] == ref), None)
        if candidate is None:
            raise ValueError("该检验待办已处理或记录已更新，请刷新后复核")
        item = {**candidate, "wording": item.get("wording")}
        batch_id = candidate["evidence_snapshot"]["batch_id"]
    else:
        batch = find_edc_batch(db, study_id)
        batch_id = batch.id if batch else None
        item = {key: value for key, value in item.items() if key != "evidence_snapshot"}
    row = _new_query(db, study_id, item, user_id, dismiss=dismiss, reason=reason, batch_id=batch_id)
    if mapping_review:
        row.status = MonitorQueryStatus.mapping_review.value
    return _commit_action(db, row, user_id, batch_id)


def _new_query(
    db: Session, study_id: int, item: dict, user_id: int | None, *,
    dismiss: bool, reason: str | None, batch_id: int | None,
) -> MonitorQuery:
    ref = (item.get("signal_ref") or item.get("id") or "").strip()
    if not ref:
        raise ValueError("缺少信号标识")
    h = signal_hash(ref)
    existing = (
        db.query(MonitorQuery)
        .filter(MonitorQuery.study_id == study_id, MonitorQuery.signal_hash == h)
        .first()
    )
    if existing:
        raise ValueError("该信号已处理（已开 Query 或已驳回），请到 Query 台查看")
    reason = (reason or "").strip()
    if dismiss and not reason:
        raise ValueError("驳回误报需要填写理由")
    default_title = "驳回信号" if dismiss else "监察 Query"
    wording = None if dismiss else ((item.get("wording") or "").strip() or draft_wording(item))
    row = MonitorQuery(
        study_id=study_id,
        subject_id=item.get("subject_id"),
        signal_hash=h,
        signal_ref=ref[:500],
        domain=DOMAIN_BY_CATEGORY.get(item.get("category") or "", "OT"),
        visit_name=item.get("visit_name"),
        rule_code=item.get("rule_code"),
        title=(item.get("title") or default_title)[:500],
        evidence=item.get("evidence"),
        evidence_snapshot=item.get("evidence_snapshot"),
        wording=wording,
        site_name=item.get("site_name"),
        status=MonitorQueryStatus.dismissed.value if dismiss else MonitorQueryStatus.open.value,
        disposition_reason=reason[:500] if dismiss else None,
        created_by=user_id,
        updated_by=user_id,
        closed_at=datetime.now() if dismiss else None,
        import_batch_id=batch_id,
    )
    db.add(row)
    db.flush()
    return row


def _commit_action(db: Session, row: MonitorQuery, user_id: int | None, batch_id: int | None) -> dict:
    operation_log_service.log_simple(
        db, AuditContext(user_id=user_id or 0, channel="USER" if user_id else "SYSTEM"),
        row.status, resource_type="monitor_query", resource_id=row.id,
        detail={"study_id": row.study_id, "import_batch_id": batch_id}, auto_commit=False,
    )
    db.commit()
    return _query_result(db, row)


def _query_result(db: Session, row: MonitorQuery) -> dict:
    number = None
    if row.subject_id:
        s = db.query(Subject).filter(Subject.id == row.subject_id).first()
        number = s.subject_number if s else None
    return _to_dict(row, number, query_actions(db, row.study_id, [row.id]).get(row.id, []))


def record_site_response(db: Session, study_id: int, query_id: int, text: str, user_id: int | None) -> dict:
    row = db.query(MonitorQuery).filter(MonitorQuery.id == query_id, MonitorQuery.study_id == study_id).first()
    if not row:
        raise ValueError("Query 不存在")
    if row.status not in (MonitorQueryStatus.open.value, MonitorQueryStatus.answered.value):
        raise ValueError("仅开放或已回复的 Query 可登记中心回复")
    body = (text or "").strip()
    if not body:
        raise ValueError("回复不能为空")
    row.site_response = body
    row.status = MonitorQueryStatus.answered.value
    row.answered_at = datetime.now()
    row.updated_by = user_id
    batch = find_edc_batch(db, study_id)
    return _commit_action(db, row, user_id, batch.id if batch else None)


def close_query(db: Session, study_id: int, query_id: int, reason: str, user_id: int | None) -> dict:
    row = db.query(MonitorQuery).filter(MonitorQuery.id == query_id, MonitorQuery.study_id == study_id).first()
    if not row:
        raise ValueError("Query 不存在")
    if row.status in (MonitorQueryStatus.dismissed.value, MonitorQueryStatus.mapping_review.value):
        raise ValueError("该记录是待办处置，没有开放的 Query")
    if row.status == MonitorQueryStatus.closed.value:
        return _query_result(db, row)
    row.status = MonitorQueryStatus.closed.value
    row.close_reason = (reason or "医学监察确认关闭").strip()[:500]
    row.closed_at = datetime.now()
    row.updated_by = user_id
    batch = find_edc_batch(db, study_id)
    return _commit_action(db, row, user_id, batch.id if batch else None)


def create_from_ae(
    db: Session,
    study_id: int,
    ae_id: int,
    user_id: int | None,
    *,
    wording: str | None = None,
    title: str | None = None,
    external_query_number: str | None = None,
) -> dict:
    ae = (
        db.query(AdverseEvent)
        .join(Subject)
        .filter(AdverseEvent.id == ae_id, Subject.study_id == study_id, AdverseEvent.deleted_at.is_(None))
        .first()
    )
    if not ae:
        raise ValueError("AE 不存在")
    subj = db.query(Subject).filter(Subject.id == ae.subject_id).first()
    ref = f"ae:{ae.id}:{ae.content_hash or ae.id}"
    item = {
        "signal_ref": ref,
        "subject_id": ae.subject_id,
        "subject_number": subj.subject_number if subj else None,
        "category": "safety",
        "rule_code": "ae_manual_query",
        "title": title or f"AE 医学疑问：{ae.ae_name}",
        "evidence": (
            f"受试者 {subj.subject_number if subj else ae.subject_id}；"
            f"原文 {ae.ae_name}；PT {ae.meddra_pt or '-'}；"
            f"开始 {ae.onset_date.date() if ae.onset_date else '-'}；"
            f"Grade {ae.severity_grade.value if ae.severity_grade else '-'}；"
            f"SAE={'是' if ae.is_sae else '否'}；"
            f"源记录 {ae.source_record_id or ae.id}；版本 {ae.content_hash or '-'}"
        ),
        "wording": wording,
        "site_name": None,
    }
    batch = find_edc_batch(db, study_id)
    batch_id = batch.id if batch else None
    row = _new_query(db, study_id, item, user_id, dismiss=False, reason=None, batch_id=batch_id)
    row.source_ae_id = ae.id
    row.record_version = ae.content_hash or f"ae-{ae.id}"
    if external_query_number:
        row.external_query_number = external_query_number.strip()[:100]
    db.add(AeReviewRecord(
        study_id=study_id,
        ae_id=ae.id,
        record_version=row.record_version,
        status=AeReviewStatus.queried.value,
        conclusion=f"已开 Query #{row.id}",
        reviewed_by=user_id,
        import_batch_id=batch_id,
    ))
    return _commit_action(db, row, user_id, batch_id)
