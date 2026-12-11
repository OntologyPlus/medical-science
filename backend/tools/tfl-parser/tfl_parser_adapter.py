import os
import sys
import json
import logging
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from app.services.tfl_parser import tfl_parser

logger = logging.getLogger(__name__)


def parse_tfl(
    tfl_files: list[str],
    output_dir: Optional[str] = None,
    study_id: Optional[str] = None,
    tfl_specs: Optional[str] = None,
) -> dict:
    """
    Parse Tables, Figures, and Listings (TFLs) from clinical trial outputs.

    Args:
        tfl_files: List of TFL file paths (Excel format)
        output_dir: Output directory for structured data
        study_id: Study identifier for output organization
        tfl_specs: Path to TFL specification document (optional)

    Returns:
        Dictionary with parsed TFL data, index, report, and discrepancies
    """
    if not tfl_files:
        raise ValueError("No TFL files provided")

    start_time = datetime.now()

    target_dir = os.path.join(output_dir, study_id or "default", "tfls") if output_dir else None
    if target_dir:
        os.makedirs(os.path.join(target_dir, "tables"), exist_ok=True)
        os.makedirs(os.path.join(target_dir, "figures"), exist_ok=True)
        os.makedirs(os.path.join(target_dir, "listings"), exist_ok=True)

    all_tables = []
    all_figures = []
    all_listings = []
    discrepancies = []
    tfl_index_entries = []

    for file_path in tfl_files:
        if not os.path.exists(file_path):
            logger.warning(f"TFL file not found: {file_path}")
            discrepancies.append({
                "file": os.path.basename(file_path),
                "issue": "file_not_found",
                "description": f"File not found: {file_path}",
                "severity": "Major",
            })
            continue

        tfl_type = _detect_tfl_type(file_path)

        try:
            parsed = tfl_parser.parse_file(file_path, tfl_type=tfl_type)
        except Exception as e:
            logger.error(f"TFL parsing failed for {file_path}: {e}")
            discrepancies.append({
                "file": os.path.basename(file_path),
                "issue": "parse_error",
                "description": str(e),
                "severity": "Major",
            })
            continue

        entry = {
            "file": os.path.basename(file_path),
            "tfl_number": parsed.get("tfl_number", ""),
            "tfl_type": tfl_type,
            "title": parsed.get("title", ""),
            "headers": parsed.get("headers", []),
            "row_count": len(parsed.get("data", [])),
            "footnotes": parsed.get("footnotes", ""),
        }
        tfl_index_entries.append(entry)

        if tfl_type == "table":
            all_tables.append(parsed)
            if target_dir:
                tfl_id = _sanitize_filename(parsed.get("tfl_number", "table"))
                table_path = os.path.join(target_dir, "tables", f"{tfl_id}_structured.json")
                with open(table_path, "w", encoding="utf-8") as f:
                    json.dump(parsed, f, indent=2, ensure_ascii=False)
        elif tfl_type == "figure":
            all_figures.append(parsed)
            if target_dir:
                fig_id = _sanitize_filename(parsed.get("tfl_number", "figure"))
                fig_path = os.path.join(target_dir, "figures", f"{fig_id}_data.json")
                with open(fig_path, "w", encoding="utf-8") as f:
                    json.dump(parsed, f, indent=2, ensure_ascii=False)
        elif tfl_type == "listing":
            all_listings.append(parsed)
            if target_dir:
                listing_id = _sanitize_filename(parsed.get("tfl_number", "listing"))
                listing_path = os.path.join(target_dir, "listings", f"{listing_id}.json")
                with open(listing_path, "w", encoding="utf-8") as f:
                    json.dump(parsed, f, indent=2, ensure_ascii=False)

    if tfl_specs:
        discrepancies.extend(_check_against_specs(tfl_index_entries, tfl_specs))

    parse_time = (datetime.now() - start_time).total_seconds()

    index_path = None
    report_path = None
    if output_dir:
        index_path = os.path.join(target_dir, "tfl_index.json")
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(tfl_index_entries, f, indent=2, ensure_ascii=False)

        report = {
            "study": study_id or "default",
            "parse_date": datetime.now().isoformat(),
            "total_tfls_processed": len(tfl_files),
            "tables": len(all_tables),
            "figures": len(all_figures),
            "listings": len(all_listings),
            "parse_success_rate": f"{(len(all_tables) + len(all_figures) + len(all_listings)) / max(len(tfl_files), 1) * 100:.1f}%",
            "discrepancies_found": len(discrepancies),
            "major_discrepancies": sum(1 for d in discrepancies if d.get("severity") == "Major"),
            "minor_discrepancies": sum(1 for d in discrepancies if d.get("severity") == "Minor"),
            "parse_time": f"{parse_time:.2f}s",
        }
        report_path = os.path.join(target_dir, "tfl_parse_report.json")
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    return {
        "tables": all_tables,
        "figures": all_figures,
        "listings": all_listings,
        "tfl_index": index_path,
        "parse_report": report_path,
        "discrepancies": discrepancies,
    }


def _detect_tfl_type(file_path: str) -> str:
    basename = os.path.basename(file_path).lower()
    if "figure" in basename or "fig" in basename:
        return "figure"
    if "listing" in basename or "lst" in basename:
        return "listing"
    return "table"


def _sanitize_filename(name: str) -> str:
    return "".join(c if c.isalnum() or c in "._-" else "_" for c in name).strip("._ ")


def _check_against_specs(entries: list[dict], specs_path: str) -> list[dict]:
    discrepancies = []
    try:
        with open(specs_path, "r", encoding="utf-8") as f:
            specs = json.load(f)
        expected_ids = set(s.get("tfl_id", "") for s in specs if isinstance(s, dict))
        actual_ids = set(e.get("tfl_number", "") for e in entries)
        for missing_id in expected_ids - actual_ids:
            if missing_id:
                discrepancies.append({
                    "file": missing_id,
                    "issue": "missing_tfl",
                    "description": f"Expected TFL {missing_id} not found in parsed files",
                    "severity": "Major",
                })
    except Exception as e:
        logger.warning(f"Could not validate against specs: {e}")
    return discrepancies


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Parse TFL files")
    parser.add_argument("tfl_files", nargs="+", help="List of TFL file paths")
    parser.add_argument("--output-dir", help="Output directory")
    parser.add_argument("--study-id", help="Study identifier")
    parser.add_argument("--tfl-specs", help="Path to TFL specification document")
    args = parser.parse_args()

    result = parse_tfl(
        tfl_files=args.tfl_files,
        output_dir=args.output_dir,
        study_id=args.study_id,
        tfl_specs=args.tfl_specs,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
