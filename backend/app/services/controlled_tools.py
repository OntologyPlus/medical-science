"""Allowlisted, typed, audited tools. No arbitrary Python or model-supplied authority."""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
from typing import Literal
import httpx
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.database import SessionLocal
from app.models.agent_runtime import ToolInvocation, AgentRun, CompetitorSnapshot
from app.services.security_scope import require_scope, assert_scope_object


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope_id: int = Field(gt=0)
    question: str = Field(default="", max_length=4000)
    nct_ids: list[str] = Field(default_factory=list, max_length=20)
    tfl_id: int | None = Field(default=None, gt=0)
    data_cutoff: str | None = None


def knowledge_evidence(db, args):
    from app.services.rag_service import rag_service
    assert_scope_object("notebook", args.scope_id)
    _, sources = rag_service._build_context(rag_service.search(args.question, args.scope_id))
    return {"sources": sources}


def monitor_candidates(db, args):
    from app.services.clinical_statistics import safety_analysis
    from app.models.monitoring import LabTest, Study, Subject
    from app.models.user import User
    from app.services.blind_service import apply_safety_visibility

    assert_scope_object("study", args.scope_id)
    cutoff = datetime.fromisoformat(args.data_cutoff) if args.data_cutoff else None
    stats = safety_analysis(db, args.scope_id, cutoff)[0]
    if not stats["rule_version"]:
        raise ValueError("An approved study rule package is required for monitoring")
    stats = apply_safety_visibility(stats, db.get(User, require_scope().user_id), db.get(Study, args.scope_id))
    labs = db.query(LabTest).join(Subject).filter(Subject.study_id == args.scope_id).all()
    candidates = []
    for lab in labs:
        actual_date = lab.visit.actual_date if lab.visit else None
        if cutoff and ((lab.created_at and lab.created_at > cutoff) or (actual_date and actual_date > cutoff)):
            continue
        if lab.value is None:
            continue
        abnormal = (lab.reference_high is not None and lab.value > lab.reference_high) or (lab.reference_low is not None and lab.value < lab.reference_low)
        if abnormal:
            candidates.append({"type": "laboratory_outside_reference", "subject_id": lab.subject_id,
                "title": f"{lab.test_name} 超出参考区间，需医学核查", "query_draft": f"请核实 {lab.test_name} 结果、参考区间及临床意义，并确认相关 AE 记录是否完整。",
                "evidence": {"table": "lab_tests", "record_id": lab.id, "value": lab.value, "unit": lab.unit, "reference_low": lab.reference_low, "reference_high": lab.reference_high}})
    return {"mode": "SHADOW", "statistics": stats, "candidates": candidates,
            "limitations": ["候选超参考区间不等同于 AE 或临床诊断", "须医学复核后在业务 Query 流程中处理"]}


def competitor_delta(db, args):
    import re
    if not args.nct_ids:
        raise ValueError("Select at least one NCT identifier")
    changes = []
    for nct in sorted(set(args.nct_ids)):
        if not re.fullmatch(r"NCT\d{8}", nct):
            raise ValueError("Invalid NCT identifier")
        url = f"https://clinicaltrials.gov/api/v2/studies/{nct}"
        # Fixed host and no redirects prevent source-driven SSRF.
        with httpx.Client(timeout=30, follow_redirects=False) as client:
            response = client.get(url)
            response.raise_for_status()
            raw = response.json()
        module = raw.get("protocolSection", {})
        content = {"identification": module.get("identificationModule", {}),
                   "status": module.get("statusModule", {}), "design": module.get("designModule", {})}
        h = digest(content)
        latest = db.query(CompetitorSnapshot).filter_by(source="ctgov", source_key=nct).order_by(CompetitorSnapshot.id.desc()).first()
        if latest and latest.content_hash == h:
            continue
        diff = {k: {"before": latest.content.get(k) if latest else None, "after": v} for k, v in content.items() if latest is None or latest.content.get(k) != v}
        # The same source state is stored once; distinct run reports can reference it.
        existing = db.query(CompetitorSnapshot).filter_by(source="ctgov", source_key=nct, content_hash=h).first()
        if existing is None:
            existing = CompetitorSnapshot(source="ctgov", source_key=nct, content_hash=h, content=content, source_url=url)
            db.add(existing); db.flush()
        changes.append({"nct_id": nct, "source_url": url, "snapshot_id": existing.id,
                        "content_hash": h, "observed_at": datetime.utcnow().isoformat(), "changes": diff})
    return {"changes": changes, "source": "ClinicalTrials.gov", "requires_review": True}


def csr_section(db, args):
    from app.models.writing import TFLDocument
    from app.models.document import Document
    assert_scope_object("notebook", args.scope_id)
    tfl = db.query(TFLDocument).filter_by(id=args.tfl_id, notebook_id=args.scope_id).first()
    if not tfl or not tfl.parsed_json:
        raise ValueError("A parsed TFL in this notebook is required")
    approval = db.query(Document).filter_by(notebook_id=args.scope_id, doc_category=f"tfl:{tfl.id}").first()
    if not approval or not approval.approved_for_ai or approval.approved_content_hash != tfl_digest(tfl) or approval.content_hash != approval.approved_content_hash:
        raise ValueError("Register and classify the TFL source before AI drafting")
    if approval.classification == "clinical_unblinded" and approval.study_id not in require_scope().unblinded_studies:
        raise PermissionError("Explicit unblinding access required")
    # Verbatim structured data is retained for numeric review, rather than estimated by a model.
    return {"section": args.question, "source_tfl_id": tfl.id, "source_hash": digest(tfl.parsed_json),
            "sources": [{"document_id": approval.id, "document_hash": approval.content_hash,
                         "document_name": tfl.tfl_number, "evidence_id": tfl_digest(tfl), "content": canonical(tfl.parsed_json)}],
            "source_table": tfl.parsed_json, "draft": f"本节依据 {tfl.tfl_number} 编写。请医学及统计审核以下原始表格数据。",
            "requires_medical_and_statistical_review": True}


def tfl_digest(tfl):
    from pathlib import Path
    from app.config import settings
    file_hash = None
    if tfl.file_path:
        path = Path(tfl.file_path).resolve()
        if not path.is_relative_to(Path(settings.upload_dir).resolve()) or not path.is_file():
            raise ValueError("TFL source must be in controlled storage")
        file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest({"tfl_id": tfl.id, "parsed_json": tfl.parsed_json, "file_hash": file_hash})


TOOLS = {"knowledge_evidence": knowledge_evidence, "monitor_candidates": monitor_candidates,
         "competitor_delta": competitor_delta, "csr_section": csr_section}


class ToolExecutor:
    def execute(self, run_id, lease_owner, step_key, tool, arguments):
        require_scope()
        if tool not in TOOLS:
            raise PermissionError("Unregistered tool")
        args = ToolInput.model_validate(arguments)
        h = digest({"tool": tool, "version": "1", "arguments": args.model_dump()})
        with SessionLocal() as db:
            run = db.query(AgentRun).filter_by(id=run_id).first()
            if not run or run.actor_id != require_scope().user_id or run.status != "RUNNING" or run.lease_owner != lease_owner or run.lease_until <= datetime.utcnow():
                raise PermissionError("Cancelled, expired or unfenced execution")
            expected = "study" if tool == "monitor_candidates" else "notebook"
            if run.scope_type != expected or run.scope_id != args.scope_id:
                raise PermissionError("Tool scope differs from run scope")
            assert_scope_object(expected, args.scope_id)
            from app.services.tool_guard import tool_guard, GuardResult
            guard_payload = {"run_id": run_id, "step_key": step_key, "tool_version": "1", "arguments": args.model_dump()}
            decision = tool_guard.check(db, require_scope().user_id, tool, guard_payload)
            if decision.result != GuardResult.allow:
                raise PermissionError("Tool guard denied execution or requires approval")
            if decision.approval_request_id is not None:
                tool_guard.consume_approval(db, decision.approval_request_id, require_scope().user_id, tool, guard_payload)
            existing = db.query(ToolInvocation).filter_by(run_id=run_id, step_key=step_key).first()
            if existing:
                if existing.arguments_hash != h:
                    raise ValueError("Step parameters changed during replay")
                if existing.status == "SUCCEEDED":
                    return existing.result
            else:
                existing = ToolInvocation(run_id=run_id, step_key=step_key, tool=tool, version="1", arguments_hash=h, status="RUNNING")
                db.add(existing)
            db.commit()
            result = TOOLS[tool](db, args)
            # Recheck the lease after slow external I/O before committing its effects.
            run = db.query(AgentRun).filter_by(id=run_id).populate_existing().with_for_update().one()
            if run.status != "RUNNING" or run.lease_owner != lease_owner or run.lease_until <= datetime.utcnow():
                db.rollback()
                raise PermissionError("Run cancelled or lease lost")
            existing.status = "SUCCEEDED"; existing.result = result
            if run.workflow_run_id:
                from app.models.workflow import WorkflowStepRun, StepStatus, StepMode
                step = db.query(WorkflowStepRun).filter_by(run_id=run.workflow_run_id, step_index=0).first()
                if step is None:
                    step = WorkflowStepRun(run_id=run.workflow_run_id, step_index=0, step_name="collect",
                        step_mode=StepMode.action, status=StepStatus.completed, input_data=canonical({"arguments_hash": h}),
                        output_data=canonical({"tool_invocation_id": existing.id, "result_hash": digest(result)}), completed_at=datetime.utcnow())
                    db.add(step)
            db.commit()
            return result


tool_executor = ToolExecutor()
