"""阶段 1：安全性口径、盲态遮蔽与 AE 内容哈希。"""
from datetime import datetime

from app.services.blind_service import mask_group_compare, apply_safety_visibility
from app.services.monitoring_service import _ae_content_hash, _fallback_source_id
from app.services.ae_review_service import study_day
from app.services.clinical_statistics import safety_trend


class _Study:
    def __init__(self, status):
        self.id = 1
        self.blind_status = status


def test_ae_content_hash_stable_and_sensitive():
    base = {
        "ae_name": "头痛",
        "meddra_soc": "Nervous system disorders",
        "meddra_pt": "Headache",
        "onset_date": datetime(2024, 1, 2),
        "end_date": None,
        "severity_grade": 2,
        "is_sae": False,
        "relationship": "possible",
        "action_taken": None,
        "outcome": "resolved",
        "serious_criteria": None,
    }
    a = _ae_content_hash(base)
    b = _ae_content_hash(dict(base))
    assert a == b
    changed = dict(base)
    changed["severity_grade"] = 3
    assert _ae_content_hash(changed) != a


def test_fallback_source_id_and_study_day():
    assert _fallback_source_id("S01", "头痛", datetime(2024, 1, 2)).startswith("S01|头痛|")
    assert study_day(datetime(2024, 1, 10), datetime(2024, 1, 1), "day") == 10
    assert study_day(datetime(2024, 1, 10), datetime(2024, 1, 1), "month") is None


def test_mask_group_compare_strips_groups_when_blinded():
    from app.models.monitoring import BlindStatus

    result = {
        "groups": {"A": {"1": {"n": 3}}, "B": {"1": {"n": 4}}},
        "p_values": {"A vs B": {"V1": 0.01}},
    }
    masked = mask_group_compare(result, user=None, study=_Study(BlindStatus.blinded))
    assert masked["groups"] == {}
    assert masked["p_values"] == {}
    assert masked["visibility"] == "pooled_only"

    safety = apply_safety_visibility(
        {"by_arm_group": [{"arm_group": "A"}], "teae_rate": 10},
        user=None,
        study=_Study(BlindStatus.blinded),
    )
    assert safety["by_arm_group"] == []
    assert safety["group_visibility"] == "pooled_only"


def test_mask_group_compare_blocks_unconfirmed_blind_status():
    result = {"groups": {"A": {}}, "p_values": {"A vs B": {}}}
    masked = mask_group_compare(result, user=None, study=_Study(None))
    assert masked["groups"] == {}
    assert "待确认" in (masked.get("visibility_note") or "")


def test_baseline_missing_without_fallback():
    from app.services.monitoring_rules import resolve_baseline_value, is_baseline_visit
    baseline, missing, note = resolve_baseline_value(
        [{"is_baseline": False, "value": 10, "visit_number": 1}],
        {},
    )
    assert baseline is None and missing and note == "baseline_missing"
    assert is_baseline_visit(None, visit_name="Screening", definition={"baseline_visit_names": ["Screening"]})
