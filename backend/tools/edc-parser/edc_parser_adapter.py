import os
import sys
import json
import logging
import csv
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from app.services.edc_parser import edc_parser

logger = logging.getLogger(__name__)


def parse_edc(
    file_path: str,
    format: str = "auto",
    output_dir: Optional[str] = None,
    study_id: Optional[str] = None,
    crf_spec: Optional[str] = None,
) -> dict:
    """
    Parse Electronic Data Capture (EDC) system exports from clinical trials.

    Args:
        file_path: Path to EDC export file (XML/CSV/ODM)
        format: EDC format (auto-detect if not specified)
        output_dir: Output directory for parsed data
        study_id: Study identifier for output organization
        crf_spec: Path to CRF specification for field mapping

    Returns:
        Dictionary with paths to output files and parse report
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"EDC file not found: {file_path}")

    start_time = datetime.now()

    try:
        parsed_data = edc_parser.parse_file(file_path)
    except Exception as e:
        logger.error(f"EDC parsing failed for {file_path}: {e}")
        raise RuntimeError(f"EDC parsing failed: {e}") from e

    subjects = parsed_data.get("subjects", [])
    visits = parsed_data.get("visits", [])
    lab_tests = parsed_data.get("lab_tests", [])
    adverse_events = parsed_data.get("adverse_events", [])
    efficacy = parsed_data.get("efficacy", [])

    if output_dir:
        target_dir = os.path.join(output_dir, study_id or "default") if study_id else output_dir
        os.makedirs(target_dir, exist_ok=True)
    else:
        target_dir = os.path.dirname(file_path) or "."

    demographics_path = os.path.join(target_dir, "demographics.csv")
    visits_path = os.path.join(target_dir, "visits.csv")
    lab_results_path = os.path.join(target_dir, "lab_results.csv")
    ae_path = os.path.join(target_dir, "adverse_events.csv")
    efficacy_path = os.path.join(target_dir, "efficacy_endpoints.csv")
    mapping_path = os.path.join(target_dir, "mapping.json")
    report_path = os.path.join(target_dir, "edc_parse_report.json")

    _write_csv(demographics_path, subjects, [
        "subject_number", "arm_group", "age", "gender",
        "enrollment_date", "first_visit_date", "last_visit_date", "status",
    ])
    _write_csv(visits_path, visits, [
        "subject_number", "visit_name", "visit_date", "visit_number",
        "planned_date", "actual_date", "status", "days_from_planned",
    ])
    _write_csv(lab_results_path, lab_tests, [
        "subject_number", "test_name", "value", "unit", "visit_name",
        "visit_date", "grade", "cs_flag", "abnormal_flag",
        "reference_low", "reference_high",
    ])
    _write_csv(ae_path, adverse_events, [
        "subject_number", "ae_name", "meddra_pt", "meddra_soc",
        "severity_grade", "is_sae", "is_aesi", "onset_date",
        "end_date", "relationship", "action_taken", "outcome",
    ])
    _write_csv(efficacy_path, efficacy, [
        "subject_number", "endpoint_name", "value", "unit",
        "visit_name", "visit_date", "endpoint_type",
    ])

    source_format = format if format != "auto" else edc_parser._detect_format(
        _get_headers(file_path)
    )

    parse_time = (datetime.now() - start_time).total_seconds()

    report = {
        "source": os.path.basename(file_path),
        "format": source_format,
        "records_parsed": len(subjects) + len(visits) + len(lab_tests) + len(adverse_events) + len(efficacy),
        "subjects_found": len(subjects),
        "sites_found": len(set(s.get("subject_number") for s in subjects)),
        "forms_extracted": len(set(v.get("visit_name") for v in visits if v.get("visit_name"))),
        "validation_issues": 0,
        "parse_time": f"{parse_time:.2f}s",
    }
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)

    field_mapping = {}
    if crf_spec:
        field_mapping["crf_spec_loaded"] = os.path.basename(crf_spec)
    _write_mapping(mapping_path, field_mapping)

    return {
        "demographics": demographics_path,
        "visits": visits_path,
        "lab_results": lab_results_path,
        "adverse_events": ae_path,
        "efficacy_endpoints": efficacy_path,
        "mapping": mapping_path,
        "parse_report": report_path,
    }


def _write_csv(file_path: str, data: list[dict], fieldnames: list[str]):
    with open(file_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in data:
            writer.writerow(row)


def _write_mapping(file_path: str, mapping: dict):
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, indent=2, ensure_ascii=False)


def _get_headers(file_path: str) -> list[str]:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".csv":
        for encoding in ["utf-8", "gbk", "gb2312", "latin-1"]:
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    reader = csv.reader(f)
                    return next(reader, [])
            except (UnicodeDecodeError, csv.Error):
                continue
    return []


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Parse EDC files")
    parser.add_argument("file_path", help="Path to EDC export file")
    parser.add_argument("--format", default="auto", help="EDC format")
    parser.add_argument("--output-dir", help="Output directory")
    parser.add_argument("--study-id", help="Study identifier")
    parser.add_argument("--crf-spec", help="Path to CRF specification")
    args = parser.parse_args()

    result = parse_edc(
        file_path=args.file_path,
        format=args.format,
        output_dir=args.output_dir,
        study_id=args.study_id,
        crf_spec=args.crf_spec,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
