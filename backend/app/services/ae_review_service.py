"""AE 记录级审阅与 Listing 组装。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session
from app.models.agent_runtime import ClinicalRulePackage

from app.models.monitoring import (
    AdverseEvent,
    AeReviewRecord,
    AeReviewStatus,
    EdcImportBatch,
    MonitorQuery,
    Subject,
)
from app.services.monitoring_rules import exposure_end, exposure_start


def study_day(onset: Optional[datetime], first_dose: Optional[datetime], precision: str | None) -> Optional[int]:
    if not onset or not first_dose:
        return None
    if (precision or "day") != "day":
        return None
    return (onset.date() - first_dose.date()).days + 1


def latest_reviews(
    db: Session,
    versions: dict[int, tuple[str | None, int | None]],
    through_batch_id: int | None = None,
) -> dict[int, AeReviewRecord]:
    if not versions:
        return {}
    rows = (
        db.query(AeReviewRecord)
        .filter(AeReviewRecord.ae_id.in_(versions))
        .order_by(AeReviewRecord.created_at.desc(), AeReviewRecord.id.desc())
        .all()
    )
    out: dict[int, AeReviewRecord] = {}
    for row in rows:
        if row.ae_id in out:
            continue
        version, first_batch = versions[row.ae_id]
        review_batch = row.import_batch_id
        if row.record_version != (version or f"ae-{row.ae_id}"):
            continue
        if first_batch is not None and (review_batch is None or review_batch < first_batch):
            continue
        if through_batch_id is not None and review_batch is not None and review_batch > through_batch_id:
            continue
        out[row.ae_id] = row
    return out


def open_queries_by_ae(
    db: Session, study_id: int, ae_ids: list[int], through_batch_id: int | None = None,
) -> dict[int, list[dict]]:
    if not ae_ids:
        return {}
    from app.services.query_service import query_actions

    query = db.query(MonitorQuery).filter(MonitorQuery.study_id == study_id, MonitorQuery.source_ae_id.in_(ae_ids))
    if through_batch_id is not None:
        query = query.filter(or_(
            MonitorQuery.import_batch_id.is_(None), MonitorQuery.import_batch_id <= through_batch_id,
        ))
    rows = query.order_by(MonitorQuery.created_at.desc()).all()
    history = query_actions(db, study_id, [row.id for row in rows], through_batch_id) if through_batch_id is not None else {}
    out: dict[int, list[dict]] = {}
    for row in rows:
        actions = history.get(row.id)
        out.setdefault(row.source_ae_id, []).append({
            "id": row.id,
            "status": actions[-1]["status"] if actions else row.status,
            "external_query_number": row.external_query_number,
            "title": row.title,
            "record_version": row.record_version,
            "import_batch_id": row.import_batch_id,
        })
    return out


def list_study_aes(
    db: Session,
    study_id: int,
    *,
    soc: Optional[str] = None,
    grade: Optional[int] = None,
    serious: Optional[bool] = None,
    change_status: Optional[str] = None,
    review_status: Optional[str] = None,
    batch_id: Optional[int] = None,
    include_deleted: bool = False,
) -> dict:
    latest_batch = find_edc_batch(db, study_id)
    batch = None
    if batch_id is not None:
        batch = find_edc_batch(db, study_id, batch_id)
    elif not include_deleted:
        batch = latest_batch
    rows = batch.safety_snapshot["items"] if batch else [
        _listing_row(ae, subj, exposure_start(subj))
        for ae, subj in _study_ae_rows(db, study_id, include_deleted)
    ]
    versions = {row["id"]: (row["content_hash"], row["import_batch_id"]) for row in rows}
    reviews = latest_reviews(db, versions, batch_id)
    queries = open_queries_by_ae(db, study_id, list(versions), batch_id)
    items = []
    for row in rows:
        if not _matches_listing(row, soc, grade, serious, change_status):
            continue
        review = reviews.get(row["id"])
        current_review = review.status if review else AeReviewStatus.pending.value
        if review_status and current_review != review_status:
            continue
        items.append({
            **row,
            "review_status": current_review,
            "review_conclusion": review.conclusion if review else None,
            "reviewed_at": review.created_at.isoformat() if review and review.created_at else None,
            "reviewed_by": review.reviewed_by if review else None,
            "queries": [item for item in queries.get(row["id"], []) if item["record_version"] == row["record_version"]],
        })
    pending = sum(1 for item in items if item["review_status"] == "pending")
    changed = sum(1 for item in items if item["change_status"] in ("new", "revised"))
    return {
        "study_id": study_id,
        "items": items,
        "total": len(items),
        "pending_review_count": pending,
        "changed_count": changed,
        "batch_id": batch.id if batch else None,
        "batch_label": batch.batch_label if batch else None,
        "batch_cutoff": batch.safety_snapshot["cutoff"] if batch else None,
        "latest_batch_id": latest_batch.id if latest_batch else None,
        "latest_batch_label": latest_batch.batch_label if latest_batch else None,
        "latest_batch_cutoff": latest_batch.business_cutoff.isoformat() if latest_batch and latest_batch.business_cutoff else None,
    }


def _matches_listing(row, soc, grade, serious, change_status):
    if soc and soc.casefold() not in (row["meddra_soc"] or "").casefold():
        return False
    if grade is not None and row["severity_grade"] != grade:
        return False
    if serious is not None and row["is_sae"] != serious:
        return False
    if change_status == "changed":
        return row["change_status"] in ("new", "revised")
    return not change_status or row["change_status"] == change_status


def _study_ae_rows(db: Session, study_id: int, include_deleted: bool = False):
    query = db.query(AdverseEvent, Subject).join(Subject).filter(Subject.study_id == study_id)
    if not include_deleted:
        query = query.filter(AdverseEvent.deleted_at.is_(None))
    return query.order_by(AdverseEvent.onset_date.desc(), AdverseEvent.id.desc()).all()


def _listing_row(ae, subj, first_dose):
    return {
        "id": ae.id,
        "subject_id": ae.subject_id,
        "subject_number": subj.subject_number,
        "arm_group": subj.arm_group,
        "ae_name": ae.ae_name,
        "meddra_soc": ae.meddra_soc,
        "meddra_pt": ae.meddra_pt,
        "onset_date": ae.onset_date.isoformat() if ae.onset_date else None,
        "worsened_at": ae.worsened_at.isoformat() if ae.worsened_at else None,
        "end_date": ae.end_date.isoformat() if ae.end_date else None,
        "severity_grade": int(ae.severity_grade.value) if ae.severity_grade else None,
        "is_sae": ae.is_sae,
        "is_aesi": ae.is_aesi,
        "relationship": ae.relationship.value if ae.relationship else None,
        "action_taken": ae.action_taken,
        "outcome": ae.outcome,
        "serious_criteria": ae.serious_criteria,
        "source_record_id": ae.source_record_id,
        "content_hash": ae.content_hash,
        "record_version": ae.content_hash or f"ae-{ae.id}",
        "change_status": ae.change_status,
        "import_batch_id": ae.import_batch_id,
        "last_seen_batch_id": ae.last_seen_batch_id,
        "study_day": study_day(ae.onset_date, first_dose, ae.onset_precision),
        "onset_precision": ae.onset_precision,
        "deleted_at": ae.deleted_at.isoformat() if ae.deleted_at else None,
    }


def find_edc_batch(db: Session, study_id: int, batch_id: int | None = None):
    query = db.query(EdcImportBatch).filter_by(study_id=study_id)
    if batch_id is None:
        return query.order_by(EdcImportBatch.id.desc()).first()
    batch = query.filter_by(id=batch_id).first()
    if batch is None:
        raise ValueError("该研究的指定 EDC 批次不存在")
    return batch


def capture_batch_snapshot(db: Session, batch: EdcImportBatch):
    study_id = batch.study_id
    cutoff = batch.business_cutoff or batch.created_at
    rule = db.query(ClinicalRulePackage).filter_by(study_id=study_id, active=True).first()
    subjects = db.query(Subject).filter_by(study_id=study_id).order_by(Subject.id).all()
    starts = {subject.id: exposure_start(subject) for subject in subjects}
    ends = {subject.id: exposure_end(subject) for subject in subjects}
    return {
        "cutoff": cutoff.isoformat(),
        "rule": {"version": rule.version, "definition": rule.definition} if rule else None,
        "subjects": [
            {"id": s.id, "site_id": s.site_id, "arm_group": s.arm_group,
             "first_dose": starts[s.id].isoformat() if starts[s.id] else None,
             "last_dose": ends[s.id].isoformat() if ends[s.id] and ends[s.id] <= cutoff else None}
            for s in subjects
        ],
        "items": [
            _listing_row(ae, subj, starts[subj.id])
            for ae, subj in _study_ae_rows(db, study_id)
            if ae.onset_date is None or ae.onset_date <= cutoff
        ],
    }


def submit_review(
    db: Session,
    study_id: int,
    ae_id: int,
    user_id: Optional[int],
    *,
    conclusion: Optional[str],
    status: str = "reviewed",
) -> dict:
    ae = (
        db.query(AdverseEvent)
        .join(Subject)
        .filter(AdverseEvent.id == ae_id, Subject.study_id == study_id, AdverseEvent.deleted_at.is_(None))
        .first()
    )
    if not ae:
        raise ValueError("AE 不存在")
    if status not in {s.value for s in AeReviewStatus}:
        raise ValueError("无效的审阅状态")
    batch = find_edc_batch(db, study_id)
    row = AeReviewRecord(
        study_id=study_id,
        ae_id=ae.id,
        record_version=ae.content_hash or f"ae-{ae.id}",
        status=status,
        conclusion=(conclusion or "").strip() or None,
        reviewed_by=user_id,
        import_batch_id=batch.id if batch else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "ae_id": row.ae_id,
        "status": row.status,
        "conclusion": row.conclusion,
        "record_version": row.record_version,
        "reviewed_by": row.reviewed_by,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def list_batches(db: Session, study_id: int) -> list[dict]:
    rows = (
        db.query(EdcImportBatch)
        .filter(EdcImportBatch.study_id == study_id)
        .order_by(EdcImportBatch.created_at.desc(), EdcImportBatch.id.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "batch_label": r.batch_label,
            "source_filename": r.source_filename,
            "business_cutoff": r.business_cutoff.isoformat() if r.business_cutoff else None,
            "import_mode": r.import_mode,
            "file_hash": r.file_hash,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "created_by": r.created_by,
        }
        for r in rows
    ]
