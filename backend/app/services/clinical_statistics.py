"""Shared, deterministic safety calculations; never infer exposure from enrollment."""
from collections import defaultdict
from datetime import datetime, timedelta
import hashlib
import json
import math
from types import SimpleNamespace

from app.models.monitoring import Subject, AdverseEvent
from app.models.agent_runtime import ClinicalRulePackage
from app.services.monitoring_rules import exposure_start, exposure_end, is_trae
from app.services.site_utils import site_display


def teae_status(ae, first_dose, last_dose, post_treatment_days):
    if first_dose is None or getattr(ae, "onset_precision", "day") != "day":
        return "UNKNOWN"
    dates = [d for d in (ae.onset_date, getattr(ae, "worsened_at", None)) if d is not None]
    if not dates:
        return "UNKNOWN"
    after = [d for d in dates if d >= first_dose]
    if not after:
        return "FALSE"
    if last_dose is not None:
        if post_treatment_days is None:
            return "UNKNOWN"
        return "TRUE" if any(d <= last_dose + timedelta(days=post_treatment_days) for d in after) else "FALSE"
    return "TRUE"


def wilson(count, n, confidence=0.95):
    if not n:
        return [None, None]
    from scipy.stats import norm
    z = float(norm.ppf((1 + confidence) / 2))
    p = count / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0, c - h), min(1, c + h)]


def welch_pvalue(group1, group2):
    if min(len(group1), len(group2)) < 2:
        return None
    from scipy.stats import ttest_ind
    value = float(ttest_ind(group1, group2, equal_var=False, nan_policy="raise").pvalue)
    return value if math.isfinite(value) else None


def _grade_value(ae):
    grade = getattr(ae, "severity_grade", None)
    if grade is None:
        return None
    return int(getattr(grade, "value", grade))


def _pct(count, n):
    return round(count / n * 100, 1) if n else None


def safety_analysis(db, study_id, cutoff=None):
    cutoff = cutoff or datetime.utcnow()
    rule = db.query(ClinicalRulePackage).filter_by(study_id=study_id, active=True).first()
    subjects = db.query(Subject).filter(Subject.study_id == study_id, Subject.created_at <= cutoff).all()
    starts = {s.id: exposure_start(s) for s in subjects}
    ends = {s.id: exposure_end(s) for s in subjects}
    aes = db.query(AdverseEvent).filter(
        AdverseEvent.subject_id.in_(starts),
        AdverseEvent.created_at <= cutoff,
        AdverseEvent.deleted_at.is_(None),
    ).all() if subjects else []
    return _summarize_safety(study_id, cutoff, rule, subjects, starts, ends, aes)


def analyze_batch_safety(study_id, snapshot, rule=None):
    cutoff = datetime.fromisoformat(snapshot["cutoff"])
    if rule is None and snapshot["rule"]:
        rule = SimpleNamespace(**snapshot["rule"])
    subjects = [SimpleNamespace(**row) for row in snapshot["subjects"]]
    starts = {s.id: _snapshot_date(s.first_dose) for s in subjects}
    ends = {s.id: _snapshot_date(s.last_dose) for s in subjects}
    aes = [
        SimpleNamespace(**{**row,
            "onset_date": _snapshot_date(row["onset_date"]),
            "worsened_at": _snapshot_date(row["worsened_at"]),
        })
        for row in snapshot["items"]
    ]
    result = _summarize_safety(study_id, cutoff, rule, subjects, starts, ends, aes, group_spectrum=True)[0]
    evidence = {**snapshot, "rule": {"version": rule.version, "definition": rule.definition} if rule else None}
    result["snapshot_hash"] = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
    return result


def _snapshot_date(value):
    return datetime.fromisoformat(value) if value else None


def _summarize_safety(study_id, cutoff, rule, subjects, starts, ends, aes, *, group_spectrum=False):
    rule_def = dict(rule.definition or {}) if rule else {}
    subject_map = {s.id: s for s in subjects}
    exposed = {s.id for s in subjects if starts[s.id] and starts[s.id] <= cutoff}
    metric = {x: set() for x in ("teae", "trae", "sae", "aesi", "grade3plus")}
    rows, unknown = [], []
    # 受试者最高等级：缺失等级单独计入 Missing，不参与最高等级比较
    max_grade_by_subject = {}
    missing_grade_subjects = set()
    spectrum = defaultdict(lambda: defaultdict(int))
    for ae in aes:
        subj = subject_map[ae.subject_id]
        effective = SimpleNamespace(
            onset_date=ae.onset_date if ae.onset_date and ae.onset_date <= cutoff else None,
            worsened_at=ae.worsened_at if ae.worsened_at and ae.worsened_at <= cutoff else None,
            onset_precision=ae.onset_precision,
        )
        status = (
            teae_status(
                effective,
                starts[subj.id],
                ends[subj.id],
                rule.definition["post_treatment_days"] if rule else None,
            )
            if rule
            else "UNKNOWN"
        )
        onset = ae.onset_date
        if onset and onset > cutoff:
            continue
        if status == "UNKNOWN":
            unknown.append(ae.id)
        flags = {
            "teae": status == "TRUE",
            "trae": is_trae(ae, rule_def),
            "sae": bool(ae.is_sae),
            "aesi": bool(ae.is_aesi),
        }
        grade = _grade_value(ae)
        flags["grade3plus"] = grade is not None and grade >= 3
        for name, hit in flags.items():
            if hit and subj.id in exposed:
                metric[name].add(subj.id)
        if subj.id in exposed and flags["teae"]:
            if grade is None:
                missing_grade_subjects.add(subj.id)
            else:
                prev = max_grade_by_subject.get(subj.id)
                if prev is None or grade > prev:
                    max_grade_by_subject[subj.id] = grade
            key = (ae.meddra_soc or "未编码", ae.meddra_pt or ae.ae_name)
            spectrum[key][subj.id] += 1
        rows.append({
            "ae_id": ae.id,
            "subject_id": subj.id,
            "site_id": subj.site_id,
            "arm_group": subj.arm_group,
            "date": (
                getattr(ae, "worsened_at", None)
                if ae.onset_date and starts[subj.id] and ae.onset_date < starts[subj.id]
                else onset
            ),
            "teae_status": status,
            **flags,
        })
    n = len(exposed)
    grades = defaultdict(int)
    for sid, g in max_grade_by_subject.items():
        grades[f"Grade {g}"] += 1
    if missing_grade_subjects - set(max_grade_by_subject):
        # 仅有缺失等级、无任何已知等级的受试者
        only_missing = missing_grade_subjects - set(max_grade_by_subject)
        if only_missing:
            grades["Missing"] = len(only_missing)

    result = {
        "study_id": study_id,
        "total_subjects": len(subjects),
        "exposed_subjects": n,
        "unknown_exposure_subjects": len(subjects) - n,
        "unknown_teae_events": len(unknown),
        "rule_version": rule.version if rule else None,
        "analysis_status": "APPROVED_RULE" if rule else "REQUIRES_RULE_APPROVAL",
        "data_cutoff": cutoff.isoformat(),
        "denominator_note": "实际给药受试者；未知暴露/TEAE 单独列示，零分母不计算发生率；Grade 按受试者最高等级",
        "grade_distribution": dict(grades),
        "grade_basis": "max_per_subject_teae",
        "soc_distribution": [],
        "pt_top20": [],
        "soc_pt_table": [],
        "by_arm_group": [],
        "empty_reason": None if subjects else "no_data",
    }
    if not rule:
        result["empty_reason"] = result.get("empty_reason") or "rule_not_approved"
    for name, ids in metric.items():
        result[name + "_count"] = len(ids)
        need_rule = name in ("teae", "grade3plus")
        result[name + "_rate"] = _pct(len(ids), n) if n and (not need_rule or rule) else None

    result["soc_distribution"], result["soc_pt_table"] = _spectrum_rows(spectrum, exposed)
    result["pt_top20"] = result["soc_pt_table"][:20]

    for arm in sorted({s.arm_group or "Unknown" for s in subjects}):
        ids = {s.id for s in subjects if (s.arm_group or "Unknown") == arm} & exposed
        row = {"arm_group": arm, "n_subjects": len(ids)}
        for name in metric:
            count = len(metric[name] & ids)
            row[f"n_subjects_with_{'ae' if name == 'teae' else name}"] = count
            need_rule = name in ("teae", "grade3plus")
            row[name + "_rate"] = _pct(count, len(ids)) if ids and (not need_rule or rule) else None
        if group_spectrum:
            row["soc_distribution"], row["soc_pt_table"] = _spectrum_rows(spectrum, ids, include_zero=True)
        result["by_arm_group"].append(row)

    snapshot = {
        "cutoff": cutoff.isoformat(),
        "rule": rule.definition if rule else None,
        "rule_version": rule.version if rule else None,
        "subjects": [(s.id, starts[s.id], ends[s.id]) for s in subjects],
        "rows": rows,
    }
    result["snapshot_hash"] = hashlib.sha256(json.dumps(snapshot, default=str, sort_keys=True).encode()).hexdigest()
    return result, rows, subjects, exposed


def _spectrum_rows(spectrum, population, *, include_zero=False):
    soc_counts = defaultdict(int)
    soc_subjects = defaultdict(set)
    table = []
    for (soc, pt), counts in spectrum.items():
        subjects = population.intersection(counts)
        if not subjects and not include_zero:
            continue
        events = sum(counts[sid] for sid in subjects)
        soc_counts[soc] += events
        soc_subjects[soc].update(subjects)
        table.append({
            "soc": soc, "pt": pt, "count": events,
            "subject_count": len(subjects),
            "subject_rate": _pct(len(subjects), len(population)),
        })
    distribution = [
        {"soc": soc, "count": soc_counts[soc], "subject_count": len(subjects),
         "subject_rate": _pct(len(subjects), len(population))}
        for soc, subjects in sorted(soc_subjects.items(), key=lambda item: (-len(item[1]), item[0]))
    ]
    table.sort(key=lambda row: (-row["subject_count"], -row["count"], row["soc"], row["pt"]))
    return distribution, table


def safety_trend(db, study_id, period="month"):
    """首期停用固定分母发生率；仅返回计数与停用说明。"""
    result, rows, subjects, exposed = safety_analysis(db, study_id)
    buckets = defaultdict(lambda: {x: set() for x in ("teae", "trae", "sae")})
    for row in rows:
        if not row["date"] or row["subject_id"] not in exposed:
            continue
        dt = row["date"]
        key = (
            dt.strftime("%Y-%m")
            if period == "month"
            else dt.strftime("%G-W%V")
            if period == "week"
            else f"{dt.year}-Q{(dt.month - 1) // 3 + 1}"
        )
        for name in buckets[key]:
            if row[name]:
                buckets[key][name].add(row["subject_id"])
    periods = sorted(buckets)
    n = len(exposed)
    out = {
        "study_id": study_id,
        "period_type": period,
        "months": periods,
        "periods": periods,
        "exposed_subjects": n,
        "ring_ratio_warnings": [],
        "rule_version": result["rule_version"],
        "unknown_teae_events": result["unknown_teae_events"],
        "rates_disabled": True,
        "disabled_reason": "首期停用固定分母月度发生率；待统计确认在险时间与删失规则后再恢复",
        "data_cutoff": result["data_cutoff"],
        "snapshot_hash": result["snapshot_hash"],
    }
    for name in ("teae", "trae", "sae"):
        out[name + "_counts"] = [len(buckets[p][name]) for p in periods]
        out[name + "_rates"] = [None for _ in periods]
    return out


def site_comparison(db, study_id):
    overall, rows, subjects, exposed = safety_analysis(db, study_id)
    sites = []
    for site_id in sorted({s.site_id or 0 for s in subjects}):
        site_subjects = [s for s in subjects if (s.site_id or 0) == site_id]
        ids = {s.id for s in site_subjects} & exposed
        if site_subjects:
            site_number, site_name = site_display(db, site_subjects[0])
        else:
            site_number, site_name = str(site_id or "unassigned"), "未分配中心"
        row = {
            "site_id": site_number if site_id else "unassigned",
            "site_name": site_name,
            "n_subjects": len(ids),
            "patient_count": len(ids),
            "anomaly_note": "仅描述，不判异（未启用已批准 KRI）",
        }
        for name in ("teae", "sae"):
            count = len({r["subject_id"] for r in rows if r[name]} & ids)
            row[name + "_count"] = count
            row[name + "_rate"] = count / len(ids) if ids and (name != "teae" or overall["rule_version"]) else None
            lo, hi = wilson(count, len(ids))
            row[name + "_ci"] = [lo, hi]
            row[name + "_ci_low"], row[name + "_ci_high"] = lo, hi
            row[name + "_anomaly"] = {
                "is_anomaly": False,
                "reason": "requires_approved_kri",
                "display": "仅描述，不判异",
            }
        sites.append(row)
    return {
        "sites": sites,
        "overall": overall,
        "study_id": study_id,
        "descriptive_only": True,
        "anomaly_note": "未启用已批准 KRI：分中心比较仅提供描述性发生率与 Wilson CI，不做异常判定",
    }
