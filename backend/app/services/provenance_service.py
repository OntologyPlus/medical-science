"""W3C PROV-JSON 导出，与 OperationLog.record_hash 互锚。"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.governance import Decision
from app.models.operation_log import OperationLog
from app.models.user import User

NS = "https://medical-science.local/prov#"


def _entity_id(kind: str, pk: Any) -> str:
    return f"ms:{kind}/{pk}"


class ProvenanceService:
    def export_bundle(
        self,
        db: Session,
        *,
        operation_log_id: Optional[int] = None,
        decision_id: Optional[int] = None,
        record_hash: Optional[str] = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        logs: list[OperationLog] = []
        if operation_log_id:
            row = db.query(OperationLog).filter(OperationLog.id == operation_log_id).first()
            if row:
                logs = [row]
        elif record_hash:
            logs = db.query(OperationLog).filter(OperationLog.record_hash == record_hash).limit(limit).all()
        elif not decision_id:
            logs = (
                db.query(OperationLog)
                .filter(OperationLog.record_hash.isnot(None))
                .order_by(OperationLog.id.desc())
                .limit(limit)
                .all()
            )

        decisions: list[Decision] = []
        if decision_id:
            d = db.query(Decision).filter(Decision.id == decision_id).first()
            if d:
                decisions = [d]
                if d.operation_log_id and not logs:
                    log = db.query(OperationLog).filter(OperationLog.id == d.operation_log_id).first()
                    if log:
                        logs = [log]
        elif logs:
            hashes = [lg.record_hash for lg in logs if lg.record_hash]
            log_ids = [lg.id for lg in logs]
            decisions = (
                db.query(Decision)
                .filter((Decision.record_hash.in_(hashes)) | (Decision.operation_log_id.in_(log_ids)))
                .all()
            )

        return self._to_prov_json(db, logs, decisions)

    def _to_prov_json(self, db: Session, logs: list[OperationLog], decisions: list[Decision]) -> dict[str, Any]:
        entity: dict[str, Any] = {}
        activity: dict[str, Any] = {}
        agent: dict[str, Any] = {}
        was_generated_by: dict[str, Any] = {}
        was_derived_from: dict[str, Any] = {}
        was_associated_with: dict[str, Any] = {}
        used: dict[str, Any] = {}

        user_ids = {lg.user_id for lg in logs if lg.user_id}
        user_ids.update(d.agent_id for d in decisions if d.agent_id)
        users = {}
        if user_ids:
            try:
                users = {u.id: u for u in db.query(User).filter(User.id.in_(user_ids)).all()}
            except Exception:
                users = {}

        for lg in logs:
            eid = _entity_id("operation-log", lg.id)
            aid = _entity_id("activity", lg.id)
            agid = _entity_id("agent", lg.user_id)
            entity[eid] = {
                "prov:type": "ms:AuditRecord",
                "ms:record_hash": lg.record_hash,
                "ms:prev_hash": lg.prev_hash,
                "ms:operation_type": lg.operation_type,
                "ms:target_type": lg.target_type,
                "ms:target_id": lg.target_id,
            }
            activity[aid] = {
                "prov:type": "ms:Operation",
                "prov:startTime": _iso(lg.started_at),
                "prov:endTime": _iso(lg.finished_at or lg.create_time),
                "ms:event_name": lg.event_name,
            }
            user = users.get(lg.user_id)
            agent[agid] = {
                "prov:type": "prov:Person",
                "prov:label": (user.display_name or user.username) if user else str(lg.user_name or lg.user_id),
            }
            was_generated_by[f"gen/{lg.id}"] = {"prov:entity": eid, "prov:activity": aid}
            was_associated_with[f"assoc/{lg.id}"] = {"prov:activity": aid, "prov:agent": agid}
            if lg.prev_hash:
                prev = (
                    db.query(OperationLog)
                    .filter(OperationLog.record_hash == lg.prev_hash)
                    .first()
                )
                if prev:
                    was_derived_from[f"der/{lg.id}"] = {
                        "prov:generatedEntity": eid,
                        "prov:usedEntity": _entity_id("operation-log", prev.id),
                    }

        for dec in decisions:
            eid = _entity_id("decision", dec.id)
            aid = _entity_id("decision-activity", dec.id)
            entity[eid] = {
                "prov:type": "ms:Decision",
                "ms:category": dec.category,
                "ms:outcome": dec.outcome,
                "ms:record_hash": dec.record_hash,
                "ms:confidence": dec.confidence,
            }
            activity[aid] = {
                "prov:type": "ms:Decide",
                "prov:endTime": _iso(dec.created_at),
                "ms:scenario": (dec.scenario or "")[:500],
            }
            was_generated_by[f"gen/decision/{dec.id}"] = {"prov:entity": eid, "prov:activity": aid}
            if dec.agent_id:
                agid = _entity_id("agent", dec.agent_id)
                if agid not in agent:
                    user = users.get(dec.agent_id)
                    agent[agid] = {
                        "prov:type": "prov:Person",
                        "prov:label": (user.display_name or user.username) if user else str(dec.agent_id),
                    }
                was_associated_with[f"assoc/decision/{dec.id}"] = {
                    "prov:activity": aid, "prov:agent": agid,
                }
            if dec.operation_log_id:
                used[f"used/decision/{dec.id}"] = {
                    "prov:activity": aid,
                    "prov:entity": _entity_id("operation-log", dec.operation_log_id),
                }
                was_derived_from[f"der/decision/{dec.id}"] = {
                    "prov:generatedEntity": eid,
                    "prov:usedEntity": _entity_id("operation-log", dec.operation_log_id),
                }

        return {
            "prefix": {
                "ms": NS,
                "prov": "http://www.w3.org/ns/prov#",
            },
            "entity": entity,
            "activity": activity,
            "agent": agent,
            "wasGeneratedBy": was_generated_by,
            "wasDerivedFrom": was_derived_from,
            "wasAssociatedWith": was_associated_with,
            "used": used,
        }


def _iso(value) -> Optional[str]:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


provenance_service = ProvenanceService()
