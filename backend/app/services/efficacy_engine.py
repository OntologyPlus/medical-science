"""
疗效数据计算引擎
实现需求文档 2.1.1.1: 疗效监测全部功能
- 个例疗效数据
- 群体疗效统计（均值±标准差/中位数/Q1/Q3）
- 分组对比（含 p 值）
- 异常规则引擎
"""

from typing import Optional
from datetime import datetime, timedelta
from collections import defaultdict
import math
import statistics

from sqlalchemy.orm import Session
from sqlalchemy import func, and_

from app.models.monitoring import (
    Study, Subject, Visit, EfficacyEndpoint, EndpointType
)
from app.services.monitoring_rules import (
    active_rule_definition,
    is_baseline_visit,
    resolve_baseline_value,
)


def _higher_is_worse(endpoint_name: str) -> bool:
    """PASI/DLQI 等评分升高为恶化；未标注的默认按评分类处理。"""
    n = (endpoint_name or "").lower()
    if any(k in n for k in ("应答", "缓解", "egfr", "hgb", "血红蛋白")):
        return False
    return True


def _is_worse(prev: float, curr: float, higher_is_worse: bool) -> bool:
    return curr > prev if higher_is_worse else curr < prev


def _percentile(data: list, q: float) -> float:
    if not data:
        return 0.0
    sorted_data = sorted(data)
    k = (len(sorted_data) - 1) * q
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_data[int(k)]
    d0 = sorted_data[int(f)] * (c - k)
    d1 = sorted_data[int(c)] * (k - f)
    return d0 + d1


def _t_test(group1: list, group2: list) -> float:
    from app.services.clinical_statistics import welch_pvalue
    return welch_pvalue(group1, group2)


def _t_cdf(t: float, df: int) -> float:
    if df <= 0:
        return 0.5
    x = df / (df + t * t)
    a = _beta_inc(df / 2.0, 0.5, x)
    return 1.0 - 0.5 * a


def _beta_inc(a: float, b: float, x: float) -> float:
    if x < 0 or x > 1:
        return 0.0
    return _regularized_incomplete_beta(a, b, x)


def _regularized_incomplete_beta(a: float, b: float, x: float, it: int = 200) -> float:
    if x == 0:
        return 0.0
    if x == 1:
        return 1.0
    front = _ln_gamma(a + b) - _ln_gamma(a) - _ln_gamma(b)
    front += a * math.log(x) + b * math.log(1 - x)
    front = math.exp(front)
    if x < (a + 1) / (a + b + 2):
        return front * _beta_cf(a, b, x, it) / a
    return 1.0 - front * _beta_cf(b, a, 1 - x, it) / b


def _beta_cf(a: float, b: float, x: float, it: int) -> float:
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < 1e-30:
        d = 1e-30
    d = 1.0 / d
    h = d
    for m in range(1, it + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-10:
            break
    return h


def _ln_gamma(xx: float) -> float:
    cof = [76.18009172947146, -86.50532032941677, 24.01409824083091,
           -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5]
    y, tmp = xx, xx
    ser = 1.000000000190015
    for j in range(6):
        y += 1.0
        ser += cof[j] / y
    return 0.5 * math.log(2 * math.pi) + (tmp - 0.5) * math.log(tmp + 4.5) - (tmp + 4.5) + math.log(ser)


class EfficacyAlert:
    id: int = 0
    subject_id: int = 0
    subject_number: str = ""
    endpoint_name: str = ""
    visit: str = ""
    alert_type: str = ""
    severity: str = ""
    value: float = 0.0
    baseline_value: Optional[float] = None
    threshold: Optional[float] = None
    message: str = ""
    identified_at: datetime = None


class EfficacyEngine:

    def get_subject_efficacy(
        self,
        db: Session,
        subject_id: int,
        endpoint_name: Optional[str] = None,
    ) -> list[dict]:
        subj = db.query(Subject).filter(Subject.id == subject_id).first()
        if not subj:
            return []

        query = db.query(EfficacyEndpoint, Visit).join(
            Visit, EfficacyEndpoint.visit_id == Visit.id, isouter=True
        ).filter(EfficacyEndpoint.subject_id == subject_id)

        if endpoint_name:
            query = query.filter(EfficacyEndpoint.endpoint_name == endpoint_name)

        query = query.order_by(Visit.visit_number, EfficacyEndpoint.id)
        rows = query.all()

        rule_def = active_rule_definition(db, subj.study_id) if getattr(subj, "study_id", None) else {}
        results = []
        for ep, visit in rows:
            results.append({
                "id": ep.id,
                "subject_id": subject_id,
                "subject_number": subj.subject_number,
                "visit": visit.visit_name if visit else (f"V{ep.visit_id}" if ep.visit_id else "未关联访视"),
                "visit_number": visit.visit_number if visit else None,
                "is_baseline": is_baseline_visit(visit, definition=rule_def),
                "endpoint_name": ep.endpoint_name,
                "endpoint_type": ep.endpoint_type.value if ep.endpoint_type else None,
                "value": ep.value,
                "unit": ep.unit,
                "baseline_value": None,
                "baseline_missing": False,
                "lower_normal": None,
                "upper_normal": None,
                "change_from_baseline": None,
                "pct_change": None,
            })

        baseline, missing, note = resolve_baseline_value(results, rule_def)
        for r in results:
            r["baseline_value"] = baseline
            r["baseline_missing"] = missing
            r["baseline_note"] = note
            if baseline is not None and r["value"] is not None:
                r["change_from_baseline"] = r["value"] - baseline
                r["pct_change"] = ((r["value"] - baseline) / baseline * 100) if baseline != 0 else None
            elif missing and not r.get("is_baseline"):
                r["change_from_baseline"] = None
                r["pct_change"] = None

        return results

    def compute_population_efficacy(
        self,
        db: Session,
        study_id: int,
        endpoint_name: str,
    ) -> dict:
        study = db.query(Study).filter(Study.id == study_id).first()
        if not study:
            return {"visits": [], "statistics": {}}

        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
        subject_ids = [s.id for s in subjects]

        if not subject_ids:
            return {"visits": [], "statistics": {}}

        rows = db.query(EfficacyEndpoint, Visit).join(
            Visit, EfficacyEndpoint.visit_id == Visit.id, isouter=True
        ).filter(
            EfficacyEndpoint.subject_id.in_(subject_ids),
            EfficacyEndpoint.endpoint_name == endpoint_name,
        ).order_by(Visit.visit_number).all()

        visit_groups: dict[int, list] = defaultdict(list)
        visit_names: dict[int, str] = {}
        for ep, visit in rows:
            vn = visit.visit_number if visit else 0
            visit_names[vn] = visit.visit_name if visit else f"V{vn}"
            if ep.value is not None:
                visit_groups[vn].append(ep.value)

        visit_stats = {}
        for vn in sorted(visit_groups.keys()):
            values = visit_groups[vn]
            if values:
                visit_stats[vn] = {
                    "visit_name": visit_names[vn],
                    "visit_number": vn,
                    "n": len(values),
                    "mean": statistics.mean(values),
                    "std": statistics.stdev(values) if len(values) > 1 else 0,
                    "median": statistics.median(values),
                    "q1": _percentile(values, 0.25),
                    "q3": _percentile(values, 0.75),
                    "min": min(values),
                    "max": max(values),
                }

        rule_def = active_rule_definition(db, study_id)
        baseline_vn = None
        for vn, stats in visit_stats.items():
            if is_baseline_visit(None, visit_name=stats.get("visit_name"), visit_number=vn, definition=rule_def):
                baseline_vn = vn
                break
        baseline_missing = False
        if baseline_vn is None and visit_stats and rule_def.get("baseline_fallback_to_first_visit"):
            baseline_vn = min(visit_stats.keys())
        elif baseline_vn is None and visit_stats:
            baseline_missing = True
        baseline_mean = visit_stats.get(baseline_vn, {}).get("mean") if baseline_vn is not None else None
        for vn, stats in visit_stats.items():
            if baseline_mean is not None:
                stats["change_from_baseline"] = stats["mean"] - baseline_mean
                stats["pct_change"] = ((stats["mean"] - baseline_mean) / baseline_mean * 100) if baseline_mean != 0 else None
            else:
                stats["change_from_baseline"] = None
                stats["pct_change"] = None
                stats["baseline_missing"] = baseline_missing

        visits = sorted(visit_stats.keys())
        return {
            "study_id": study_id,
            "endpoint_name": endpoint_name,
            "baseline_missing": baseline_missing,
            "visits": [visit_stats[vn]["visit_name"] for vn in visits],
            "visit_numbers": visits,
            "statistics": {vn: visit_stats[vn] for vn in visits},
        }

    def compute_group_compare(
        self,
        db: Session,
        study_id: int,
        endpoint_name: str,
    ) -> dict:
        study = db.query(Study).filter(Study.id == study_id).first()
        if not study:
            return {"groups": {}, "p_values": {}}

        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
        groups: dict[str, list] = defaultdict(list)
        for s in subjects:
            groups[s.arm_group or "Unknown"].append(s.id)

        result: dict = {
            "study_id": study_id,
            "endpoint_name": endpoint_name,
            "groups": {},
            "p_values": {},
        }

        for arm, subj_ids in groups.items():
            rows = db.query(EfficacyEndpoint, Visit).join(
                Visit, EfficacyEndpoint.visit_id == Visit.id, isouter=True
            ).filter(
                EfficacyEndpoint.subject_id.in_(subj_ids),
                EfficacyEndpoint.endpoint_name == endpoint_name,
            ).all()

            visit_vals: dict[int, list] = defaultdict(list)
            visit_names: dict[int, str] = {}
            for ep, visit in rows:
                vn = visit.visit_number if visit else 0
                visit_names[vn] = visit.visit_name if visit else f"V{vn}"
                if ep.value is not None:
                    visit_vals[vn].append(ep.value)

            group_stats = {}
            for vn in sorted(visit_vals.keys()):
                values = visit_vals[vn]
                group_stats[vn] = {
                    "visit_name": visit_names[vn],
                    "visit_number": vn,
                    "n": len(values),
                    "mean": statistics.mean(values),
                    "std": statistics.stdev(values) if len(values) > 1 else 0,
                    "median": statistics.median(values),
                }
            result["groups"][arm] = group_stats

        group_names = sorted(groups.keys())
        for i in range(len(group_names)):
            for j in range(i + 1, len(group_names)):
                g1, g2 = group_names[i], group_names[j]
                key = f"{g1} vs {g2}"
                p_values = {}
                g1_stats = result["groups"].get(g1, {})
                g2_stats = result["groups"].get(g2, {})
                all_vns = sorted(set(g1_stats.keys()) | set(g2_stats.keys()))
                for vn in all_vns:
                    vals1 = db.query(EfficacyEndpoint.value).join(Visit).join(Subject).filter(
                        Subject.study_id == study_id,
                        Subject.arm_group == g1,
                        EfficacyEndpoint.endpoint_name == endpoint_name,
                        Visit.visit_number == vn,
                        EfficacyEndpoint.value.isnot(None),
                    ).all()
                    vals2 = db.query(EfficacyEndpoint.value).join(Visit).join(Subject).filter(
                        Subject.study_id == study_id,
                        Subject.arm_group == g2,
                        EfficacyEndpoint.endpoint_name == endpoint_name,
                        Visit.visit_number == vn,
                        EfficacyEndpoint.value.isnot(None),
                    ).all()
                    v1 = [v[0] for v in vals1]
                    v2 = [v[0] for v in vals2]
                    p_values[visit_names.get(vn, f"V{vn}")] = _t_test(v1, v2)
                result["p_values"][key] = p_values

        return result

    def detect_efficacy_alerts(
        self,
        db: Session,
        study_id: int,
    ) -> list[EfficacyAlert]:
        rule_def = active_rule_definition(db, study_id)
        if not rule_def.get("efficacy_alerts_enabled"):
            return []
        threshold = float(rule_def.get("efficacy_alert_pct_threshold") or 50)
        consecutive_n = int(rule_def.get("efficacy_alert_consecutive_visits") or 2)
        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
        alerts: list[EfficacyAlert] = []

        for subj in subjects:
            efficacy_data = self.get_subject_efficacy(db, subj.id)

            by_endpoint: dict[str, list] = defaultdict(list)
            for record in efficacy_data:
                by_endpoint[record["endpoint_name"]].append(record)

            for endpoint_name, records in by_endpoint.items():
                sorted_records = sorted(records, key=lambda r: r["visit_number"] or 0)
                worse_up = _higher_is_worse(endpoint_name)

                baseline = None
                for r in sorted_records:
                    if r.get("is_baseline") and r["value"] is not None:
                        baseline = r["value"]
                    if r.get("baseline_missing"):
                        continue
                    if baseline is not None and r["value"] is not None and not r.get("is_baseline"):
                        if not _is_worse(baseline, r["value"], worse_up):
                            continue
                        change = abs(r["value"] - baseline)
                        pct = (change / abs(baseline) * 100) if baseline else 0
                        if pct > threshold:
                            alert = EfficacyAlert()
                            alert.subject_id = subj.id
                            alert.subject_number = subj.subject_number
                            alert.endpoint_name = endpoint_name
                            alert.visit = r["visit"]
                            alert.alert_type = "single_threshold_violation"
                            alert.severity = "warning"
                            alert.value = r["value"]
                            alert.baseline_value = baseline
                            alert.threshold = threshold
                            alert.message = (
                                f"{subj.subject_number} 在 {r['visit']} 的 {endpoint_name} "
                                f"较基线恶化 {pct:.1f}%（阈值 {threshold}%）"
                            )
                            alert.identified_at = datetime.now()
                            alerts.append(alert)

                need = consecutive_n
                for i in range(need, len(sorted_records)):
                    window = sorted_records[i - need + 1:i + 1]
                    values = [r.get("value") for r in window]
                    if any(v is None for v in values):
                        continue
                    if all(_is_worse(values[j], values[j + 1], worse_up) for j in range(len(values) - 1)):
                        alert = EfficacyAlert()
                        alert.subject_id = subj.id
                        alert.subject_number = subj.subject_number
                        alert.endpoint_name = endpoint_name
                        alert.visit = sorted_records[i]["visit"]
                        alert.alert_type = "continuous_deterioration"
                        alert.severity = "critical"
                        alert.value = values[-1]
                        alert.message = f"{subj.subject_number} 的 {endpoint_name} 连续 {need} 个访视恶化"
                        alert.identified_at = datetime.now()
                        alerts.append(alert)

        primary_names = {
            name
            for (name,) in db.query(EfficacyEndpoint.endpoint_name)
            .join(Subject, EfficacyEndpoint.subject_id == Subject.id)
            .filter(Subject.study_id == study_id, EfficacyEndpoint.endpoint_type == EndpointType.primary)
            .distinct()
            .all()
        }
        for subj in subjects:
            existing = {
                e[0]
                for e in db.query(EfficacyEndpoint.endpoint_name)
                .filter(EfficacyEndpoint.subject_id == subj.id)
                .distinct()
                .all()
            }
            for ep_name in primary_names:
                if ep_name not in existing:
                    alert = EfficacyAlert()
                    alert.subject_id = subj.id
                    alert.subject_number = subj.subject_number
                    alert.endpoint_name = ep_name
                    alert.visit = "N/A"
                    alert.alert_type = "missing_endpoint"
                    alert.severity = "warning"
                    alert.message = f"{subj.subject_number} 缺失主要终点: {ep_name}"
                    alert.identified_at = datetime.now()
                    alerts.append(alert)

        return alerts


efficacy_engine = EfficacyEngine()
