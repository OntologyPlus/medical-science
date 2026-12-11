from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.document import Document
from app.models.monitoring import AdverseEvent, MonitorQuery, MonitorQueryStatus, Study, Subject
from app.models.notebook import Notebook
from app.models.pharmacovigilance import SafetySignal, SignalStatus
from app.models.writing import CSR, DocumentStatus, Protocol
from app.services.ae_review_service import latest_reviews
from app.services.security_scope import require_scope

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    scope = require_scope()
    return {
        "notebooks": db.query(Notebook).count(),
        "studies": db.query(Study).count(),
        "documents": db.query(Document).count(),
        "writings": db.query(Protocol).count() + db.query(CSR).count() if "writing:read" in scope.permissions else None,
    }


@router.get("/activities")
def get_activities(db: Session = Depends(get_db)):
    return [
        {"id": study.id, "type": "study", "description": study.name, "timestamp": study.updated_at}
        for study in db.query(Study).order_by(Study.updated_at.desc()).limit(5)
    ]


@router.get("/trend")
def get_trend(days: int = Query(7, ge=1, le=90), db: Session = Depends(get_db)):
    first = date.today() - timedelta(days=days - 1)

    def counts_by_day(model):
        day = func.date(model.created_at)
        rows = db.query(model).with_entities(day, func.count(model.id)).filter(
            model.created_at >= first,
        ).group_by(day).all()
        return {str(day): count for day, count in rows}

    studies = counts_by_day(Study)
    documents = counts_by_day(Document)
    dates = [str(first + timedelta(days=index)) for index in range(days)]
    return [
        {"date": day, "studies": studies.get(day, 0), "documents": documents.get(day, 0)}
        for day in dates
    ]


def _medical_monitor_queue(db: Session) -> dict:
    ae_rows = (
        db.query(AdverseEvent.id, AdverseEvent.is_sae, AdverseEvent.change_status,
                 AdverseEvent.content_hash, AdverseEvent.import_batch_id)
        .join(Subject, AdverseEvent.subject_id == Subject.id)
        .filter(AdverseEvent.deleted_at.is_(None))
        .all()
    )
    reviews = latest_reviews(db, {r.id: (r.content_hash, r.import_batch_id) for r in ae_rows})
    pending_ae = 0
    changed_ae = 0
    new_sae = 0
    for row in ae_rows:
        review = reviews.get(row.id)
        if review is None or review.status == "pending":
            pending_ae += 1
        if row.change_status in ("new", "revised"):
            changed_ae += 1
        if row.is_sae and row.change_status in ("new", "revised"):
            new_sae += 1
    open_queries = db.query(MonitorQuery).filter(
        MonitorQuery.status.in_([MonitorQueryStatus.open.value, MonitorQueryStatus.answered.value])
    ).count()
    studies = [
        {"id": s.id, "name": s.name}
        for s in db.query(Study).order_by(Study.updated_at.desc()).limit(8)
    ]
    return {
        "pending_ae_review_count": pending_ae,
        "changed_ae_count": changed_ae,
        "new_sae_count": new_sae,
        "open_query_count": open_queries,
        "recent_studies": studies,
    }


@router.get("/work-queue")
def get_work_queue(db: Session = Depends(get_db)):
    scope = require_scope()
    drafts = []
    recent_draft_count = None
    high_risk_count = None
    medical = None
    if "writing:read" in scope.permissions:
        recent = date.today() - timedelta(days=29)
        recent_draft_count = 0
        for model, kind in ((Protocol, "protocol"), (CSR, "csr")):
            query = db.query(model).filter(model.status == DocumentStatus.draft, model.generated_at >= recent)
            recent_draft_count += query.count()
            drafts.extend(
                {"id": row.id, "notebook_id": row.notebook_id, "kind": kind, "title": row.title, "created_at": row.generated_at}
                for row in query.order_by(model.generated_at.desc()).limit(5)
            )
        drafts.sort(key=lambda row: row["created_at"], reverse=True)
    if "safety:read" in scope.permissions:
        high_risk_count = db.query(SafetySignal).filter(
            SafetySignal.priority.in_(["high", "critical"]),
            SafetySignal.status.in_([SignalStatus.detected, SignalStatus.under_review, SignalStatus.validated]),
        ).count()
    if "study:read" in scope.permissions:
        medical = _medical_monitor_queue(db)
    return {
        "recent_draft_count": recent_draft_count,
        "high_risk_count": high_risk_count,
        "drafts": drafts[:5],
        "medical": medical,
    }
