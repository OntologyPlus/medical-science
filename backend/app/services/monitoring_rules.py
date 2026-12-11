"""医学监察口径：TEAE / 暴露分母 / 基线访视。"""
from datetime import datetime
from typing import Iterable, Optional

from app.models.monitoring import AdverseEvent, AERelationship, Subject, Visit

_RELATED = {
    AERelationship.definite,
    AERelationship.probable,
    AERelationship.possible,
}

_DEFAULT_BASELINE_NAMES = ("基线", "V0", "BASELINE", "DAY 1", "DAY1")


def active_rule_definition(db, study_id: int) -> dict:
    from app.models.agent_runtime import ClinicalRulePackage
    rule = db.query(ClinicalRulePackage).filter_by(study_id=study_id, active=True).first()
    return dict(rule.definition or {}) if rule else {}


def trae_relationship_set(definition: Optional[dict] = None) -> set:
    raw = (definition or {}).get("trae_relationships")
    if not raw:
        return set(_RELATED)
    out = set()
    for item in raw:
        try:
            out.add(AERelationship(item) if not isinstance(item, AERelationship) else item)
        except ValueError:
            continue
    return out or set(_RELATED)


def exposure_start(subject: Subject) -> Optional[datetime]:
    explicit = getattr(subject, "first_dose_date", None)
    if explicit is not None:
        return explicit
    from sqlalchemy.orm import object_session
    from sqlalchemy import func
    from app.models.pharmacovigilance import DrugExposure
    db = object_session(subject) if hasattr(subject, "_sa_instance_state") else None
    if db is None:
        return None
    return db.query(func.min(DrugExposure.start_date)).filter(
        DrugExposure.subject_id == subject.id,
        DrugExposure.drug_role == "investigational",
    ).scalar()


def is_exposed(subject: Subject) -> bool:
    return exposure_start(subject) is not None


def exposure_end(subject: Subject) -> Optional[datetime]:
    explicit = getattr(subject, "last_dose_date", None)
    if explicit is not None:
        return explicit
    from sqlalchemy.orm import object_session
    from app.models.pharmacovigilance import DrugExposure
    db = object_session(subject) if hasattr(subject, "_sa_instance_state") else None
    if db is None:
        return None
    rows = db.query(DrugExposure).filter_by(subject_id=subject.id, drug_role="investigational").all()
    return max(r.end_date for r in rows) if rows and all(r.end_date for r in rows) else None


def is_teae(ae: AdverseEvent, subject: Subject) -> bool:
    """Compatibility predicate; analyses additionally report UNKNOWN and apply approved windows."""
    from app.services.clinical_statistics import teae_status
    return teae_status(ae, exposure_start(subject), getattr(subject, "last_dose_date", None), None) == "TRUE"


def is_trae(ae: AdverseEvent, definition: Optional[dict] = None) -> bool:
    return ae.relationship in trae_relationship_set(definition)


def is_baseline_visit(
    visit: Optional[Visit],
    visit_name: Optional[str] = None,
    visit_number: Optional[int] = None,
    definition: Optional[dict] = None,
) -> bool:
    number = visit.visit_number if visit is not None else visit_number
    name = (visit.visit_name if visit is not None else visit_name) or ""
    numbers = (definition or {}).get("baseline_visit_numbers")
    names = (definition or {}).get("baseline_visit_names")
    if numbers is None:
        numbers = [0]
    if names is None:
        names = list(_DEFAULT_BASELINE_NAMES)
    if number is not None and number in numbers:
        return True
    upper = name.upper().strip()
    for token in names:
        token_s = str(token)
        if token_s in name or token_s.upper() == upper:
            return True
    return False


def resolve_baseline_value(
    records: Iterable[dict],
    definition: Optional[dict] = None,
) -> tuple[Optional[float], bool, str | None]:
    """返回 (baseline, missing, note)。缺省不静默用最早访视替代。"""
    definition = definition or {}
    baseline = next(
        (r["value"] for r in records if r.get("is_baseline") and r.get("value") is not None),
        None,
    )
    if baseline is not None:
        return baseline, False, None
    if definition.get("baseline_fallback_to_first_visit"):
        numbered = [r for r in records if r.get("visit_number") is not None and r.get("value") is not None]
        if numbered:
            first = min(numbered, key=lambda r: r["visit_number"])
            return first["value"], False, "fallback_first_visit"
    return None, True, "baseline_missing"
