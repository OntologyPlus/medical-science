import hashlib
import json
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy.orm import selectinload

from app.models.agent_runtime import ClinicalRulePackage
from app.models.monitoring import ExternalVisitDeviation, Subject, SubjectStatus, VisitDeviationReview
from app.services.monitoring_rules import exposure_start
from app.services.site_utils import site_display


def clinical_review(db, study_id: int, cutoff: date) -> dict:
    package = db.query(ClinicalRulePackage).filter_by(study_id=study_id, active=True).first()
    definition = package.definition if package else {}
    rules = definition.get("visit_windows", {})
    reviews = db.query(VisitDeviationReview).filter_by(study_id=study_id).all()
    external = db.query(ExternalVisitDeviation).filter_by(study_id=study_id).all()
    external_by_visit = defaultdict(list)
    for record in external:
        external_by_visit[record.subject_number, record.visit_name].append(
            {"record_number": record.record_number, "source_file": record.source_file},
        )
    by_key = {review.finding_key: review for review in reviews}
    subjects = db.query(Subject).options(selectinload(Subject.visits)).filter_by(study_id=study_id).all() if rules else []
    rows = []
    for subject in subjects:
        visits = {visit.visit_name: visit for visit in subject.visits}
        site_key, site_name = site_display(db, subject)
        for name, rule in rules.items():
            finding = visit_finding(subject, visits.get(name), name, rule, cutoff, package.version)
            if finding is None:
                continue
            review = by_key.get(finding["key"])
            rows.append({**finding, "subject_number": subject.subject_number,
                         "site": site_name or site_key or "未分配中心",
                         "external_matches": external_by_visit.get((subject.subject_number, name), []),
                         "review": _review_result(review) if review else None})
    return {
        "cutoff": cutoff.isoformat(),
        "rule_version": package.version if package else None,
        "protocol_version": definition.get("protocol_version"),
        "rule_state": "approved" if package else "pending_approval",
        "sources": definition.get("rule_sources", {}),
        "visit_windows": rules,
        "external_record_count": len(external),
        "rows": rows,
        "confirmed_count": sum(row["review"] is not None and row["review"]["decision"] == "confirmed" for row in rows),
        "history": [_review_result(review) for review in reviews],
    }


def import_external_visit_deviations(db, study_id, rows, source_file):
    existing = {row.record_number: row for row in db.query(ExternalVisitDeviation).filter_by(study_id=study_id)}
    for row in rows:
        record = existing.get(row.record_number)
        if record is None:
            record = ExternalVisitDeviation(study_id=study_id, record_number=row.record_number)
            db.add(record)
        record.subject_number = row.subject_number
        record.visit_name = row.visit_name
        record.source_file = source_file
    db.commit()
    return len(rows)


def visit_finding(subject, visit, name, rule, cutoff, version):
    planned = visit.planned_date.date() if visit and visit.planned_date else None
    anchor = "EDC 计划日期"
    if planned is None and rule["study_day"] is not None:
        first = exposure_start(subject)
        if first is not None:
            planned = first.date() + timedelta(days=rule["study_day"] - 1)
            anchor = "实际首剂"
    actual = visit.actual_date.date() if visit and visit.actual_date and visit.actual_date.date() <= cutoff else None
    if planned is None:
        status, start, end = "unassessable", None, None
    else:
        start = planned - timedelta(days=rule["days_before"])
        end = planned + timedelta(days=rule["days_after"])
        if actual:
            if start <= actual <= end:
                return None
            status = "outside_window"
        elif subject.status != SubjectStatus.enrolled:
            return None
        elif cutoff > end:
            status = "overdue_unseen"
        elif start <= cutoff + timedelta(days=14):
            status = "upcoming"
        else:
            return None
    evidence = {
        "subject_id": subject.id, "visit": name, "status": status,
        "actual": actual.isoformat() if actual else None,
        "window_start": start.isoformat() if start else None,
        "window_end": end.isoformat() if end else None,
        "anchor": anchor if planned else None, "rule_version": version, "sources": rule["sources"],
        "adopted_basis": rule.get("adopted_basis"),
    }
    key = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
    return {"key": key, **evidence}


def _review_result(review):
    return {"key": review.finding_key, "decision": review.decision, "reason": review.reason,
            "external_record": review.external_record, "evidence": review.evidence,
            "reviewed_by": review.reviewed_by, "reviewed_at": review.reviewed_at.isoformat()}
