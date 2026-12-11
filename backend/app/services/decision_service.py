"""决策记录，存 MySQL。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.governance import Decision, DecisionLink

LINK_TYPES = ("CAUSED", "INFLUENCED", "PRECEDENT_FOR")


def _to_dict(row: Decision) -> dict[str, Any]:
    return {
        "id": row.id,
        "category": row.category,
        "scenario": row.scenario,
        "reasoning": row.reasoning,
        "outcome": row.outcome,
        "confidence": row.confidence,
        "study_id": row.study_id,
        "subject_id": row.subject_id,
        "target_type": row.target_type,
        "target_id": row.target_id,
        "target_ref": row.target_ref,
        "agent_id": row.agent_id,
        "operation_log_id": row.operation_log_id,
        "record_hash": row.record_hash,
        "extra": row.extra,
        "created_at": row.created_at,
    }


class DecisionService:
    def record_decision(
        self,
        db: Session,
        *,
        category: str,
        scenario: str,
        reasoning: Optional[str],
        outcome: str,
        confidence: Optional[float] = None,
        study_id: Optional[int] = None,
        subject_id: Optional[int] = None,
        target_type: Optional[str] = None,
        target_id: Optional[int] = None,
        target_ref: Optional[str] = None,
        agent_id: Optional[int] = None,
        extra: Optional[dict] = None,
        auto_commit: bool = True,
    ) -> dict[str, Any]:
        if confidence is not None and not (0.0 <= float(confidence) <= 1.0):
            raise ValueError("confidence 必须在 0 到 1 之间")
        row = Decision(
            category=category,
            scenario=scenario,
            reasoning=reasoning,
            outcome=outcome,
            confidence=confidence,
            study_id=study_id,
            subject_id=subject_id,
            target_type=target_type,
            target_id=target_id,
            target_ref=target_ref,
            agent_id=agent_id,
            extra=extra,
        )
        db.add(row)
        db.flush()
        if auto_commit:
            db.commit()
            db.refresh(row)
        return _to_dict(row)

    def attach_provenance(self, db: Session, decision_id: int, operation_log_id: int, record_hash: str) -> None:
        row = db.query(Decision).filter(Decision.id == decision_id).first()
        if not row:
            return
        row.operation_log_id = operation_log_id
        row.record_hash = record_hash
        db.commit()

    def add_causal_relationship(
        self,
        db: Session,
        from_decision_id: int,
        to_decision_id: int,
        relationship_type: str = "INFLUENCED",
    ) -> dict[str, Any]:
        rel = relationship_type.upper()
        if rel not in LINK_TYPES:
            raise ValueError(f"relationship_type 必须为 {LINK_TYPES}")
        if from_decision_id == to_decision_id:
            raise ValueError("不能将决策链接到自身")
        ids = {d.id for d in db.query(Decision.id).filter(Decision.id.in_([from_decision_id, to_decision_id]))}
        if ids != {from_decision_id, to_decision_id}:
            raise ValueError("决策不存在")
        link = DecisionLink(
            from_decision_id=from_decision_id,
            to_decision_id=to_decision_id,
            relationship_type=rel,
        )
        db.add(link)
        db.commit()
        db.refresh(link)
        return {
            "id": link.id,
            "from_decision_id": link.from_decision_id,
            "to_decision_id": link.to_decision_id,
            "relationship_type": link.relationship_type,
        }

    def get_decision(self, db: Session, decision_id: int) -> Optional[dict[str, Any]]:
        row = db.query(Decision).filter(Decision.id == decision_id).first()
        return _to_dict(row) if row else None

    def list_decisions(
        self,
        db: Session,
        *,
        category: Optional[str] = None,
        study_id: Optional[int] = None,
        target_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[dict[str, Any]], int]:
        q = db.query(Decision)
        if category:
            q = q.filter(Decision.category == category)
        if study_id:
            q = q.filter(Decision.study_id == study_id)
        if target_type:
            q = q.filter(Decision.target_type == target_type)
        total = q.count()
        rows = (
            q.order_by(Decision.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return [_to_dict(r) for r in rows], total

    def trace_decision_chain(self, db: Session, decision_id: int, *, direction: str = "upstream") -> dict[str, Any]:
        """上游 = 指向本决策的因果链；下游 = 本决策影响的后续。"""
        seen: set[int] = set()
        chain: list[dict[str, Any]] = []

        def walk(current_id: int, depth: int) -> None:
            if current_id in seen or depth > 20:
                return
            seen.add(current_id)
            row = db.query(Decision).filter(Decision.id == current_id).first()
            if not row:
                return
            item = _to_dict(row)
            item["depth"] = depth
            chain.append(item)
            if direction == "upstream":
                links = db.query(DecisionLink).filter(DecisionLink.to_decision_id == current_id).all()
                for link in links:
                    item.setdefault("links", []).append({
                        "from": link.from_decision_id, "type": link.relationship_type,
                    })
                    walk(link.from_decision_id, depth + 1)
            else:
                links = db.query(DecisionLink).filter(DecisionLink.from_decision_id == current_id).all()
                for link in links:
                    item.setdefault("links", []).append({
                        "to": link.to_decision_id, "type": link.relationship_type,
                    })
                    walk(link.to_decision_id, depth + 1)

        walk(decision_id, 0)
        return {"root_id": decision_id, "direction": direction, "nodes": chain}

    def analyze_decision_impact(self, db: Session, decision_id: int) -> dict[str, Any]:
        downstream = self.trace_decision_chain(db, decision_id, direction="downstream")
        nodes = downstream["nodes"]
        return {
            "decision_id": decision_id,
            "downstream_count": max(len(nodes) - 1, 0),
            "by_outcome": _count_by(nodes[1:], "outcome"),
            "by_category": _count_by(nodes[1:], "category"),
            "nodes": nodes,
        }

    def find_similar_decisions(self, db: Session, query: str, *, limit: int = 10) -> list[dict[str, Any]]:
        text = (query or "").strip()
        if not text:
            return []
        tokens = [t for t in text.replace("：", " ").replace(":", " ").split() if len(t) >= 2][:8]
        q = db.query(Decision)
        if tokens:
            conds = [Decision.scenario.ilike(f"%{t}%") for t in tokens]
            conds += [Decision.reasoning.ilike(f"%{t}%") for t in tokens]
            q = q.filter(or_(*conds))
        else:
            q = q.filter(Decision.scenario.ilike(f"%{text}%"))
        rows = q.order_by(Decision.created_at.desc()).limit(limit * 3).all()
        scored = []
        needle = set(tokens) if tokens else {text.lower()}
        for row in rows:
            hay = f"{row.scenario} {row.reasoning or ''} {row.outcome}".lower()
            score = sum(1 for t in needle if t.lower() in hay)
            scored.append((score, row))
        scored.sort(key=lambda x: (-x[0], x[1].created_at or datetime.min), reverse=False)
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{**_to_dict(r), "similarity": s} for s, r in scored[:limit] if s > 0]


def _count_by(nodes: list[dict], key: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for n in nodes:
        k = str(n.get(key) or "")
        out[k] = out.get(k, 0) + 1
    return out


decision_service = DecisionService()
