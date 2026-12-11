"""Budgets, bounded concurrency, circuit breaking and metadata-only AI tracing."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime
import threading
import time

from app.config import settings
from app.database import SessionLocal
from app.models.ai_call_record import AiCallRecord
from app.services.security_scope import require_scope


@dataclass
class ModelBudget:
    run_id: str
    max_calls: int
    calls: int = 0
    lease_owner: str | None = None


model_budget: ContextVar[ModelBudget | None] = ContextVar("model_budget", default=None)
limiter = threading.BoundedSemaphore(settings.llm_max_concurrency)
_failure_lock = threading.Lock()
_failures = 0
_opened_until = 0.0


@contextmanager
def governed_call(model):
    global _failures, _opened_until
    scope = require_scope()
    if not settings.agent_generation_enabled:
        raise RuntimeError("AI generation is disabled")
    budget = model_budget.get()
    if budget and budget.calls >= budget.max_calls:
        raise RuntimeError("Model call budget exhausted")
    if not settings.llm_api_key:
        raise RuntimeError("LLM is not configured")
    with _failure_lock:
        if time.monotonic() < _opened_until:
            raise RuntimeError("Model circuit is open; retry after cooldown")
    if not limiter.acquire(timeout=settings.llm_timeout_seconds):
        raise TimeoutError("Model concurrency limit exceeded")
    if budget:
        try:
            from app.models.agent_runtime import AgentRun
            from app.models.user import User
            from app.services.security_scope import build_scope
            with SessionLocal() as reserve_db:
                run = reserve_db.query(AgentRun).filter_by(id=budget.run_id).with_for_update().one()
                used = run.checkpoint.get("calls", 0)
                actor = reserve_db.query(User).filter_by(id=scope.user_id, is_active=True).first()
                live = build_scope(reserve_db, actor) if actor else None
                permitted = live and run.scope_id in (live.notebooks if run.scope_type == "notebook" else live.studies)
                if not permitted or run.status != "RUNNING" or run.lease_owner != budget.lease_owner or run.lease_until is None or run.lease_until <= datetime.utcnow() or run.deadline <= datetime.utcnow() or used >= budget.max_calls:
                    raise RuntimeError("Run cancelled, access revoked, lease changed or persistent budget exhausted")
                run.checkpoint = {**run.checkpoint, "calls": used+1}
                reserve_db.commit()
                budget.calls = used+1
        except BaseException:
            limiter.release()
            raise
    start = time.monotonic()
    state = {"usage": None}
    status = "FAILED"
    error = None
    try:
        yield state
        status = "SUCCESS"
        with _failure_lock:
            _failures = 0
    except BaseException as exc:
        error = type(exc).__name__
        with _failure_lock:
            _failures += 1
            if _failures >= 5:
                _opened_until = time.monotonic()+30
        raise
    finally:
        limiter.release()
        usage = state["usage"]
        inp = getattr(usage, "prompt_tokens", None)
        out = getattr(usage, "completion_tokens", None)
        price_known = settings.llm_input_price_per_million > 0 and settings.llm_output_price_per_million > 0
        # Audit persistence is mandatory; a failure prevents a successful business delivery.
        with SessionLocal() as db:
            db.add(AiCallRecord(run_type="agent" if budget else "llm", session_id=budget.run_id if budget else None,
                created_by=scope.user_id, model=model, skill_version=settings.agent_skill_version,
                prompt_version=settings.agent_prompt_version, request_summary="Redacted: model invocation",
                status=status, error_message=error, started_at=datetime.utcnow(), ended_at=datetime.utcnow(),
                latency_ms=int((time.monotonic()-start)*1000), input_tokens=inp, output_tokens=out,
                cost=(inp*settings.llm_input_price_per_million+out*settings.llm_output_price_per_million)/1e6 if price_known and inp is not None and out is not None else None,
                cost_currency=settings.llm_cost_currency))
            db.commit()
