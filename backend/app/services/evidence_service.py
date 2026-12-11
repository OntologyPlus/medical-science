"""Evidence identifiers and conservative, deterministic claim checks."""
import hashlib
import json
import re


def validate_source_access(db, sources):
    from app.models.document import Document
    from app.services.security_scope import require_scope, build_scope
    from app.models.user import User
    actor = db.query(User).filter_by(id=require_scope().user_id, is_active=True).populate_existing().first()
    if actor is None:
        raise PermissionError("Actor inactive")
    scope = build_scope(db, actor)
    for source in sources:
        row = db.query(Document).filter_by(id=source["document_id"]).populate_existing().first()
        if not row or row.is_deleted or row.notebook_id not in scope.notebooks or not row.approved_for_ai or row.approved_content_hash != source.get("document_hash") or row.content_hash != row.approved_content_hash:
            raise PermissionError("Evidence approval or authorization changed")
        if row.classification not in {"general", "clinical_blinded", "clinical_unblinded"} or (row.study_id is not None and row.study_id not in scope.studies):
            raise PermissionError("Evidence classification or study access changed")
        if row.classification == "clinical_unblinded" and row.study_id not in scope.unblinded_studies:
            raise PermissionError("Evidence requires explicit study unblinding access")
        if row.file_path:
            from pathlib import Path
            from app.config import settings
            path = Path(row.file_path).resolve()
            if not path.is_relative_to(Path(settings.upload_dir).resolve()) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != row.content_hash:
                raise PermissionError("Evidence file changed or is outside controlled storage")
        elif (row.doc_category or "").startswith("tfl:"):
            from app.models.writing import TFLDocument
            from app.services.controlled_tools import tfl_digest
            tfl = db.query(TFLDocument).filter_by(id=int(row.doc_category.split(":")[1]), notebook_id=row.notebook_id).populate_existing().first()
            if tfl is None or tfl_digest(tfl) != row.content_hash:
                raise PermissionError("Source TFL content changed")


def evidence_id(source):
    payload = {k: source.get(k) for k in ("document_id", "document_hash", "chunk_index", "page_number", "content")}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def numeric_tokens(text):
    # Exact numeric lexemes: 10 must not match 100, nor 5% match 15%.
    return set(re.findall(r"(?<![A-Za-z0-9_.])[-+]?\d+(?:\.\d+)?%?(?![A-Za-z0-9_.%])", text))


def check_claims(claims, sources):
    """Validate IDs, verbatim evidence and numeric consistency; semantic support is reviewed."""
    by_id = {s["evidence_id"]: s for s in sources}
    checked = []
    for claim in claims:
        ids = claim.get("evidence_ids") or []
        quote = claim.get("quote", "")
        text = claim.get("text", "")
        evidence = [by_id[x] for x in ids if x in by_id]
        valid = bool(ids and len(evidence) == len(ids) and quote and any(quote in s["content"] for s in evidence))
        numbers = numeric_tokens(text)
        joined = "\n".join(s["content"] for s in evidence)
        valid = valid and numbers.issubset(numeric_tokens(joined))
        checked.append({**claim, "checks_passed": valid, "support_status": "REQUIRES_REVIEW" if valid else "UNSUPPORTED"})
    return checked


def verify_answer(answer, sources):
    ids = set(re.findall(r"\[citation:(\d+)\]", answer))
    allowed = {str(s["chunk_id"]) for s in sources}
    if not ids or not ids.issubset(allowed):
        return {"valid": False, "reason": "Missing or unknown citations"}
    return {"valid": True, "reason": "Citation identifiers checked; factual support requires review"}
