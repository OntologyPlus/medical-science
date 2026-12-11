from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.rbac import require_permission
from app.models.user import User
from app.schemas.governance import (
    ConflictResolve,
    DecisionCreate,
    DecisionLinkCreate,
    SourceRegister,
    TemporalFactCreate,
)
from app.services.bitemporal_service import bitemporal_service
from app.services.conflict_service import conflict_service
from app.services.decision_service import decision_service
from app.services.graph_store import graph_store
from app.services.provenance_service import provenance_service
from app.services.wiki_processor import wiki_processor

router = APIRouter(
    prefix="/api/governance",
    tags=["governance"],
    dependencies=[Depends(require_permission("study:read"))],
)


@router.post("/decisions", status_code=201)
def record_decision(
    data: DecisionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("study:write")),
):
    try:
        return decision_service.record_decision(db, agent_id=user.id, **data.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/decisions")
def list_decisions(
    category: Optional[str] = None,
    study_id: Optional[int] = None,
    target_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    items, total = decision_service.list_decisions(
        db, category=category, study_id=study_id, target_type=target_type,
        page=page, page_size=page_size,
    )
    return {"items": items, "total": total}


@router.get("/decisions/similar")
def similar_decisions(q: str = Query(..., min_length=1), limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db)):
    return decision_service.find_similar_decisions(db, q, limit=limit)


@router.get("/decisions/{decision_id}")
def get_decision(decision_id: int, db: Session = Depends(get_db)):
    row = decision_service.get_decision(db, decision_id)
    if not row:
        raise HTTPException(status_code=404, detail="决策不存在")
    return row


@router.get("/decisions/{decision_id}/chain")
def decision_chain(decision_id: int, direction: str = Query("upstream"), db: Session = Depends(get_db)):
    if direction not in {"upstream", "downstream"}:
        raise HTTPException(status_code=400, detail="direction 必须为 upstream/downstream")
    return decision_service.trace_decision_chain(db, decision_id, direction=direction)


@router.get("/decisions/{decision_id}/impact")
def decision_impact(decision_id: int, db: Session = Depends(get_db)):
    return decision_service.analyze_decision_impact(db, decision_id)


@router.post("/decision-links", status_code=201)
def add_link(data: DecisionLinkCreate, db: Session = Depends(get_db), user: User = Depends(require_permission("study:write"))):
    try:
        return decision_service.add_causal_relationship(
            db, data.from_decision_id, data.to_decision_id, data.relationship_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/provenance")
def export_provenance(
    operation_log_id: Optional[int] = None,
    decision_id: Optional[int] = None,
    record_hash: Optional[str] = None,
    limit: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return provenance_service.export_bundle(
        db,
        operation_log_id=operation_log_id,
        decision_id=decision_id,
        record_hash=record_hash,
        limit=limit,
    )


@router.get("/sources")
def list_sources(db: Session = Depends(get_db)):
    return conflict_service.list_sources(db)


@router.post("/sources")
def register_source(data: SourceRegister, db: Session = Depends(get_db), user: User = Depends(require_permission("study:write"))):
    return conflict_service.register_source(db, data.name, data.credibility_score, data.display_name)


@router.get("/conflicts")
def list_conflicts(
    status: Optional[str] = None,
    entity_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    items, total = conflict_service.list_conflicts(
        db, status=status, entity_type=entity_type, page=page, page_size=page_size,
    )
    return {"items": items, "total": total}


@router.post("/conflicts/{conflict_id}/resolve")
def resolve_conflict(
    conflict_id: int,
    data: ConflictResolve,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("study:write")),
):
    try:
        return conflict_service.resolve_conflict(
            db, conflict_id, strategy=data.strategy,
            resolved_value=data.resolved_value, resolved_by=user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/temporal-facts", status_code=201)
def set_temporal_fact(
    data: TemporalFactCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("study:write")),
):
    try:
        return bitemporal_service.set_fact(
            db,
            domain=data.domain,
            fact_key=data.fact_key,
            value=data.value,
            valid_from=data.valid_from,
            valid_until=data.valid_until,
            recorded_by=user.id,
            notes=data.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/temporal-facts/state")
def temporal_state(
    domain: str,
    fact_key: str,
    valid_at: Optional[str] = None,
    recorded_at: Optional[str] = None,
    db: Session = Depends(get_db),
):
    from datetime import datetime

    def parse(raw: Optional[str]):
        if not raw:
            return None
        return datetime.fromisoformat(raw)

    try:
        row = bitemporal_service.state_at(
            db, domain, fact_key, valid_at=parse(valid_at), recorded_at=parse(recorded_at),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not row:
        raise HTTPException(status_code=404, detail="该时点没有有效事实")
    return row


@router.get("/temporal-facts")
def temporal_history(domain: str, fact_key: Optional[str] = None, db: Session = Depends(get_db)):
    return bitemporal_service.history(db, domain, fact_key)


@router.get("/graph/{notebook_id}")
def get_graph(notebook_id: int, db: Session = Depends(get_db)):
    return graph_store.load_snapshot(db, notebook_id)


@router.post("/graph/{notebook_id}/analyze")
def analyze_and_persist_graph(
    notebook_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("knowledge:write")),
):
    analysis = wiki_processor.analyze_literature_graph(db, notebook_id)
    if analysis.get("error"):
        raise HTTPException(status_code=400, detail=analysis["error"])
    return {"analysis": analysis, "persisted": graph_store.load_snapshot(db, notebook_id)}
