"""AI call record service."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.ai_call_record import AiCallRecord


class AiCallRecordService:
    def start_call(
        self,
        db: Session,
        *,
        run_type: Optional[str] = None,
        run_id: Optional[int] = None,
        skill_id: Optional[str] = None,
        skill_version: Optional[str] = None,
        prompt_version: Optional[str] = None,
        model: Optional[str] = None,
        request_summary: Optional[str] = None,
        created_by: Optional[int] = None,
        auto_commit: bool = False,
    ) -> AiCallRecord:
        record = AiCallRecord(
            run_type=run_type,
            run_id=run_id,
            skill_id=skill_id,
            skill_version=skill_version,
            prompt_version=prompt_version,
            model=model,
            request_summary=(request_summary or "")[:1024] or None,
            status="PROCESSING",
            started_at=datetime.utcnow(),
            created_by=created_by,
        )
        db.add(record)
        db.flush()
        if auto_commit:
            db.commit()
            db.refresh(record)
        return record

    def complete_call(
        self,
        db: Session,
        record: AiCallRecord,
        *,
        status: str = "SUCCESS",
        error_message: Optional[str] = None,
        raw_event_log: Optional[str] = None,
        auto_commit: bool = False,
    ) -> AiCallRecord:
        record.status = status
        record.error_message = (error_message or "")[:1024] or None
        record.raw_event_log = raw_event_log
        record.ended_at = datetime.utcnow()
        if auto_commit:
            db.commit()
            db.refresh(record)
        return record


ai_call_record_service = AiCallRecordService()
