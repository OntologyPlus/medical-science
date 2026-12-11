"""Operation log service — production-grade audit trail."""
from __future__ import annotations

import hashlib
import time
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.dependencies.audit_context import AuditContext
from app.models.operation_log import OperationLog, OperationLogItem


def _canonical_payload(log: OperationLog, prev_hash: str) -> str:
    """Deterministic string encoding of the fields that define this audit
    record. Anything that changes the meaning of the record must be included
    here so tampering after the fact changes the hash."""
    return "|".join(
        str(x)
        for x in (
            log.id,
            log.user_id,
            log.user_name,
            log.operation_type,
            log.target_type,
            log.target_id,
            log.operation_result,
            log.before_data,
            log.after_data,
            log.change_summary,
            log.started_at,
            log.finished_at,
            prev_hash,
        )
    )


class OperationLogService:
    def find_by_idempotency(self, db: Session, idempotency_key: str) -> Optional[OperationLog]:
        if not idempotency_key:
            return None
        return db.query(OperationLog).filter(OperationLog.idempotency_key == idempotency_key).first()

    def begin_operation(
        self,
        db: Session,
        ctx: AuditContext,
        operation_type: str,
        *,
        event_category: Optional[str] = None,
        event_name: Optional[str] = None,
        target_type: Optional[str] = None,
        target_id: Optional[int] = None,
        target_name: Optional[str] = None,
        target_path: Optional[str] = None,
        submission_id: Optional[int] = None,
        project_id: Optional[int] = None,
        file_id: Optional[int] = None,
        notebook_id: Optional[int] = None,
        before_data: Optional[dict] = None,
        operation_params: Optional[dict] = None,
        idempotency_key: Optional[str] = None,
        batch_id: Optional[str] = None,
        operation_mode: str = "SINGLE",
        channel: Optional[str] = None,
        auto_commit: bool = False,
    ) -> OperationLog:
        if idempotency_key:
            existing = self.find_by_idempotency(db, idempotency_key)
            if existing:
                return existing

        log = OperationLog(
            user_id=ctx.user_id,
            user_name=ctx.user_name,
            operation_type=operation_type,
            event_category=event_category,
            event_name=event_name,
            operation_result="PROCESSING",
            target_type=target_type,
            target_id=target_id,
            target_name=target_name,
            target_path=target_path,
            submission_id=submission_id,
            project_id=project_id,
            file_id=file_id,
            notebook_id=notebook_id,
            before_data=before_data,
            operation_params=operation_params,
            idempotency_key=idempotency_key,
            batch_id=batch_id,
            operation_mode=operation_mode,
            trace_id=ctx.trace_id,
            ip_address=ctx.ip_address,
            operator_role=ctx.operator_role,
            channel=channel or ctx.channel,
            started_at=datetime.utcnow(),
            create_by=ctx.user_id,
        )
        db.add(log)
        db.flush()
        if auto_commit:
            db.commit()
            db.refresh(log)
        return log

    def complete_operation(
        self,
        db: Session,
        log: OperationLog,
        *,
        operation_result: str = "SUCCESS",
        after_data: Optional[dict] = None,
        change_summary: Optional[str] = None,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None,
        total_count: Optional[int] = None,
        success_count: Optional[int] = None,
        failed_count: Optional[int] = None,
        auto_commit: bool = False,
    ) -> OperationLog:
        log.operation_result = operation_result
        log.after_data = after_data
        log.change_summary = change_summary
        log.error_code = error_code
        log.error_message = error_message
        log.total_count = total_count
        log.success_count = success_count
        log.failed_count = failed_count
        log.finished_at = datetime.utcnow()
        if log.started_at:
            log.cost_time = int((log.finished_at - log.started_at).total_seconds() * 1000)

        self._seal(db, log)

        if auto_commit:
            db.commit()
            db.refresh(log)
        return log

    def _seal(self, db: Session, log: OperationLog) -> None:
        """Compute and attach this record's position in the hash chain.
        Must be called exactly once, right before the record is finalized,
        so record_hash reflects the record's final content."""
        prev = (
            db.query(OperationLog.record_hash)
            .filter(OperationLog.id != log.id, OperationLog.record_hash.isnot(None))
            .order_by(OperationLog.id.desc())
            .first()
        )
        prev_hash = prev[0] if prev else ""
        log.prev_hash = prev_hash
        log.record_hash = hashlib.sha256(_canonical_payload(log, prev_hash).encode("utf-8")).hexdigest()

    def verify_chain(self, db: Session, limit: Optional[int] = None) -> dict:
        """Recompute the hash chain and report whether stored hashes still
        match. Any mismatch means a record was altered, or a neighboring
        record was deleted/reordered after the fact.

        limit=None checks the entire table; otherwise checks only the most
        recent `limit` records, anchored against the true hash of the record
        immediately preceding the window so windowing doesn't produce false
        positives.
        """
        query = db.query(OperationLog).order_by(OperationLog.id.asc())
        if limit:
            total = db.query(OperationLog).count()
            query = query.offset(max(total - limit, 0))
        logs = query.all()
        if not logs:
            return {"checked": 0, "intact": True, "broken_ids": []}

        anchor = (
            db.query(OperationLog.record_hash)
            .filter(OperationLog.id < logs[0].id, OperationLog.record_hash.isnot(None))
            .order_by(OperationLog.id.desc())
            .first()
        )
        prev_hash = anchor[0] if anchor else ""

        broken: list[int] = []
        for log in logs:
            expected = hashlib.sha256(_canonical_payload(log, prev_hash).encode("utf-8")).hexdigest()
            if log.record_hash != expected or (log.prev_hash or "") != prev_hash:
                broken.append(log.id)
            prev_hash = log.record_hash or expected
        return {
            "checked": len(logs),
            "intact": len(broken) == 0,
            "broken_ids": broken,
        }

    def add_item(
        self,
        db: Session,
        log: OperationLog,
        item_no: int,
        target_type: str,
        operation_result: str,
        *,
        target_id: Optional[int] = None,
        target_name: Optional[str] = None,
        target_path: Optional[str] = None,
        before_data: Optional[dict] = None,
        after_data: Optional[dict] = None,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> OperationLogItem:
        item = OperationLogItem(
            log_id=log.id,
            item_no=item_no,
            target_type=target_type,
            target_id=target_id,
            target_name=target_name,
            target_path=target_path,
            operation_result=operation_result,
            before_data=before_data,
            after_data=after_data,
            error_code=error_code,
            error_message=error_message,
        )
        db.add(item)
        db.flush()
        return item

    def log_simple(
        self,
        db: Session,
        ctx: AuditContext,
        operation_type: str,
        *,
        resource_type: str,
        resource_id: Optional[int] = None,
        notebook_id: Optional[int] = None,
        submission_id: Optional[int] = None,
        detail: Optional[dict] = None,
        change_summary: Optional[str] = None,
        auto_commit: bool = True,
    ) -> OperationLog:
        log = self.begin_operation(
            db,
            ctx,
            operation_type,
            event_category=resource_type,
            target_type=resource_type,
            target_id=resource_id,
            notebook_id=notebook_id,
            submission_id=submission_id,
            before_data=detail,
            auto_commit=False,
        )
        self.complete_operation(
            db,
            log,
            after_data=detail,
            change_summary=change_summary,
            auto_commit=auto_commit,
        )
        return log

    def get_logs(
        self,
        db: Session,
        *,
        user_id: Optional[int] = None,
        submission_id: Optional[int] = None,
        notebook_id: Optional[int] = None,
        operation_type: Optional[str] = None,
        target_type: Optional[str] = None,
        trace_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[OperationLog], int]:
        query = db.query(OperationLog)
        if user_id:
            query = query.filter(OperationLog.user_id == user_id)
        if submission_id:
            query = query.filter(OperationLog.submission_id == submission_id)
        if notebook_id:
            query = query.filter(OperationLog.notebook_id == notebook_id)
        if operation_type:
            query = query.filter(OperationLog.operation_type == operation_type)
        if target_type:
            query = query.filter(OperationLog.target_type == target_type)
        if trace_id:
            query = query.filter(OperationLog.trace_id == trace_id)
        total = query.count()
        logs = (
            query.order_by(OperationLog.create_time.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return logs, total

    def get_log_with_items(self, db: Session, log_id: int) -> tuple[Optional[OperationLog], list[OperationLogItem]]:
        log = db.query(OperationLog).filter(OperationLog.id == log_id).first()
        if not log:
            return None, []
        items = (
            db.query(OperationLogItem)
            .filter(OperationLogItem.log_id == log_id, OperationLogItem.deleted == 0)
            .order_by(OperationLogItem.item_no)
            .all()
        )
        return log, items


operation_log_service = OperationLogService()
