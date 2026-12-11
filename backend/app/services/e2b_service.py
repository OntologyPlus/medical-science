"""ICH E2B(R2) ICSR XML generation and structural validation.

E2B(R3) is HL7 v3 / ISO 21090 and cannot be honestly produced as a handful
of ad-hoc tags. This module generates the ICH E2B(R2) message that CDE/NMPA
and many gateways still accept, filling every ICH-mandatory section, and
reports missing required fields instead of emitting empty tags silently.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from xml.etree.ElementTree import Element, SubElement, tostring

MEDDRA_VERSION_DEFAULT = "26.1"

REPORTER_QUALIFICATION = {
    "healthcare_professional": "1",
    "physician": "1",
    "pharmacist": "2",
    "other_health_professional": "3",
    "literature": "3",
    "lawyer": "4",
    "consumer": "5",
    "other": "5",
}

ACTION_DRUG = {
    "drug_withdrawn": "1",
    "dose_reduced": "2",
    "dose_increased": "3",
    "dose_not_changed": "4",
    "unknown": "5",
    "not_applicable": "6",
}

OUTCOME_CODE = {
    "recovered": "1",
    "recovering": "2",
    "not_recovered": "3",
    "fatal": "5",
    "unknown": "6",
}

SEX_CODE = {"m": "1", "male": "1", "f": "2", "female": "2", "unknown": "0"}

AGE_UNIT = {
    "year": "801", "years": "801", "yr": "801", "y": "801",
    "month": "802", "months": "802",
    "week": "803", "weeks": "803",
    "day": "804", "days": "804",
    "hour": "805", "hours": "805",
}


def _txt(parent: Element, tag: str, value: Optional[str]) -> Element:
    el = SubElement(parent, tag)
    if value is not None and str(value).strip() != "":
        el.text = str(value).strip()
    return el


def _dt102(value: Optional[datetime]) -> str:
    if not value:
        return ""
    return value.strftime("%Y%m%d")


def _dt204(value: Optional[datetime]) -> str:
    if not value:
        return datetime.now().strftime("%Y%m%d%H%M%S")
    return value.strftime("%Y%m%d%H%M%S")


def _criteria_set(raw: Any) -> set[str]:
    if not raw:
        return set()
    if isinstance(raw, str):
        return {raw.lower()}
    return {str(x).lower() for x in raw if x}


def generate_e2b_r2(case: Any, events: Optional[list] = None, *, sender: str = "SPONSOR", receiver: str = "CDE") -> str:
    events = events if events is not None else list(getattr(case, "events", []) or [])
    now = datetime.now()
    criteria = _criteria_set(getattr(case, "seriousness_criteria", None))
    serious = (getattr(getattr(case, "seriousness", None), "value", None) or "") == "serious" or bool(criteria) or bool(getattr(case, "is_susar", False))
    report_id = getattr(case, "safety_report_id", None) or getattr(case, "case_number", None) or str(getattr(case, "id", ""))

    root = Element("ichicsr", {"lang": "en"})

    header = SubElement(root, "ichicsrmessageheader")
    _txt(header, "messagetype", "ichicsr")
    _txt(header, "messageformatversion", "2.1")
    _txt(header, "messageformatrelease", "1.0")
    _txt(header, "messagenumb", report_id)
    _txt(header, "messagesenderidentifier", sender)
    _txt(header, "messagereceiveridentifier", receiver)
    _txt(header, "messagedateformat", "204")
    _txt(header, "messagedate", _dt204(now))

    report = SubElement(root, "safetyreport")
    _txt(report, "safetyreportversion", "1")
    _txt(report, "safetyreportid", report_id)
    country = getattr(case, "reporter_country", None) or "CN"
    _txt(report, "primarysourcecountry", country)
    _txt(report, "occurcountry", country)
    _txt(report, "transmissiondateformat", "102")
    _txt(report, "transmissiondate", _dt102(now))
    _txt(report, "reporttype", "2")  # 2 = report from study
    _txt(report, "serious", "1" if serious else "2")
    _txt(report, "seriousnessdeath", "1" if criteria & {"death", "fatal"} or (getattr(getattr(case, "outcome", None), "value", None) == "fatal") else "2")
    _txt(report, "seriousnesslifethreatening", "1" if criteria & {"life_threatening", "life-threatening"} else "2")
    _txt(report, "seriousnesshospitalization", "1" if "hospitalization" in criteria else "2")
    _txt(report, "seriousnessdisabling", "1" if "disability" in criteria else "2")
    _txt(report, "seriousnesscongenitalanomali", "1" if "congenital_anomaly" in criteria else "2")
    _txt(report, "seriousnessother", "1" if "other_medically_important" in criteria else "2")
    received = getattr(case, "report_received_date", None) or getattr(case, "created_at", None)
    _txt(report, "receivedateformat", "102")
    _txt(report, "receivedate", _dt102(received) or _dt102(now))
    _txt(report, "receiptdateformat", "102")
    _txt(report, "receiptdate", _dt102(received) or _dt102(now))
    _txt(report, "additionaldocument", "2")
    expedited = "1" if getattr(case, "clock_type", None) in {"7day", "15day"} or getattr(case, "is_susar", False) else "2"
    _txt(report, "fulfillexpeditecriteria", expedited)
    _txt(report, "companynumb", getattr(case, "case_number", "") or "")

    source = SubElement(report, "primarysource")
    _txt(source, "reportergivename", getattr(case, "reporter_name", None) or "")
    _txt(source, "reportercountry", country)
    reporter_type = (getattr(case, "reporter_type", None) or "").lower()
    _txt(source, "qualification", REPORTER_QUALIFICATION.get(reporter_type, "5"))

    sender_el = SubElement(report, "sender")
    _txt(sender_el, "sendertype", "1")  # pharmaceutical company
    _txt(sender_el, "senderorganization", sender)
    _txt(sender_el, "sendercountrycode", "CN")

    receiver_el = SubElement(report, "receiver")
    _txt(receiver_el, "receivertype", "2")  # regulatory authority
    _txt(receiver_el, "receiverorganization", receiver)
    _txt(receiver_el, "receivercountrycode", "CN")

    patient = SubElement(report, "patient")
    _txt(patient, "patientinitial", getattr(case, "patient_initials", None) or "")
    _txt(patient, "patientonsetage", str(getattr(case, "patient_age", "") or ""))
    unit = (getattr(case, "patient_age_unit", None) or "year").lower()
    _txt(patient, "patientonsetageunit", AGE_UNIT.get(unit, "801"))
    sex = (getattr(case, "patient_gender", None) or "").lower()
    _txt(patient, "patientsex", SEX_CODE.get(sex, "0"))
    if getattr(case, "patient_weight", None):
        _txt(patient, "patientweight", str(case.patient_weight))

    if not events:
        reaction = SubElement(patient, "reaction")
        _txt(reaction, "primarysourcereaction", "")
    for event in events:
        reaction = SubElement(patient, "reaction")
        term = getattr(event, "event_term", None) or ""
        _txt(reaction, "primarysourcereaction", term)
        meddra_ver = getattr(event, "meddra_version", None) or MEDDRA_VERSION_DEFAULT
        _txt(reaction, "reactionmeddraversionllt", meddra_ver if getattr(event, "meddra_llt", None) else "")
        _txt(reaction, "reactionmeddrallt", getattr(event, "meddra_llt", None) or "")
        _txt(reaction, "reactionmeddraversionpt", meddra_ver if getattr(event, "meddra_pt", None) else "")
        _txt(reaction, "reactionmeddrapt", getattr(event, "meddra_pt", None) or term)
        onset = getattr(event, "event_onset_date", None) or getattr(case, "event_onset_date", None)
        if onset:
            _txt(reaction, "reactionstartdateformat", "102")
            _txt(reaction, "reactionstartdate", _dt102(onset))
        outcome = getattr(getattr(event, "outcome", None), "value", None) or getattr(getattr(case, "outcome", None), "value", None)
        _txt(reaction, "reactionoutcome", OUTCOME_CODE.get((outcome or "").lower(), ""))

    drug = SubElement(patient, "drug")
    _txt(drug, "drugcharacterization", "1")  # suspect
    _txt(drug, "medicinalproduct", getattr(case, "drug_name", None) or "")
    if getattr(case, "drug_indication", None):
        _txt(drug, "drugindication", case.drug_indication)
    if getattr(case, "dosage", None):
        _txt(drug, "drugdosagetext", case.dosage)
    if getattr(case, "route", None):
        _txt(drug, "drugadministrationroute", case.route)
    action = None
    for event in events:
        if getattr(event, "action_taken", None):
            action = event.action_taken
            break
    if action:
        _txt(drug, "actiondrug", ACTION_DRUG.get(action, "5"))

    summary = SubElement(patient, "summary")
    _txt(summary, "narrativeincludeclinical", getattr(case, "narrative", None) or "")

    return '<?xml version="1.0" encoding="UTF-8"?>\n' + tostring(root, encoding="unicode")


def validate_e2b_r2(xml: str) -> dict:
    """Structural check against ICH E2B(R2) mandatory elements. Does not claim XSD certification."""
    from xml.etree.ElementTree import fromstring

    errors: list[str] = []
    warnings: list[str] = []
    try:
        root = fromstring(xml)
    except Exception as exc:
        return {"valid": False, "errors": [f"XML 无法解析: {exc}"], "warnings": []}

    if root.tag != "ichicsr":
        errors.append("根节点必须是 ichicsr")

    def require(path: list[str], label: str) -> Optional[str]:
        node = root
        for tag in path:
            found = node.find(tag) if node is not None else None
            node = found  # type: ignore
        text = (node.text or "").strip() if node is not None else ""
        if node is None or not text:
            errors.append(f"缺少 ICH 强制字段: {label} ({'/'.join(path)})")
            return None
        return text

    require(["ichicsrmessageheader", "messagetype"], "M.1.1 消息类型")
    require(["ichicsrmessageheader", "messageformatversion"], "M.1.2 格式版本")
    require(["ichicsrmessageheader", "messagenumb"], "M.1.4 消息编号")
    require(["ichicsrmessageheader", "messagesenderidentifier"], "M.1.5 发送方")
    require(["ichicsrmessageheader", "messagereceiveridentifier"], "M.1.6 接收方")
    require(["ichicsrmessageheader", "messagedate"], "M.1.7 消息日期")
    require(["safetyreport", "safetyreportid"], "A.1.0.1 安全报告编号")
    require(["safetyreport", "primarysourcecountry"], "A.1.1 首报国家")
    require(["safetyreport", "occurcountry"], "A.1.2 发生国家")
    require(["safetyreport", "reporttype"], "A.1.4 报告类型")
    require(["safetyreport", "serious"], "A.1.5.1 是否严重")
    require(["safetyreport", "receivedate"], "A.1.6 收到日期")
    require(["safetyreport", "companynumb"], "A.1.10.1 公司病例号")
    require(["safetyreport", "primarysource", "qualification"], "A.2.1.4 报告者资格")
    require(["safetyreport", "sender", "senderorganization"], "A.3.1.2 发送机构")
    require(["safetyreport", "receiver", "receiverorganization"], "A.3.2.2 接收机构")
    require(["safetyreport", "patient", "patientinitial"], "B.1.1 患者姓名缩写")

    reactions = root.findall("safetyreport/patient/reaction")
    if not reactions:
        errors.append("缺少 ICH 强制段 B.2 不良反应 (reaction)")
    else:
        for i, r in enumerate(reactions, 1):
            pt = (r.findtext("reactionmeddrapt") or "").strip()
            src = (r.findtext("primarysourcereaction") or "").strip()
            if not pt and not src:
                errors.append(f"B.2 反应 #{i} 缺少首选术语或原始报告术语")
            if pt and not (r.findtext("reactionmeddraversionpt") or "").strip():
                warnings.append(f"B.2 反应 #{i} 有 PT 但缺少 MedDRA 版本")

    drugs = root.findall("safetyreport/patient/drug")
    if not drugs:
        errors.append("缺少 ICH 强制段 B.4 药物 (drug)")
    else:
        for i, d in enumerate(drugs, 1):
            if not (d.findtext("medicinalproduct") or "").strip():
                errors.append(f"B.4 药物 #{i} 缺少药品名称 (medicinalproduct)")
            if not (d.findtext("drugcharacterization") or "").strip():
                errors.append(f"B.4 药物 #{i} 缺少药物特征 (suspect/concomitant)")

    narrative = (root.findtext("safetyreport/patient/summary/narrativeincludeclinical") or "").strip()
    if not narrative:
        warnings.append("B.5.1 病例叙述为空")

    return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}
