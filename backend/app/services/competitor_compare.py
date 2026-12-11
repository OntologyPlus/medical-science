"""跨试验描述性对照：汇总 ClinicalTrials.gov 结果字段，不做推断性统计。"""
from __future__ import annotations

import logging

from app.services.ctgov_crawler import ctgov_crawler

logger = logging.getLogger(__name__)


def _flatten_outcome_rows(nct_id: str, outcomes: list[dict], outcome_type: str) -> list[dict]:
    rows = []
    for outcome in outcomes or []:
        measure = outcome.get("measure") or outcome.get("title") or ""
        time_frame = outcome.get("time_frame") or outcome.get("timeframe") or ""
        units = outcome.get("units") or outcome.get("unitOfMeasure") or ""
        results = outcome.get("results") or []
        if not results:
            rows.append({
                "nct_id": nct_id,
                "outcome_type": outcome_type,
                "measure": measure,
                "time_frame": time_frame,
                "units": units,
                "group_title": None,
                "param_value": None,
                "dispersion_value": None,
                "p_value": None,
            })
            continue
        for result in results:
            param_values = result.get("param_values") or []
            dispersion_values = result.get("dispersion_values") or []
            p_values = result.get("p_values") or []
            rows.append({
                "nct_id": nct_id,
                "outcome_type": outcome_type,
                "measure": measure,
                "time_frame": time_frame,
                "units": units,
                "group_title": result.get("group_title") or result.get("group_id"),
                "param_value": param_values[0] if param_values else None,
                "dispersion_value": dispersion_values[0] if dispersion_values else None,
                "p_value": p_values[0] if p_values else None,
            })
    return rows


def compare_trial_results(nct_ids: list[str]) -> dict:
    """按 NCT 拉取结果并生成并列表。仅描述性对照。"""
    cleaned = []
    seen = set()
    for raw in nct_ids or []:
        nct = (raw or "").strip().upper()
        if not nct or nct in seen:
            continue
        seen.add(nct)
        cleaned.append(nct)
    if len(cleaned) < 2:
        raise ValueError("至少需要两个不同的 NCT 编号")
    if len(cleaned) > 8:
        raise ValueError("一次最多对照 8 项试验")

    trials = []
    rows = []
    for nct_id in cleaned:
        try:
            payload = ctgov_crawler.extract_trial_results(nct_id) or {}
        except Exception as e:
            logger.warning("Failed to extract results for %s: %s", nct_id, e)
            payload = {"nct_id": nct_id, "has_results": False, "message": str(e)}
        trials.append({
            "nct_id": nct_id,
            "has_results": bool(payload.get("has_results")),
            "message": payload.get("message"),
            "primary_outcome_count": len(payload.get("primary_outcomes") or []),
            "secondary_outcome_count": len(payload.get("secondary_outcomes") or []),
            "serious_ae_terms": len((payload.get("adverse_events") or {}).get("serious_events") or []),
        })
        if not payload.get("has_results"):
            continue
        rows.extend(_flatten_outcome_rows(nct_id, payload.get("primary_outcomes") or [], "primary"))
        rows.extend(_flatten_outcome_rows(nct_id, payload.get("secondary_outcomes") or [], "secondary"))

    measure_keys = sorted({(r["outcome_type"], r["measure"], r["time_frame"]) for r in rows})
    matrix = []
    for outcome_type, measure, time_frame in measure_keys:
        entry = {
            "outcome_type": outcome_type,
            "measure": measure,
            "time_frame": time_frame,
            "by_nct": {},
        }
        for nct_id in cleaned:
            matches = [
                r for r in rows
                if r["nct_id"] == nct_id
                and r["outcome_type"] == outcome_type
                and r["measure"] == measure
                and r["time_frame"] == time_frame
            ]
            entry["by_nct"][nct_id] = [
                {
                    "group_title": m.get("group_title"),
                    "param_value": m.get("param_value"),
                    "dispersion_value": m.get("dispersion_value"),
                    "p_value": m.get("p_value"),
                    "units": m.get("units"),
                }
                for m in matches
            ] or None
        matrix.append(entry)

    return {
        "nct_ids": cleaned,
        "note": "描述性对照表，不进行跨试验推断或合并分析。数值以 ClinicalTrials.gov 结果模块为准。",
        "trials": trials,
        "rows": rows,
        "matrix": matrix,
    }
