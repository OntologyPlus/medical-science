"""Authenticated controlled tasks, review, source classification and rule governance."""
import asyncio
from datetime import datetime
import json
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db, SessionLocal
from app.models.agent_runtime import AgentRun, AgentEvent, AgentReview, ClinicalRulePackage, AgentSchedule
from app.models.ai_call_record import AiCallRecord
from app.models.document import Document
from app.models.monitoring import Subject, AdverseEvent, Study
from app.models.user import User, RoleEnum
from app.models.access_control import ObjectACL
from app.routers.auth import _get_current_user
from app.services.security_scope import require_scope, assert_scope_object
from app.services.agent_runtime import create_run, event, KINDS, TERMINAL
from app.services.controlled_tools import ToolInput, digest
from app.services.blind_service import apply_safety_visibility

router = APIRouter(prefix="/api/agent", tags=["controlled-agent"])


@router.get("/scopes")
def scopes(db: Session = Depends(get_db)):
    from app.models.notebook import Notebook
    from app.models.monitoring import Study
    return {"notebooks": [{"id": n.id, "name": n.name} for n in db.query(Notebook)],
            "studies": [{"id": s.id, "name": s.name} for s in db.query(Study)]}


@router.get("/documents")
def source_documents(notebook_id: int, db: Session = Depends(get_db)):
    assert_scope_object("notebook", notebook_id)
    return [{"id": d.id, "filename": d.filename, "classification": d.classification,
             "approved_for_ai": d.approved_for_ai, "study_id": d.study_id} for d in db.query(Document).filter_by(notebook_id=notebook_id)]


@router.post("/tfls/{tfl_id}/register")
def register_tfl(tfl_id: int, db: Session = Depends(get_db)):
    from app.models.writing import TFLDocument
    from app.services.controlled_tools import tfl_digest
    tfl = db.query(TFLDocument).filter_by(id=tfl_id).first()
    if tfl is None:
        raise HTTPException(404, "TFL not found")
    assert_scope_object("notebook", tfl.notebook_id, True)
    source = db.query(Document).filter_by(notebook_id=tfl.notebook_id, doc_category=f"tfl:{tfl.id}").first()
    h = tfl_digest(tfl)
    if source is None:
        source = Document(notebook_id=tfl.notebook_id, filename=tfl.tfl_number, doc_category=f"tfl:{tfl.id}", content_hash=h, approved_for_ai=False, classification="unclassified")
        db.add(source)
    elif source.content_hash != h:
        source.content_hash = h; source.approved_for_ai = False; source.approved_content_hash = None
    db.commit()
    return {"document_id": source.id, "requires_classification": not source.approved_for_ai}


@router.post("/documents/{document_id}/reindex")
def reindex_source(document_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter_by(id=document_id).first()
    if doc is None:
        raise HTTPException(404, "Document not found")
    assert_scope_object("notebook", doc.notebook_id, True)
    from app.services.document_service import document_service
    if not document_service.reindex_document(db, doc.id):
        raise HTTPException(409, "Reindex failed; check controlled source file and search service")
    return {"id": doc.id, "approved_for_ai": doc.approved_for_ai, "content_hash": doc.content_hash}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RunCreate(StrictBody):
    kind: Literal["knowledge", "competitor", "monitoring", "csr"]
    scope_id: int = Field(gt=0)
    question: str = Field(default="", max_length=4000)
    nct_ids: list[str] = Field(default_factory=list, max_length=20)
    tfl_id: int | None = Field(default=None, gt=0)


class ReviewBody(StrictBody):
    outcome: Literal["approve", "reject"]
    purpose: Literal["general", "medical", "statistical"] = "general"
    reason: str = Field(min_length=1, max_length=4000)
    expected_output_hash: str = Field(min_length=64, max_length=64)


def authorized_run(db, run_id):
    run = db.query(AgentRun).filter_by(id=run_id).first()
    if run is None:
        raise HTTPException(404, "Run not found")
    scope = require_scope()
    assert_scope_object(run.scope_type, run.scope_id)
    if run.actor_id != scope.user_id and not (scope.admin or "writing:approve" in scope.permissions or "safety:approve" in scope.permissions):
        raise HTTPException(403, "Run is private to its actor and authorized reviewers")
    if run.output and run.output.get("sources"):
        from app.services.evidence_service import validate_source_access
        try:
            validate_source_access(db, run.output["sources"])
        except PermissionError:
            raise HTTPException(403, "Source permission, version or approval changed")
    return run


def serialize_run(db, run):
    output = run.output
    if run.kind == "monitoring" and output:
        stats = output["statistics"]
        if stats.get("group_visibility") != "pooled_only":
            user = db.get(User, require_scope().user_id)
            study = db.get(Study, run.scope_id)
            output = {**output, "statistics": apply_safety_visibility(stats, user, study)}
    return {"id": run.id, "kind": run.kind, "scope_id": run.scope_id, "scope_type": run.scope_type,
            "actor_id": run.actor_id, "status": run.status, "input": run.input, "context": run.context,
            "output": output, "error": run.error, "created_at": run.created_at, "deadline": run.deadline}


@router.post("/runs", status_code=202)
def submit(body: RunCreate, idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=8, max_length=128), db: Session = Depends(get_db)):
    data = body.model_dump(exclude={"kind", "scope_id"})
    return serialize_run(db, create_run(db, body.kind, body.scope_id, data, idempotency_key))


@router.get("/runs")
def runs(db: Session = Depends(get_db)):
    scope = require_scope()
    rows = db.query(AgentRun).order_by(AgentRun.created_at.desc()).limit(200).all()
    result = []
    for run in rows:
        try:
            authorized_run(db, run.id)
            result.append(serialize_run(db, run))
        except HTTPException:
            continue
    return result


@router.get("/runs/{run_id}")
def detail(run_id: str, db: Session = Depends(get_db)):
    run = authorized_run(db, run_id)
    return {**serialize_run(db, run), "events": [{"id": e.id, "type": e.type, "data": e.data, "created_at": e.created_at} for e in db.query(AgentEvent).filter_by(run_id=run_id).order_by(AgentEvent.id)],
            "reviews": [{"reviewer_id": r.reviewer_id, "outcome": r.outcome, "reason": r.reason, "created_at": r.created_at} for r in db.query(AgentReview).filter_by(run_id=run_id)]}


@router.post("/runs/{run_id}/cancel")
def cancel(run_id: str, db: Session = Depends(get_db)):
    run = authorized_run(db, run_id)
    run = db.query(AgentRun).filter_by(id=run_id).populate_existing().with_for_update().one()
    if run.actor_id != require_scope().user_id and not require_scope().admin:
        raise HTTPException(403, "Only actor or administrator can cancel")
    if run.status not in TERMINAL:
        run.status = "CANCELLED"; run.lease_owner = None; run.lease_until = None
        event(db, run, "CANCELLED"); db.commit()
    return serialize_run(db, run)


@router.post("/runs/{run_id}/review")
def review(run_id: str, body: ReviewBody, db: Session = Depends(get_db)):
    run = authorized_run(db, run_id)
    # Lock the current row, not an earlier repeatable-read snapshot.
    run = db.query(AgentRun).filter_by(id=run_id).populate_existing().with_for_update().one()
    scope = require_scope()
    if run.actor_id == scope.user_id:
        raise HTTPException(403, "Independent review required")
    required = "safety:approve" if run.kind == "monitoring" else "writing:approve"
    if required not in scope.permissions:
        raise HTTPException(403, required+" required")
    if run.status != "WAITING_REVIEW" or not run.output or run.output.get("output_hash") != body.expected_output_hash:
        raise HTTPException(409, "Run status or output changed")
    actual = digest({k: v for k, v in run.output.items() if k != "output_hash"})
    if actual != body.expected_output_hash:
        raise HTTPException(409, "Output integrity check failed")
    if body.outcome == "approve" and any(not c.get("checks_passed") for c in run.output.get("claims", [])):
        raise HTTPException(409, "Unsupported claims must be corrected in a new run")
    prior = db.query(AgentReview).filter_by(run_id=run_id).all()
    if any(r.reviewer_id == scope.user_id for r in prior):
        raise HTTPException(409, "Reviewer has already acted")
    db.add(AgentReview(run_id=run_id, reviewer_id=scope.user_id, outcome=body.outcome+":"+body.purpose,
                       reason=body.reason.strip(), output_hash=actual))
    if body.outcome == "reject":
        run.status = "REJECTED"
    elif run.kind == "csr":
        purposes = {r.outcome.split(":")[-1] for r in prior if r.outcome.startswith("approve:")} | {body.purpose}
        if {"medical", "statistical"}.issubset(purposes):
            run.status = "SUCCEEDED"
    else:
        run.status = "SUCCEEDED"
    event(db, run, "REVIEWED", {"outcome": body.outcome, "purpose": body.purpose, "reviewer_id": scope.user_id})
    db.commit()
    return serialize_run(db, run)


@router.get("/runs/{run_id}/events")
async def events(run_id: str, request: Request, after: int = 0, db: Session = Depends(get_db)):
    authorized_run(db, run_id)
    async def stream():
        cursor = after
        while not await request.is_disconnected():
            # Reauthenticate/re-authorize on every poll; revoked access stops the stream.
            with SessionLocal() as fresh:
                user = fresh.query(User).filter_by(id=require_scope().user_id, is_active=True).first()
                if not user:
                    return
                from app.services.security_scope import build_scope, current_scope
                token = current_scope.set(build_scope(fresh, user))
                try:
                    run = authorized_run(fresh, run_id)
                    rows = fresh.query(AgentEvent).filter(AgentEvent.run_id == run_id, AgentEvent.id > cursor).order_by(AgentEvent.id).limit(100).all()
                    for row in rows:
                        cursor = row.id
                        yield f"id: {row.id}\ndata: {json.dumps({'type': row.type, 'data': row.data}, ensure_ascii=False)}\n\n"
                    if run.status in TERMINAL or run.status == "WAITING_REVIEW":
                        return
                except HTTPException:
                    return
                finally:
                    current_scope.reset(token)
            yield ": heartbeat\n\n"
            await asyncio.sleep(2)
    return StreamingResponse(stream(), media_type="text/event-stream")


class ClassificationBody(StrictBody):
    classification: Literal["general", "clinical_blinded", "clinical_unblinded", "unclassified"]
    study_id: int | None = Field(default=None, gt=0)
    approved_for_ai: bool = False


@router.put("/documents/{document_id}/classification")
def classify_document(document_id: int, body: ClassificationBody, db: Session = Depends(get_db)):
    doc = db.query(Document).filter_by(id=document_id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    assert_scope_object("notebook", doc.notebook_id)
    if "writing:approve" not in require_scope().permissions and "safety:approve" not in require_scope().permissions:
        raise HTTPException(403, "Source classification requires a reviewer")
    if body.classification.startswith("clinical"):
        if body.study_id is None:
            raise HTTPException(422, "Clinical source requires study_id")
        assert_scope_object("study", body.study_id)
    if body.classification == "clinical_unblinded" and body.study_id not in require_scope().unblinded_studies:
        raise HTTPException(403, "Explicit study unblinding grant required")
    if body.approved_for_ai and (body.classification == "unclassified" or not doc.content_hash):
        raise HTTPException(422, "Classified content hash required")
    if body.approved_for_ai and doc.file_path:
        from pathlib import Path
        import hashlib
        from app.config import settings
        path = Path(doc.file_path).resolve()
        if not path.is_relative_to(Path(settings.upload_dir).resolve()) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != doc.content_hash:
            raise HTTPException(409, "Source bytes changed or legacy hash detected; reindex before approval")
    doc.classification = body.classification; doc.study_id = body.study_id
    doc.approved_for_ai = body.approved_for_ai
    doc.approved_content_hash = doc.content_hash if body.approved_for_ai else None
    from app.services.decision_service import decision_service
    decision_service.record_decision(db, category="source_classification", scenario=f"document:{doc.id}",
        reasoning="Reviewed source classification and AI eligibility", outcome=body.classification,
        target_type="document", target_id=doc.id, extra={**body.model_dump(), "content_hash": doc.content_hash, "actor_id": require_scope().user_id}, auto_commit=False)
    db.commit()
    return {"id": doc.id, **body.model_dump()}


class MonitoringRuleSource(StrictBody):
    document: str = Field(min_length=1, max_length=200)
    version: str = Field(min_length=1, max_length=64)
    section: str = Field(min_length=1, max_length=150)
    quote: str = Field(min_length=1, max_length=1000)


class VisitWindowRule(StrictBody):
    study_day: int | None = Field(None, ge=1, le=3650)
    days_before: int = Field(ge=0, le=365)
    days_after: int = Field(ge=0, le=365)
    sources: list[MonitoringRuleSource] = Field(min_length=1)
    adopted_basis: str | None = Field(None, max_length=1000)


class RulesBody(StrictBody):
    version: str = Field(min_length=1, max_length=64)
    post_treatment_days: int = Field(ge=0, le=365)
    protocol_version: str = Field(min_length=1, max_length=100)
    ctcae_version: str = Field(min_length=1, max_length=30)
    meddra_version: str = Field(min_length=1, max_length=30)
    baseline_visit_names: list[str] = Field(default_factory=lambda: ["基线", "BASELINE", "V0"])
    baseline_visit_numbers: list[int] = Field(default_factory=lambda: [0])
    baseline_fallback_to_first_visit: bool = False
    trae_relationships: list[str] = Field(default_factory=lambda: ["definite", "probable", "possible"])
    efficacy_alerts_enabled: bool = False
    efficacy_alert_pct_threshold: float = Field(50, ge=1, le=500)
    efficacy_alert_consecutive_visits: int = Field(2, ge=2, le=10)
    rule_sources: dict[str, list[MonitoringRuleSource]] = Field(default_factory=dict)
    visit_windows: dict[str, VisitWindowRule] = Field(default_factory=dict)


@router.post("/studies/{study_id}/rules")
def propose_rules(study_id: int, body: RulesBody, db: Session = Depends(get_db)):
    assert_scope_object("study", study_id, True)
    row = ClinicalRulePackage(study_id=study_id, version=body.version, definition=body.model_dump(), author_id=require_scope().user_id)
    db.add(row); db.commit()
    return {"id": row.id, "version": row.version, "active": False}


@router.get("/studies/{study_id}/rules")
def list_rules(study_id: int, db: Session = Depends(get_db)):
    assert_scope_object("study", study_id)
    return [{"id": r.id, "version": r.version, "definition": r.definition, "active": r.active, "author_id": r.author_id, "approved_by": r.approved_by} for r in db.query(ClinicalRulePackage).filter_by(study_id=study_id)]


@router.post("/studies/{study_id}/rules/{rule_id}/approve")
def approve_rules(study_id: int, rule_id: int, db: Session = Depends(get_db)):
    assert_scope_object("study", study_id, True)
    row = db.query(ClinicalRulePackage).filter_by(id=rule_id, study_id=study_id).with_for_update().first()
    if not row:
        raise HTTPException(404, "Rule package not found")
    if row.author_id == require_scope().user_id or "safety:approve" not in require_scope().permissions:
        raise HTTPException(403, "Independent medical approver required")
    for old in db.query(ClinicalRulePackage).filter_by(study_id=study_id, active=True).with_for_update():
        old.active = False
    row.active = True; row.approved_by = require_scope().user_id; row.approved_at = datetime.utcnow()
    db.commit()
    return {"id": row.id, "active": True}


class ExposureBody(StrictBody):
    first_dose_date: datetime
    last_dose_date: datetime | None = None


@router.put("/studies/{study_id}/subjects/{subject_id}/exposure")
def update_exposure(study_id: int, subject_id: int, body: ExposureBody, db: Session = Depends(get_db)):
    assert_scope_object("study", study_id, True)
    row = db.query(Subject).filter_by(id=subject_id, study_id=study_id).first()
    if not row:
        raise HTTPException(404, "Subject not found")
    from datetime import timezone
    def utc(value):
        return value.astimezone(timezone.utc).replace(tzinfo=None) if value and value.tzinfo else value
    row.first_dose_date = utc(body.first_dose_date)
    row.last_dose_date = utc(body.last_dose_date)
    if row.last_dose_date and row.last_dose_date < row.first_dose_date:
        raise HTTPException(422, "Last dose precedes first dose")
    db.commit()
    return {"id": row.id, **body.model_dump()}


class StudyGrant(StrictBody):
    user_id: int = Field(gt=0)
    permission: Literal["read", "write", "unblind"]
    reason: str = Field(min_length=1, max_length=1000)
    expires_at: datetime | None = None


@router.post("/studies/{study_id}/grants")
def grant_study(study_id: int, body: StudyGrant, db: Session = Depends(get_db)):
    if not require_scope().admin:
        raise HTTPException(403, "Administrator required")
    assert_scope_object("study", study_id)
    if db.query(User).filter_by(id=body.user_id, is_active=True).first() is None:
        raise HTTPException(404, "Active grantee not found")
    from datetime import timezone
    expiry = body.expires_at.astimezone(timezone.utc).replace(tzinfo=None) if body.expires_at and body.expires_at.tzinfo else body.expires_at
    if expiry and expiry <= datetime.utcnow():
        raise HTTPException(422, "Grant expiry must be in the future")
    row = ObjectACL(object_type="study", object_id=study_id, permission=body.permission, user_id=body.user_id,
                    granted_by=require_scope().user_id, expires_at=expiry)
    db.add(row); db.flush()
    from app.services.decision_service import decision_service
    decision_service.record_decision(db, category="study_access", scenario=f"study:{study_id}",
        reasoning=body.reason, outcome="grant:"+body.permission, target_type="study", target_id=study_id,
        extra={"actor_id": require_scope().user_id, "user_id": body.user_id, "grant_id": row.id, "expires_at": expiry.isoformat() if expiry else None}, auto_commit=False)
    db.commit()
    return {"id": row.id, "reason": body.reason}


@router.delete("/grants/{grant_id}")
def revoke_grant(grant_id: int, db: Session = Depends(get_db)):
    if not require_scope().admin:
        raise HTTPException(403, "Administrator required")
    row = db.query(ObjectACL).filter_by(id=grant_id).first()
    if not row:
        raise HTTPException(404, "Grant not found")
    from app.services.decision_service import decision_service
    decision_service.record_decision(db, category="study_access", scenario=f"study:{row.object_id}",
        reasoning="Administrator revoked study grant", outcome="revoke:"+row.permission, target_type="study", target_id=row.object_id,
        extra={"actor_id": require_scope().user_id, "user_id": row.user_id, "grant_id": row.id}, auto_commit=False)
    db.delete(row); db.commit()
    return {"revoked": grant_id}


class ScheduleBody(RunCreate):
    interval_hours: int = Field(ge=1, le=8760)
    next_due: datetime


@router.post("/schedules")
def schedule(body: ScheduleBody, db: Session = Depends(get_db)):
    scope_type, _ = KINDS[body.kind]
    assert_scope_object(scope_type, body.scope_id)
    permission = {"knowledge": "knowledge:read", "competitor": "competitor:read", "monitoring": "study:read", "csr": "writing:write"}[body.kind]
    if permission not in require_scope().permissions:
        raise HTTPException(403, permission+" required")
    from datetime import timezone
    next_due = body.next_due.astimezone(timezone.utc).replace(tzinfo=None) if body.next_due.tzinfo else body.next_due
    row = AgentSchedule(actor_id=require_scope().user_id, kind=body.kind, scope_type=scope_type,
        scope_id=body.scope_id, input=body.model_dump(exclude={"kind", "scope_id", "interval_hours", "next_due"}),
        interval_hours=body.interval_hours, next_due=next_due)
    db.add(row); db.commit()
    return {"id": row.id, "enabled": True}


@router.get("/schedules")
def list_schedules(db: Session = Depends(get_db)):
    return [{"id": s.id, "kind": s.kind, "scope_id": s.scope_id, "interval_hours": s.interval_hours,
             "next_due": s.next_due, "enabled": s.enabled} for s in db.query(AgentSchedule).filter_by(actor_id=require_scope().user_id)]


@router.delete("/schedules/{schedule_id}")
def disable_schedule(schedule_id: int, db: Session = Depends(get_db)):
    row = db.query(AgentSchedule).filter_by(id=schedule_id, actor_id=require_scope().user_id).with_for_update().first()
    if row is None:
        raise HTTPException(404, "Schedule not found")
    row.enabled = False; db.commit()
    return {"id": row.id, "enabled": False}


@router.get("/metrics")
def metrics(db: Session = Depends(get_db)):
    scope = require_scope()
    calls = db.query(AiCallRecord).filter(AiCallRecord.created_by == scope.user_id).all()
    latencies = sorted(c.latency_ms for c in calls if c.latency_ms is not None)
    import math
    tasks = db.query(AgentRun).filter_by(actor_id=scope.user_id).all()
    return {"calls": len(calls), "input_tokens": sum(c.input_tokens or 0 for c in calls),
            "output_tokens": sum(c.output_tokens or 0 for c in calls), "priced_calls": sum(c.cost is not None for c in calls),
            "cost": sum(c.cost or 0 for c in calls), "failed_calls": sum(c.status == "FAILED" for c in calls),
            "cost_currency": sorted({c.cost_currency for c in calls if c.cost is not None and c.cost_currency}),
            "p95_latency_ms": latencies[max(0, math.ceil(len(latencies)*.95)-1)] if latencies else None,
            "tasks": len(tasks), "accepted_tasks": sum(r.status == "SUCCEEDED" for r in tasks)}
