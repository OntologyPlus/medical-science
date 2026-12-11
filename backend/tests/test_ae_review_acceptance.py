"""Two synthetic EDC batches through the normal study HTTP endpoints."""

import asyncio
import csv
import io

from conftest import auth


STUDY = "/api/studies/1"
AE_LIST = "/safety/ae"
ENDPOINT = "SyntheticEndpoint"


def _upload(client, headers, label, cutoff, rows, mode="incremental"):
    output = io.StringIO()
    columns = list(dict.fromkeys(key for row in rows for key in row))
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)
    return client.post(
        STUDY + "/edc/import", headers=headers,
        params={"import_mode": mode, "batch_label": label, "business_cutoff": cutoff},
        files={"file": (f"{label}.csv", output.getvalue().encode(), "text/csv")},
    )


def _ae(subject, source, name, onset, grade, *, sae=False, outcome="recovered"):
    return {
        "record_type": "AE", "subject_number": subject, "source_record_id": source,
        "ae_name": name, "meddra_pt": name, "meddra_soc": "Synthetic SOC",
        "severity_grade": grade, "is_sae": str(sae).lower(),
        "relationship": "possible", "ae_onset_date": onset, "onset_precision": "day",
        "ae_end_date": "2025-07-05", "outcome": outcome, "action_taken": "Follow-up",
        "serious_criteria": "Hospitalization" if sae else "",
    }


def _exposure(subject, arm, name, dose):
    return {
        "record_type": "EX", "subject_number": subject, "arm_group": arm, "test_name": name,
        "dose": dose, "dose_changed": "true", "change_reason": "Dose adjustment",
        "exposure_start_date": "2025-07-01", "exposure_end_date": "2025-07-03",
    }


def _json(response):
    assert response.status_code == 200, response.text
    return response.json()


def test_edc_preview_lab_revision_and_clinical_review(environment):
    client, _, tokens, _ = environment
    reviewer = auth(tokens)
    approver = auth(tokens, 2)
    upload = STUDY + "/edc/import"
    queue = STUDY + "/monitor/queue"
    queries = STUDY + "/monitor/queries"
    clinical = STUDY + "/monitor/clinical"

    broken = {"file": ("bad.csv", b"record_type,subject_number,dose\nEX,S01,20\n", "text/csv")}
    preview = _json(client.post(upload, headers=reviewer, params={"preview": True}, files=broken))
    assert preview["coverage"][0]["exposure_unconfirmed"] is True
    assert client.post(upload, headers=reviewer, files=broken).status_code == 400
    assert _json(client.get(STUDY + "/edc/batches", headers=reviewer)) == []

    basis = {"document": "Synthetic protocol", "version": "2", "section": "4.1", "quote": "V2 is Day 8 ± 1."}
    rules = "/api/agent/studies/1/rules"
    package = _json(client.post(rules, headers=reviewer, json={
        "version": "review-1", "post_treatment_days": 30, "protocol_version": "2",
        "ctcae_version": "5.0", "meddra_version": "27.0",
        "rule_sources": {"TEAE": [basis]},
        "visit_windows": {"V2": {"study_day": 8, "days_before": 1, "days_after": 1, "sources": [basis]}},
    }))
    _json(client.post(f"{rules}/{package['id']}/approve", headers=approver))

    lab = {"record_type": "LAB", "subject_number": "S01", "source_record_id": "LAB-1",
           "visit_name": "V2", "visit_date": "2025-07-10", "test_name": "ALT", "unit": "U/L", "value": 48}
    first = _json(_upload(client, reviewer, "lab-1", "2025-07-15", [
        {**_exposure("S01", "", "Synthetic drug", "20"), "site_number": "SITE-DEMO"}, lab,
    ]))["stats"]["import_batch_id"]
    items = _json(client.get(queue, headers=reviewer))["items"]
    candidate = next(row for row in items if row["rule_code"] == "lab_reference_review")
    assert candidate["evidence_snapshot"]["row"] == 3
    assert candidate["evidence_snapshot"]["reference_high"] is None
    query = _json(client.post(queries, headers=reviewer, json={
        "signal_ref": candidate["id"], "evidence_snapshot": {"reference_high": 999},
    }))
    assert query["import_batch_id"] == first
    assert query["evidence_snapshot"]["reference_high"] is None

    second = _json(_upload(client, reviewer, "lab-2", "2025-07-16", [
        {**lab, "reference_low": 5, "reference_high": 40},
    ]))["stats"]["import_batch_id"]
    items = _json(client.get(queue, headers=reviewer))["items"]
    revised = next(row for row in items if row["rule_code"] == "lab_reference_review")
    assert revised["id"] != candidate["id"]
    assert revised["evidence_snapshot"]["reference_high"] == 40
    assert revised["evidence_snapshot"]["batch_id"] == second
    mapping = _json(client.post(queries, headers=reviewer, json={
        "signal_ref": revised["id"], "dismiss": True, "mapping_review": True,
        "disposition_reason": "Compare mapped reference bounds with source",
    }))
    assert mapping["status"] == "mapping_review"
    assert mapping["evidence_snapshot"]["reference_high"] == 40
    assert _json(client.post(f"{queries}/{query['id']}/respond", headers=reviewer, json={"site_response": "Verified"}))["status"] == "answered"
    closed = _json(client.post(f"{queries}/{query['id']}/close", headers=reviewer, json={"close_reason": "Verified"}))
    assert closed["status"] == "closed"
    assert closed["evidence_snapshot"]["reference_high"] is None

    result = _json(client.get(clinical, headers=reviewer, params={"cutoff": "2025-07-15"}))
    assert result["rule_version"] == "review-1"
    assert result["rows"][0]["status"] == "outside_window"
    assert result["rows"][0]["window_end"] == "2025-07-09"
    assert result["rows"][0]["site"] == "中心 SITE-DEMO"
    assert result["external_record_count"] == 0
    external_file = b"record_number,subject_number,visit_name\nPD-01,S01,V2\nPD-02,S01,V3\n"
    assert _json(client.post(clinical + "/external-deviations", headers=reviewer, files={
        "file": ("deviations.csv", external_file, "text/csv"),
    }))["imported"] == 2
    result = _json(client.get(clinical, headers=reviewer, params={"cutoff": "2025-07-15"}))
    assert result["rows"][0]["external_matches"] == [{"record_number": "PD-01", "source_file": "deviations.csv"}]
    assert result["confirmed_count"] == 0
    _json(client.post(clinical + "/review", headers=reviewer, json={
        "finding_key": result["rows"][0]["key"], "decision": "confirmed", "reason": "Checked",
        "external_record": "PD-01", "cutoff": "2025-07-15",
    }))
    result = _json(client.get(clinical, headers=reviewer, params={"cutoff": "2025-07-15"}))
    assert result["confirmed_count"] == 1
    assert result["rows"][0]["review"]["external_record"] == "PD-01"


def test_mm_listing_preserves_physical_rows_and_exposure_coverage(tmp_path):
    from openpyxl import Workbook
    from app.services.edc_parser import EDCParser

    book = Workbook()
    exposure = book.active
    exposure.title = "(48)研究药物给药"
    exposure.append(["Flag", "受试者", "访视名称", "记录号", "是否进行研究药物给药？",
                     "开始日期", "结束日期", "实际服药总粒数"])
    exposure.append(["", "S01", "V2", "1", "是", "2025-07-03", "2025-07-04", 8])
    exposure.append(["Deleted", "S01", "V2", "2", "是", "2025-07-05", None, 4])
    exposure.append(["", "S01", "V2", "3", "是", "2025-07-05", None, 0])
    exposure.append(["", "S01", "V3", "1", "是", None, None, 4])
    tests = book.create_sheet("检验")
    tests.append(["Flag", "受试者", "访视名称", "记录号", "检查项目", "结果", "单位", "参考区间"])
    tests.append([None] * 8)
    tests.append(["", "S01", "V2", "1", "ALT", 48, "U/L", "成年参考区间由中心确认"])
    path = tmp_path / "synthetic.xlsx"
    book.save(path)

    parsed = EDCParser().parse_file(str(path))
    assert [record["source_record_id"] for record in parsed["exposures"]] == ["V2:1"]
    coverage = parsed["coverage"][0]
    assert (coverage["rows"], coverage["deleted"], coverage["excluded"], coverage["skipped"]) == (4, 1, 1, 1)
    assert coverage["exposure_unconfirmed"] is True
    lab = parsed["lab_tests"][0]
    assert lab["source"]["row"] == 3
    assert lab["source"]["fields"]["参考区间"] == "成年参考区间由中心确认"
    assert lab["source"]["reference_reported"] is True
    assert lab["reference_high"] is None


def test_two_edc_batches_blind_review_and_tfl_reconciliation(environment):
    from app.models.access_control import ObjectACL
    from app.models.agent_runtime import AgentRun, ToolInvocation
    from app.models.monitoring import EfficacyEndpoint, Study, Subject
    from app.models.pharmacovigilance import DrugExposure
    from app.services.agent_runtime import run_once

    client, factory, tokens, _ = environment
    blind = auth(tokens)
    authorized = auth(tokens, 2)

    def approve(version, days):
        rules_path = "/api/agent/studies/1/rules"
        proposed = _json(client.post(rules_path, headers=blind, json={
            "version": version, "post_treatment_days": days, "protocol_version": "P1",
            "ctcae_version": "CTCAE 5.0", "meddra_version": "MedDRA 27.0",
        }))
        _json(client.post(f"{rules_path}/{proposed['id']}/approve", headers=authorized))

    with factory() as db:
        db.add(ObjectACL(object_type="study", object_id=1, user_id=2, permission="unblind"))
        db.commit()
    approve("pilot-v1", 30)

    initial = _ae("S01", "1", "Headache", "2025-07-02", 2)
    same_term = _ae("S01", "2", "Headache", "2025-07-02", 1)
    other_subject = _ae("S02", "1", "Nausea", "2025-07-02", 3, sae=True)
    exposure_s01 = _exposure("S01", "Synthetic arm A", "Synthetic drug A", "117 mg")
    exposure_s02 = {**_exposure("S02", "Synthetic arm B", "Synthetic drug B", "229 mg"), "source_record_id": "EX-1"}
    batch_a = _json(_upload(client, blind, "A", "2025-07-05", [
        exposure_s01, exposure_s02,
        {**exposure_s02, "source_record_id": "EX-2", "exposure_start_date": "2025-07-02"},
        initial, same_term, other_subject,
    ]))["stats"]["import_batch_id"]
    params_a = {"batch_id": batch_a, "rule_version": "pilot-v1"}
    list_a = _json(client.get(STUDY + AE_LIST, headers=blind, params={"batch_id": batch_a}))
    assert len(list_a["items"]) == 3
    old_s01 = {r["source_record_id"]: r for r in list_a["items"] if r["subject_number"] == "S01"}
    assert old_s01["1"]["severity_grade"] == 2
    assert old_s01["1"]["action_taken"] == "Follow-up"
    assert old_s01["1"]["outcome"] == "recovered"
    assert old_s01["1"]["end_date"].startswith("2025-07-05")
    for row in old_s01.values():
        _json(client.post(STUDY + f"{AE_LIST}/{row['id']}/review", headers=blind,
                          json={"status": "reviewed", "conclusion": "Reviewed in A"}))
    summary_a = _json(client.get(STUDY + "/safety/summary", headers=authorized, params=params_a))
    assert summary_a["rule_version"] == "pilot-v1"
    assert summary_a["data_cutoff"].startswith("2025-07-05")
    assert summary_a["exposed_subjects"] == 2
    assert (summary_a["teae_count"], summary_a["teae_rate"]) == (2, 100.0)
    assert (summary_a["sae_count"], summary_a["sae_rate"]) == (1, 50.0)
    assert (summary_a["grade3plus_count"], summary_a["grade3plus_rate"]) == (1, 50.0)
    assert [(x["pt"], x["subject_count"], x["subject_rate"], x["count"]) for x in summary_a["soc_pt_table"]] == [
        ("Headache", 1, 50.0, 2), ("Nausea", 1, 50.0, 1),
    ]
    assert [(x["arm_group"], x["n_subjects"], x["soc_pt_table"][0]["subject_rate"]) for x in summary_a["by_arm_group"]] == [
        ("Synthetic arm A", 1, 100.0), ("Synthetic arm B", 1, 100.0),
    ]
    assert [(x["pt"], x["subject_count"], x["subject_rate"]) for x in summary_a["by_arm_group"][0]["soc_pt_table"]] == [
        ("Headache", 1, 100.0), ("Nausea", 0, 0.0),
    ]

    approve("pilot-v2", 0)
    revised = _ae("S01", "1", "Headache", "2025-07-04", 3, sae=True, outcome="recovering")
    future = _ae("S02", "9", "After cutoff", "2025-07-06", 5, sae=True)
    future["ae_end_date"] = "2025-07-07"
    rows_b = [revised, same_term, future, {**exposure_s01, "exposure_end_date": "2025-07-05"}]
    b_stats = _json(_upload(client, blind, "B", "2025-07-05", rows_b))["stats"]
    batch_b = b_stats["import_batch_id"]
    assert (b_stats["adverse_events"], b_stats["adverse_events_updated"], b_stats["validation_rejected"]) == (1, 1, 0)
    assert (b_stats["exposures"], b_stats["exposures_updated"]) == (0, 1)
    retry = _json(_upload(client, blind, "B", "2025-07-05", rows_b))["stats"]
    assert retry["reused_batch"] and retry["import_batch_id"] == batch_b
    pending = _json(client.get(STUDY + AE_LIST, headers=blind, params={
        "batch_id": batch_b, "change_status": "changed", "review_status": "pending",
    }))["items"]
    assert [(r["id"], r["change_status"], r["is_sae"], r["review_conclusion"]) for r in pending] == [
        (old_s01["1"]["id"], "revised", True, None),
    ]
    assert pending[0]["serious_criteria"] == "Hospitalization"
    assert pending[0]["outcome"] == "recovering"
    old_after_b = _json(client.get(STUDY + AE_LIST, headers=blind, params={"batch_id": batch_a}))
    a_revisions = {r["id"]: r for r in old_after_b["items"]}
    assert a_revisions[old_s01["1"]["id"]]["severity_grade"] == 2
    assert a_revisions[old_s01["1"]["id"]]["review_conclusion"] == "Reviewed in A"
    confirmed = _json(client.get(STUDY + AE_LIST, headers=blind, params={
        "batch_id": batch_b, "change_status": "unchanged", "review_status": "reviewed",
    }))
    assert [r["id"] for r in confirmed["items"]] == [old_s01["2"]["id"]]

    omitted_ae = next(r for r in list_a["items"] if r["subject_number"] == "S02")
    late_query = _json(client.post(STUDY + f"{AE_LIST}/{omitted_ae['id']}/query", headers=blind,
                                   json={"wording": "Confirm unchanged AE in B"}))
    assert late_query["import_batch_id"] == batch_b
    for batch, status, queries in ((batch_a, "pending", []), (batch_b, "queried", [late_query["id"]])):
        listing = _json(client.get(STUDY + AE_LIST, headers=blind, params={"batch_id": batch}))
        row = next(r for r in listing["items"] if r["id"] == omitted_ae["id"])
        assert row["review_status"] == status
        assert [item["id"] for item in row["queries"]] == queries

    query = _json(client.post(STUDY + f"{AE_LIST}/{pending[0]['id']}/query", headers=blind,
                              json={"wording": "Confirm SAE update", "external_query_number": "EDC-1"}))
    reply = _json(client.post(STUDY + f"/monitor/queries/{query['id']}/respond", headers=authorized,
                              json={"site_response": "Confirmed"}))
    _json(client.post(STUDY + f"/monitor/queries/{query['id']}/respond", headers=blind,
                      json={"site_response": "Confirmation updated"}))
    closed = _json(client.post(STUDY + f"/monitor/queries/{query['id']}/close", headers=blind,
                               json={"close_reason": "Reconciled"}))
    assert (query["status"], reply["status"], closed["status"]) == ("open", "answered", "closed")
    assert closed["record_version"] == pending[0]["record_version"]
    assert [(a["status"], a["user_id"], a["import_batch_id"]) for a in closed["actions"]] == [
        ("open", 1, batch_b), ("answered", 2, batch_b), ("answered", 1, batch_b), ("closed", 1, batch_b),
    ]
    assert all(action["at"] for action in closed["actions"])
    queries = _json(client.get(STUDY + "/monitor/queries", headers=blind))
    assert next(q for q in queries if q["id"] == query["id"])["actions"] == closed["actions"]

    wrong_snapshot = _upload(client, blind, "LB-only", "2025-07-06", [{
        "record_type": "LAB", "subject_number": "S01", "visit_name": "V1",
        "test_name": "ALT", "value": 50, "unit": "U/L",
    }], mode="snapshot")
    assert wrong_snapshot.status_code == 400
    malformed_ae = {**revised, "ae_name": ""}
    assert _upload(client, blind, "Incomplete", "2025-07-06", [same_term, malformed_ae], mode="snapshot").status_code == 400
    assert len(_json(client.get(STUDY + "/edc/batches", headers=blind))) == 2
    assert _json(client.get(STUDY + "/safety/summary", headers=authorized, params=params_a)) == summary_a
    summary_b = _json(client.get(STUDY + "/safety/summary", headers=authorized, params={"batch_id": batch_b}))
    assert summary_b["rule_version"] == "pilot-v2"
    assert (summary_b["teae_count"], summary_b["teae_rate"]) == (2, 100.0)
    assert (summary_b["sae_count"], summary_b["sae_rate"]) == (2, 100.0)
    assert [(row["pt"], row["subject_count"], row["count"]) for row in summary_b["soc_pt_table"]] == [
        ("Headache", 1, 2), ("Nausea", 1, 1),
    ]

    pooled = _json(client.get(STUDY + "/safety/summary", headers=blind, params=params_a))
    assert pooled["by_arm_group"] == [] and pooled["teae_count"] == 2
    export = client.get(STUDY + AE_LIST + "/export.csv", headers=blind,
                        params={"batch_id": batch_b, "change_status": "changed"})
    exported_rows = list(csv.DictReader(io.StringIO(export.content.decode("utf-8-sig"))))
    assert export.status_code == 200 and [item["source_record_id"] for item in exported_rows] == ["1"]
    assert "Synthetic arm" not in export.text

    subject_id = old_s01["1"]["subject_id"]
    with factory() as db:
        doses_s01 = db.query(DrugExposure).filter_by(subject_id=subject_id).all()
        assert len(doses_s01) == 1 and doses_s01[0].end_date.date().isoformat() == "2025-07-05"
        assert db.query(DrugExposure).filter_by(subject_id=omitted_ae["subject_id"]).count() == 2
        for subject in db.query(Subject).filter_by(study_id=1):
            db.add(EfficacyEndpoint(subject_id=subject.id, endpoint_name=ENDPOINT,
                                    value=11 if subject.id == subject_id else 29))
        db.commit()
    for path, params in [
        (f"/efficacy/group-compare/{ENDPOINT}", {}),
        ("/efficacy/group-compare", {"endpoint_name": ENDPOINT}),
    ]:
        result = _json(client.get(STUDY + path, headers=blind, params=params))
        assert result["visibility"] == "pooled_only"
        assert not any(result.get(k) for k in ("groups", "visits", "p_values"))
        grouped = _json(client.get(STUDY + path, headers=authorized, params=params))
        assert grouped["visibility"] == "group_authorized"
        assert "Synthetic arm A" in str(grouped) and not grouped.get("p_values")
    profile_path = f"/profile/{subject_id}"
    raw = _json(client.get(STUDY + profile_path, headers=authorized))
    assert raw["drug_exposure"]["records"][0]["drug_name"] == "Synthetic drug A"
    for path in (profile_path, profile_path + "/export-pdf"):
        response = client.get(STUDY + path, headers=blind)
        assert response.status_code == 200
        assert all(value not in response.text for value in ("Synthetic drug A", "117 mg", "Synthetic arm A"))
    agent_runs = "/api/agent/runs"
    agent_run_ids = {}
    for label, headers in (("blind", blind), ("unblinded", authorized)):
        submitted = client.post(
            agent_runs, headers={**headers, "Idempotency-Key": f"synthetic-monitor-{label}"},
            json={"kind": "monitoring", "scope_id": 1},
        )
        assert submitted.status_code == 202, submitted.text
        agent_run_ids[label] = submitted.json()["id"]
        asyncio.run(run_once())
    blind_run = agent_run_ids["blind"]
    approved_run = agent_run_ids["unblinded"]
    result = _json(client.get(f"{agent_runs}/{blind_run}", headers=blind))
    assert result["status"] == "WAITING_REVIEW", result["error"]
    assert result["output"]["statistics"]["by_arm_group"] == []
    assert result["output"]["statistics"]["group_visibility"] == "pooled_only"
    with factory() as db:
        assert db.get(AgentRun, blind_run).output["statistics"]["by_arm_group"] == []
        assert db.query(ToolInvocation).filter_by(run_id=blind_run).one().result["statistics"]["by_arm_group"] == []
    grouped = _json(client.get(f"{agent_runs}/{approved_run}", headers=authorized))
    assert grouped["status"] == "WAITING_REVIEW", grouped["error"]
    assert len(grouped["output"]["statistics"]["by_arm_group"]) == 2
    with factory() as db:
        db.query(ObjectACL).filter_by(object_type="study", object_id=1, user_id=2, permission="unblind").delete()
        db.commit()
    revoked = _json(client.get(f"{agent_runs}/{approved_run}", headers=authorized))
    assert revoked["output"]["statistics"]["by_arm_group"] == []
    runs = _json(client.get(agent_runs, headers=authorized))
    assert next(row for row in runs if row["id"] == approved_run)["output"]["statistics"]["by_arm_group"] == []

    with factory() as db:
        db.get(Study, 1).blind_status = None
        db.commit()
    unknown = _json(client.get(STUDY + "/safety/summary", headers=authorized, params=params_a))
    assert unknown["by_arm_group"] == [] and "待确认" in unknown["visibility_note"]


def test_edc_templates_include_stable_ae_id_and_actual_dose_date(tmp_path):
    from app.services.edc_parser import LISTING_TEMPLATE_CSV, build_listing_xlsx_bytes, edc_parser

    csv_path = tmp_path / "listing.csv"
    xlsx_path = tmp_path / "listing.xlsx"
    csv_path.write_bytes(LISTING_TEMPLATE_CSV.encode("utf-8-sig"))
    xlsx_path.write_bytes(build_listing_xlsx_bytes())
    for path in (csv_path, xlsx_path):
        data = edc_parser.parse_file(str(path))
        assert data["adverse_events"][0]["source_record_id"] == "AE-001"
        assert data["adverse_events"][0]["end_date"].date().isoformat() == "2025-07-12"
        assert data["exposures"][0]["start_date"].date().isoformat() == "2025-07-01"
