import os
import sys
import json
import logging
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from app.services.crawler.clinicaltrials_gov import clinicaltrials_crawler

logger = logging.getLogger(__name__)


def crawl_ct_gov(
    condition: Optional[str] = None,
    intervention: Optional[str] = None,
    sponsor: Optional[str] = None,
    status: Optional[str] = None,
    phase: Optional[str] = None,
    page_size: int = 100,
) -> list[dict]:
    """
    Crawl and extract clinical trial data from ClinicalTrials.gov registry.

    Args:
        condition: Condition/disease to search
        intervention: Intervention/drug name
        sponsor: Sponsor name
        status: Comma-separated status filter (e.g., "RECRUITING,COMPLETED")
        phase: Phase filter (e.g., "PHASE3")
        page_size: Results per page (max 1000)

    Returns:
        List of parsed trial objects
    """
    if not condition and not intervention and not sponsor:
        raise ValueError("At least one of condition, intervention, or sponsor is required")

    if condition:
        trials = clinicaltrials_crawler.search_trials(
            condition=condition,
            intervention=intervention,
            phase=phase,
            status=status,
            limit=page_size,
        )
    else:
        trials = []

    formatted_trials = []
    for trial in trials:
        formatted_trials.append({
            "nct_id": trial.get("nct_id"),
            "title": trial.get("title"),
            "status": trial.get("status"),
            "phase": [trial.get("phase")] if trial.get("phase") else [],
            "study_type": "Interventional",
            "condition": trial.get("condition", []),
            "intervention": trial.get("intervention", []),
            "sponsor": trial.get("sponsor"),
            "start_date": _format_date(trial.get("start_date")),
            "completion_date": _format_date(trial.get("completion_date")),
            "enrollment": trial.get("enrollment_count") or trial.get("design", {}).get("enrollment"),
            "locations": trial.get("locations", []),
            "results_available": trial.get("results_available", False),
            "url": f"https://clinicaltrials.gov/study/{trial.get('nct_id', '')}" if trial.get("nct_id") else "",
        })

    return formatted_trials


def get_ct_gov_trial(nct_id: str) -> Optional[dict]:
    """
    Get detailed information for a single clinical trial by NCT ID.

    Args:
        nct_id: ClinicalTrials.gov identifier (e.g., "NCT01234567")

    Returns:
        Parsed trial object or None if not found
    """
    if not nct_id:
        raise ValueError("nct_id is required")

    trial = clinicaltrials_crawler.get_trial_detail(nct_id)
    if not trial:
        return None

    return {
        "nct_id": trial.get("nct_id"),
        "title": trial.get("title"),
        "status": trial.get("status"),
        "phase": [trial.get("phase")] if trial.get("phase") else [],
        "study_type": "Interventional",
        "condition": trial.get("condition", []),
        "intervention": trial.get("intervention", []),
        "sponsor": trial.get("sponsor"),
        "start_date": _format_date(trial.get("start_date")),
        "completion_date": _format_date(trial.get("completion_date")),
        "enrollment": trial.get("enrollment_count") or trial.get("design", {}).get("enrollment"),
        "locations": trial.get("locations", []),
        "results_available": trial.get("results_available", False),
        "url": f"https://clinicaltrials.gov/study/{trial.get('nct_id', '')}" if trial.get("nct_id") else "",
    }


def get_ct_gov_results(nct_id: str) -> Optional[dict]:
    """
    Get results data for a specific clinical trial.

    Args:
        nct_id: ClinicalTrials.gov identifier

    Returns:
        Results data or None if not available
    """
    return clinicaltrials_crawler.get_trial_results(nct_id)


def _format_date(date_obj) -> str:
    if date_obj is None:
        return ""
    if hasattr(date_obj, "strftime"):
        return date_obj.strftime("%Y-%m-%d")
    return str(date_obj)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Crawl ClinicalTrials.gov")
    parser.add_argument("--condition", help="Condition/disease to search")
    parser.add_argument("--intervention", help="Intervention/drug name")
    parser.add_argument("--sponsor", help="Sponsor name")
    parser.add_argument("--status", help="Status filter")
    parser.add_argument("--phase", help="Phase filter")
    parser.add_argument("--page-size", type=int, default=100, help="Results per page")
    parser.add_argument("--nct-id", help="Get single trial by NCT ID")
    args = parser.parse_args()

    if args.nct_id:
        result = get_ct_gov_trial(args.nct_id)
    else:
        result = crawl_ct_gov(
            condition=args.condition,
            intervention=args.intervention,
            sponsor=args.sponsor,
            status=args.status,
            phase=args.phase,
            page_size=args.page_size,
        )

    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
