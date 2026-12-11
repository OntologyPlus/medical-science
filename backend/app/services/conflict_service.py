"""多源字段冲突检测与按可信度/时间解决。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.governance import DataSource, FieldConflict

DEFAULT_SOURCES = [
    ("manual", "人工维护", 0.90, "研究员手工录入"),
    ("lab_direct", "实验室直连", 0.88, "中心实验室/LIMS"),
    ("edc", "EDC 导入", 0.85, "EDC Listing 导入"),
    ("ctgov", "ClinicalTrials.gov", 0.80, "公开试验登记抓取"),
    ("system", "系统推导", 0.70, "规则或引擎回填"),
]


def _stringify(value: Any) -> Optional[str]:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _conflict_to_dict(row: FieldConflict) -> dict[str, Any]:
    return {
        "id": row.id,
        "entity_type": row.entity_type,
        "entity_key": row.entity_key,
        "field_name": row.field_name,
        "conflict_type": row.conflict_type,
        "source_a": row.source_a,
        "value_a": row.value_a,
        "recorded_at_a": row.recorded_at_a,
        "source_b": row.source_b,
        "value_b": row.value_b,
        "recorded_at_b": row.recorded_at_b,
        "status": row.status,
        "resolution_strategy": row.resolution_strategy,
        "resolved_value": row.resolved_value,
        "resolved_source": row.resolved_source,
        "resolved_by": row.resolved_by,
        "resolved_at": row.resolved_at,
        "created_at": row.created_at,
    }


class ConflictService:
    def ensure_default_sources(self, db: Session) -> None:
        existing = {s.name for s in db.query(DataSource).all()}
        added = False
        for name, display, score, desc in DEFAULT_SOURCES:
            if name in existing:
                continue
            db.add(DataSource(name=name, display_name=display, credibility_score=score, description=desc))
            added = True
        if added:
            db.commit()

    def list_sources(self, db: Session) -> list[dict[str, Any]]:
        self.ensure_default_sources(db)
        return [
            {
                "id": s.id,
                "name": s.name,
                "display_name": s.display_name,
                "credibility_score": s.credibility_score,
                "description": s.description,
            }
            for s in db.query(DataSource).order_by(DataSource.credibility_score.desc()).all()
        ]

    def register_source(self, db: Session, name: str, credibility_score: float, display_name: Optional[str] = None) -> dict:
        if not (0 <= credibility_score <= 1):
            raise ValueError("credibility_score 必须在 0 到 1 之间")
        row = db.query(DataSource).filter(DataSource.name == name).first()
        if row:
            row.credibility_score = credibility_score
            if display_name:
                row.display_name = display_name
        else:
            row = DataSource(name=name, credibility_score=credibility_score, display_name=display_name or name)
            db.add(row)
        db.commit()
        db.refresh(row)
        return {"name": row.name, "credibility_score": row.credibility_score}

    def _score(self, db: Session, source: str) -> float:
        row = db.query(DataSource).filter(DataSource.name == source).first()
        return float(row.credibility_score) if row else 0.5

    def detect_and_record(
        self,
        db: Session,
        *,
        entity_type: str,
        entity_key: str,
        field_name: str,
        source_a: str,
        value_a: Any,
        source_b: str,
        value_b: Any,
        recorded_at_a: Optional[datetime] = None,
        recorded_at_b: Optional[datetime] = None,
        conflict_type: str = "value",
        auto_resolve: bool = True,
        strategy: str = "credibility_weighted",
    ) -> Optional[dict[str, Any]]:
        left, right = _stringify(value_a), _stringify(value_b)
        if left == right:
            return None
        if left is None or right is None:
            return None
        self.ensure_default_sources(db)
        existing = (
            db.query(FieldConflict)
            .filter(
                FieldConflict.entity_type == entity_type,
                FieldConflict.entity_key == entity_key,
                FieldConflict.field_name == field_name,
                FieldConflict.status == "open",
            )
            .first()
        )
        row = existing or FieldConflict(
            entity_type=entity_type,
            entity_key=entity_key,
            field_name=field_name,
            conflict_type=conflict_type,
        )
        row.source_a = source_a
        row.value_a = left
        row.recorded_at_a = recorded_at_a
        row.source_b = source_b
        row.value_b = right
        row.recorded_at_b = recorded_at_b or datetime.utcnow()
        row.status = "open"
        if not existing:
            db.add(row)
        db.flush()
        if auto_resolve:
            self.resolve_conflict(db, row.id, strategy=strategy, auto_commit=False)
        db.commit()
        db.refresh(row)
        return _conflict_to_dict(row)

    def resolve_conflict(
        self,
        db: Session,
        conflict_id: int,
        *,
        strategy: str = "credibility_weighted",
        resolved_value: Optional[str] = None,
        resolved_by: Optional[int] = None,
        auto_commit: bool = True,
    ) -> dict[str, Any]:
        row = db.query(FieldConflict).filter(FieldConflict.id == conflict_id).first()
        if not row:
            raise ValueError("冲突不存在")
        chosen_value = resolved_value
        chosen_source = None
        if chosen_value is None:
            if strategy == "most_recent":
                a_time = row.recorded_at_a or datetime.min
                b_time = row.recorded_at_b or datetime.min
                if b_time >= a_time:
                    chosen_value, chosen_source = row.value_b, row.source_b
                else:
                    chosen_value, chosen_source = row.value_a, row.source_a
            else:
                score_a, score_b = self._score(db, row.source_a), self._score(db, row.source_b)
                if score_b > score_a:
                    chosen_value, chosen_source = row.value_b, row.source_b
                elif score_a > score_b:
                    chosen_value, chosen_source = row.value_a, row.source_a
                else:
                    a_time = row.recorded_at_a or datetime.min
                    b_time = row.recorded_at_b or datetime.min
                    if b_time >= a_time:
                        chosen_value, chosen_source = row.value_b, row.source_b
                    else:
                        chosen_value, chosen_source = row.value_a, row.source_a
        row.resolution_strategy = strategy
        row.resolved_value = chosen_value
        row.resolved_source = chosen_source
        row.resolved_by = resolved_by
        row.resolved_at = datetime.utcnow()
        row.status = "resolved"
        if auto_commit:
            db.commit()
            db.refresh(row)
        return _conflict_to_dict(row)

    def list_conflicts(
        self,
        db: Session,
        *,
        status: Optional[str] = None,
        entity_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[dict[str, Any]], int]:
        q = db.query(FieldConflict)
        if status:
            q = q.filter(FieldConflict.status == status)
        if entity_type:
            q = q.filter(FieldConflict.entity_type == entity_type)
        total = q.count()
        rows = (
            q.order_by(FieldConflict.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return [_conflict_to_dict(r) for r in rows], total


conflict_service = ConflictService()
