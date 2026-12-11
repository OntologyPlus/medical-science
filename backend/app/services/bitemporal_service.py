"""双时态事实：valid_time（世界中成立）与 recorded_time（我们何时得知）。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.governance import TemporalFact

DOMAINS = ("meddra_version", "protocol_version", "lab_reference")


class BitemporalService:
    def set_fact(
        self,
        db: Session,
        *,
        domain: str,
        fact_key: str,
        value: Any,
        valid_from: Optional[datetime] = None,
        valid_until: Optional[datetime] = None,
        recorded_at: Optional[datetime] = None,
        recorded_by: Optional[int] = None,
        notes: Optional[str] = None,
    ) -> dict[str, Any]:
        if domain not in DOMAINS:
            raise ValueError(f"domain 必须为 {DOMAINS}")
        now = datetime.utcnow()
        start = valid_from or now
        rec = recorded_at or now
        row = TemporalFact(
            domain=domain,
            fact_key=fact_key,
            value_json=value if isinstance(value, (dict, list)) else {"value": value},
            valid_from=start,
            valid_until=valid_until,
            recorded_at=rec,
            recorded_by=recorded_by,
            notes=notes,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return self._to_dict(row)

    def state_at(
        self,
        db: Session,
        domain: str,
        fact_key: str,
        *,
        valid_at: Optional[datetime] = None,
        recorded_at: Optional[datetime] = None,
    ) -> Optional[dict[str, Any]]:
        as_valid = valid_at or datetime.utcnow()
        as_recorded = recorded_at or datetime.utcnow()
        q = (
            db.query(TemporalFact)
            .filter(
                TemporalFact.domain == domain,
                TemporalFact.fact_key == fact_key,
                TemporalFact.valid_from <= as_valid,
                TemporalFact.recorded_at <= as_recorded,
            )
        )
        rows = q.order_by(TemporalFact.valid_from.desc(), TemporalFact.recorded_at.desc()).all()
        for row in rows:
            if row.valid_until is not None and row.valid_until <= as_valid:
                continue
            return self._to_dict(row)
        return None

    def history(self, db: Session, domain: str, fact_key: Optional[str] = None) -> list[dict[str, Any]]:
        q = db.query(TemporalFact).filter(TemporalFact.domain == domain)
        if fact_key:
            q = q.filter(TemporalFact.fact_key == fact_key)
        return [self._to_dict(r) for r in q.order_by(TemporalFact.valid_from.desc(), TemporalFact.recorded_at.desc()).all()]

    def _to_dict(self, row: TemporalFact) -> dict[str, Any]:
        return {
            "id": row.id,
            "domain": row.domain,
            "fact_key": row.fact_key,
            "value": row.value_json,
            "valid_from": row.valid_from,
            "valid_until": row.valid_until,
            "recorded_at": row.recorded_at,
            "recorded_by": row.recorded_by,
            "notes": row.notes,
        }


bitemporal_service = BitemporalService()
