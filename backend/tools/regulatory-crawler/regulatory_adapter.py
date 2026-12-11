import os
import sys
import json
import logging
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from app.services.crawler.regulatory import regulatory_crawler

logger = logging.getLogger(__name__)


def crawl_regulatory(
    drug_name: Optional[str] = None,
    agency: Optional[str] = None,
    search_type: str = "all",
    therapeutic_area: Optional[str] = None,
) -> list[dict]:
    """
    Crawl regulatory agency websites for drug approval information.

    Args:
        drug_name: Drug name (generic or brand)
        agency: Target regulatory agency (FDA, EMA, NMPA, PMDA)
        search_type: Type of regulatory information (approval, safety, guidance, all)
        therapeutic_area: Therapeutic area for guidance search

    Returns:
        List of regulatory information objects
    """
    if not drug_name:
        raise ValueError("drug_name is required")

    results = []

    target_agencies = [agency.lower()] if agency else ["fda", "ema", "cde", "pmda"]

    for ag in target_agencies:
        if ag == "fda":
            results.extend(_search_fda(drug_name))
        elif ag == "ema":
            results.extend(_search_ema(drug_name))
        elif ag in ("nmpa", "cde"):
            results.extend(_search_cde(drug_name))
        elif ag == "pmda":
            results.extend(_search_pmda(drug_name))

    if therapeutic_area:
        results = [
            r for r in results
            if therapeutic_area.lower() in (r.get("indication") or "").lower()
        ]

    return results


def _search_fda(drug_name: str) -> list[dict]:
    try:
        approvals = regulatory_crawler.search_fda_approvals(drug_name=drug_name)
        results = []
        for item in approvals:
            results.append({
                "drug_name": item.get("drug_name", ""),
                "agency": "FDA",
                "application_number": item.get("ndc_code", ""),
                "approval_date": item.get("approval_date", ""),
                "applicant": item.get("manufacturer", ""),
                "indication": "",
                "formulation": item.get("dosage_form", ""),
                "review_type": "",
                "orphan_drug": False,
                "accelerated_approval": False,
                "related_documents": [],
                "retrieval_date": datetime.now().strftime("%Y-%m-%d"),
                "region": "us",
            })
        return results
    except Exception as e:
        logger.error(f"FDA search failed for {drug_name}: {e}")
        return []


def _search_ema(drug_name: str) -> list[dict]:
    try:
        approvals = regulatory_crawler.search_ema_approvals(drug_name=drug_name)
        results = []
        for item in approvals:
            results.append({
                "drug_name": item.get("drug_name", drug_name),
                "agency": "EMA",
                "application_number": item.get("application_number", ""),
                "approval_date": item.get("approval_date", ""),
                "applicant": item.get("applicant", ""),
                "indication": item.get("indication", ""),
                "formulation": item.get("formulation", ""),
                "review_type": item.get("review_type", ""),
                "orphan_drug": item.get("orphan_drug", False),
                "accelerated_approval": item.get("accelerated_approval", False),
                "related_documents": [],
                "retrieval_date": datetime.now().strftime("%Y-%m-%d"),
                "region": "eu",
            })
        return results
    except Exception as e:
        logger.error(f"EMA search failed for {drug_name}: {e}")
        return []


def _search_cde(drug_name: str) -> list[dict]:
    try:
        acceptances = regulatory_crawler.search_cde_acceptances(drug_name=drug_name)
        results = []
        for item in acceptances:
            results.append({
                "drug_name": item.get("drug_name", drug_name),
                "agency": "NMPA/CDE",
                "application_number": item.get("application_number", ""),
                "approval_date": item.get("acceptance_date", ""),
                "applicant": item.get("applicant", ""),
                "indication": item.get("indication", ""),
                "formulation": item.get("formulation", ""),
                "review_type": item.get("review_type", ""),
                "orphan_drug": item.get("orphan_drug", False),
                "accelerated_approval": item.get("accelerated_approval", False),
                "related_documents": [],
                "retrieval_date": datetime.now().strftime("%Y-%m-%d"),
                "region": "cn",
            })
        return results
    except Exception as e:
        logger.error(f"CDE search failed for {drug_name}: {e}")
        return []


def _search_pmda(drug_name: str) -> list[dict]:
    try:
        approvals = regulatory_crawler.search_pmda_approvals(drug_name=drug_name)
        results = []
        for item in approvals:
            results.append({
                "drug_name": item.get("drug_name", drug_name),
                "agency": "PMDA",
                "application_number": item.get("application_number", ""),
                "approval_date": item.get("approval_date", ""),
                "applicant": item.get("applicant", ""),
                "indication": item.get("indication", ""),
                "formulation": item.get("formulation", ""),
                "review_type": item.get("review_type", ""),
                "orphan_drug": item.get("orphan_drug", False),
                "accelerated_approval": item.get("accelerated_approval", False),
                "related_documents": [],
                "retrieval_date": datetime.now().strftime("%Y-%m-%d"),
                "region": "jp",
            })
        return results
    except Exception as e:
        logger.error(f"PMDA search failed for {drug_name}: {e}")
        return []


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Crawl regulatory agency databases")
    parser.add_argument("drug_name", help="Drug name to search")
    parser.add_argument("--agency", choices=["FDA", "EMA", "NMPA", "PMDA"], help="Target agency")
    parser.add_argument("--search-type", default="all", choices=["approval", "safety", "guidance", "all"])
    parser.add_argument("--therapeutic-area", help="Therapeutic area")
    args = parser.parse_args()

    result = crawl_regulatory(
        drug_name=args.drug_name,
        agency=args.agency,
        search_type=args.search_type,
        therapeutic_area=args.therapeutic_area,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
