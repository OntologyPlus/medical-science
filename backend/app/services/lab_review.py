from sqlalchemy.orm import selectinload

from app.models.monitoring import LabTest, Subject


LAB_REVIEW_VERSION = "lab-reference-1"


def lab_review_kind(lab: LabTest, reference_reported: bool) -> str | None:
    if lab.value is not None and lab.reference_low is None and lab.reference_high is None:
        return "unmapped_reference" if reference_reported else "missing_reference"
    return None


def lab_review_rows(db, study_id: int):
    rows = db.query(LabTest).join(Subject).options(selectinload(LabTest.visit)).filter(
        Subject.study_id == study_id,
        LabTest.edc_evidence["rule"].as_string().in_(("missing_reference", "unmapped_reference", "revised")),
    ).all()
    for lab in rows:
        source = lab.edc_evidence
        yield lab, f"lab-reference:{lab.id}:{source['batch_id']}:{LAB_REVIEW_VERSION}", {
            **source,
            "rule_version": LAB_REVIEW_VERSION,
            "test": lab.test_name,
            "visit": lab.visit.visit_name if lab.visit else source["visit"],
            "value": lab.value,
            "unit": lab.unit,
            "reference_low": lab.reference_low,
            "reference_high": lab.reference_high,
            "clinical_significance": lab.cs_flag.value if lab.cs_flag else None,
        }
