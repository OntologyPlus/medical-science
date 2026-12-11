"""Expedited ICSR reporting clock (FDA 21 CFR 312.32 / EU 2010/84 / NMPA).

Day 0 is the date the sponsor first received the information.
Fatal or life-threatening unexpected serious cases: 7 calendar days.
Other serious unexpected cases: 15 calendar days.
Non-serious cases have no expedited clock.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional

DEATH_CRITERIA = {"death", "fatal"}
LIFE_THREATENING_CRITERIA = {"life_threatening", "life-threatening", "lifethreatening"}
RELATED = {"certain", "probable", "possible"}


def _criteria(raw: Any) -> set[str]:
    if not raw:
        return set()
    if isinstance(raw, str):
        return {raw.strip().lower()}
    return {str(x).strip().lower() for x in raw if x}


def compute_reporting_clock(
    *,
    seriousness: Optional[str],
    is_susar: bool,
    seriousness_criteria: Any,
    expectedness: Optional[str],
    causality: Optional[str],
    outcome: Optional[str],
    report_received_date: Optional[datetime],
    created_at: Optional[datetime] = None,
    now: Optional[datetime] = None,
) -> dict:
    """Return clock_type, day0, deadline, remaining_days, status.

    clock_type is one of: 7day, 15day, none.
    status is one of: not_applicable, on_track, due_soon (≤2 days), overdue.
    """
    now = now or datetime.now()
    day0 = report_received_date or created_at or now
    criteria = _criteria(seriousness_criteria)
    outcome_l = (outcome or "").lower()
    expected_l = (expectedness or "").lower()
    causality_l = (causality or "").lower()
    serious = (seriousness or "").lower() == "serious" or bool(criteria) or is_susar

    death_or_lt = bool(criteria & DEATH_CRITERIA) or bool(criteria & LIFE_THREATENING_CRITERIA) or outcome_l == "fatal"
    unexpected = expected_l in {"unexpected", ""} or expected_l is None
    related = causality_l in RELATED or causality_l == ""

    clock_type = "none"
    if serious and (is_susar or (unexpected and related) or death_or_lt):
        clock_type = "7day" if death_or_lt else "15day"

    deadline = None
    remaining = None
    status = "not_applicable"
    if clock_type == "7day":
        deadline = day0 + timedelta(days=7)
    elif clock_type == "15day":
        deadline = day0 + timedelta(days=15)

    if deadline is not None:
        remaining = (deadline.date() - now.date()).days
        if remaining < 0:
            status = "overdue"
        elif remaining <= 2:
            status = "due_soon"
        else:
            status = "on_track"

    return {
        "clock_type": clock_type,
        "day0": day0,
        "regulatory_deadline": deadline,
        "remaining_days": remaining,
        "clock_status": status,
        "expedited": clock_type != "none",
        "submission_type": f"icsr_{clock_type}" if clock_type != "none" else None,
    }
