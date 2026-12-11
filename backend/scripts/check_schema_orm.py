#!/usr/bin/env python3
"""CI：LinkML slot 与 SQLAlchemy 列一致性（防双写漂移）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.models.monitoring import AdverseEvent, LabTest  # noqa: E402
from app.services.clinical_dictionary.compiler import get_compiled_class  # noqa: E402

# LinkML 导入辅助字段，不要求落在 ORM
SKIP_SLOTS = {
    "AdverseEvent": {"subject_number", "meddra_pt_code"},
    "LaboratoryResult": {"subject_number", "visit_name"},
}

ORM_MAP = {
    "AdverseEvent": (AdverseEvent, {
        "severity_grade": "severity_grade",
        "grade": None,
    }),
    "LaboratoryResult": (LabTest, {
        "grade": "grade",
    }),
}


def main() -> int:
    failed = 0
    for class_name, (model, _aliases) in ORM_MAP.items():
        spec = get_compiled_class(class_name)
        columns = {c.name for c in model.__table__.columns}
        skip = SKIP_SLOTS.get(class_name, set())
        for slot in spec.get("attributes") or {}:
            if slot in skip:
                continue
            if slot not in columns:
                print(f"MISSING ORM column {model.__tablename__}.{slot} (LinkML {class_name})")
                failed += 1
    if failed:
        print(f"{failed} schema/ORM mismatch(es)")
        return 1
    print("schema ↔ ORM check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
