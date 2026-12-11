import hashlib
import json
import logging
import math
import os
from typing import Optional
from datetime import datetime
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import func as sa_func, or_

from app.models.monitoring import (
    Study, StudyPhase, StudyDesign, BlindStatus, StudyStatus,
    Subject, SubjectStatus,
    Visit, VisitStatus,
    LabTest, AEGrade, AECSFlag,
    AdverseEvent, AERelationship,
    EfficacyEndpoint, EndpointType,
    MedicalHistory, ConcomitantMedication,
    EdcImportBatch,
)
from app.models.pharmacovigilance import DrugExposure
from app.models.ctms import Site
from app.services.lab_review import lab_review_kind
from app.services.edc_parser import edc_parser
from app.services.monitoring_rules import is_exposed, is_teae, is_trae
from app.services.site_utils import find_site_by_number, site_display
from app.services.clinical_dictionary.validator import (
    issues_as_strings,
    stamp_provenance,
    validate_instance,
)
from app.services.governance_hooks import safe_detect_conflict

logger = logging.getLogger(__name__)


def _ae_content_hash(fields: dict) -> str:
    payload = {
        "ae_name": fields.get("ae_name"),
        "meddra_soc": fields.get("meddra_soc"),
        "meddra_pt": fields.get("meddra_pt"),
        "onset_date": fields.get("onset_date").isoformat() if isinstance(fields.get("onset_date"), datetime) else fields.get("onset_date"),
        "onset_precision": fields.get("onset_precision"),
        "worsened_at": fields.get("worsened_at").isoformat() if fields.get("worsened_at") else None,
        "end_date": fields.get("end_date").isoformat() if isinstance(fields.get("end_date"), datetime) else fields.get("end_date"),
        "severity_grade": fields.get("severity_grade"),
        "is_sae": bool(fields.get("is_sae")),
        "relationship": fields.get("relationship"),
        "action_taken": fields.get("action_taken"),
        "outcome": fields.get("outcome"),
        "serious_criteria": fields.get("serious_criteria"),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def _fallback_source_id(subject_number: str, ae_name: str, onset) -> str:
    onset_key = onset.isoformat() if isinstance(onset, datetime) else (onset or "")
    return f"{subject_number}|{ae_name}|{onset_key}"


def _lab_key(subject_id, visit_id, test_name, source_key):
    if source_key:
        return subject_id, source_key
    return subject_id, visit_id, test_name.casefold()


class MonitoringService:
    """临床试验监控服务"""

    def create_study(self, db: Session, data: dict) -> Study:
        """创建研究"""
        study = Study(
            name=data["name"],
            disease_area=data.get("disease_area"),
            protocol_id=data.get("protocol_id"),
            phase=StudyPhase(data["phase"]) if data.get("phase") else None,
            design=StudyDesign(data["design"]) if data.get("design") else None,
            blind_status=BlindStatus(data["blind_status"]) if data.get("blind_status") else None,
            status=StudyStatus.active,
            created_by=data.get("created_by"),
        )
        db.add(study)
        db.commit()
        db.refresh(study)
        logger.info(f"Study created: id={study.id}, name={study.name}")
        return study

    def list_studies(
        self,
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        disease_area: Optional[str] = None,
        search: Optional[str] = None,
    ) -> tuple[list[Study], int]:
        """列出研究（分页）"""
        query = db.query(Study)

        if status:
            query = query.filter(Study.status == StudyStatus(status))
        if disease_area:
            query = query.filter(Study.disease_area.ilike(f"%{disease_area}%"))

        if search:
            match = f"%{search}%"
            query = query.filter(or_(Study.name.ilike(match), Study.protocol_id.ilike(match), Study.disease_area.ilike(match)))

        total = query.count()
        studies = (
            query
            .order_by(Study.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return studies, total

    def get_study(self, db: Session, study_id: int) -> Optional[dict]:
        """获取研究详情（含受试者数量）"""
        study = db.query(Study).filter(Study.id == study_id).first()
        if not study:
            return None

        subjects_count = (
            db.query(sa_func.count(Subject.id))
            .filter(Subject.study_id == study_id)
            .scalar()
        )

        return {
            "id": study.id,
            "name": study.name,
            "disease_area": study.disease_area,
            "protocol_id": study.protocol_id,
            "phase": study.phase.value if study.phase else None,
            "design": study.design.value if study.design else None,
            "blind_status": study.blind_status.value if study.blind_status else None,
            "status": study.status.value if study.status else None,
            "edc_source": study.edc_source,
            "created_at": study.created_at,
            "updated_at": study.updated_at,
            "subjects_count": subjects_count,
        }

    def import_edc_data(
        self,
        db: Session,
        study_id: int,
        file_path: str,
        *,
        user_id: Optional[int] = None,
        import_mode: str = "incremental",
        batch_label: Optional[str] = None,
        business_cutoff: Optional[datetime] = None,
        source_filename: Optional[str] = None,
    ) -> dict:
        """解析 EDC 文件并填充 subjects/visits/labs/AEs/efficacy"""
        study = db.query(Study).filter(Study.id == study_id).first()
        if not study:
            raise ValueError(f"Study not found: id={study_id}")
        if import_mode not in ("incremental", "snapshot"):
            raise ValueError("import_mode 仅支持 incremental 或 snapshot")

        # 1. 解析 EDC 文件
        parsed = edc_parser.parse_file(file_path)
        coverage = parsed.get("coverage", [])
        if any(sheet["exposure_unconfirmed"] for sheet in coverage):
            raise ValueError("给药数据覆盖未确认，当前文件无法用于暴露分母。请先核对导入预览中的给药映射和日期。")
        with open(file_path, "rb") as fh:
            file_hash = hashlib.sha256(fh.read()).hexdigest()
        from app.services.ae_review_service import capture_batch_snapshot, find_edc_batch

        last_batch = find_edc_batch(db, study_id)
        if (last_batch and last_batch.file_hash == file_hash
            and last_batch.import_mode == import_mode and last_batch.business_cutoff == business_cutoff):
            return {**json.loads(last_batch.stats_json), "reused_batch": True}

        ae_entries = parsed.get("adverse_events") or []
        if import_mode == "snapshot" and (
            not ae_entries or parsed.get("errors") or parsed.get("skipped_rows")
            or any(not row.get("source_record_id") for row in ae_entries)
        ):
            raise ValueError("全量 AE 快照须包含可识别的 AE 记录及其稳定源标识，且无解析错误")

        batch = EdcImportBatch(
            study_id=study_id,
            batch_label=batch_label or datetime.utcnow().strftime("batch-%Y%m%d-%H%M%S"),
            source_filename=os.path.basename(source_filename or file_path),
            business_cutoff=business_cutoff,
            import_mode=import_mode,
            file_hash=file_hash,
            safety_snapshot={},
            created_by=user_id,
        )
        db.add(batch)
        db.flush()

        stats = {
            "subjects": 0,
            "visits": 0,
            "lab_tests": 0,
            "adverse_events": 0,
            "adverse_events_updated": 0,
            "adverse_events_unchanged": 0,
            "adverse_events_deleted": 0,
            "efficacy_endpoints": 0,
            "medical_histories": 0,
            "concomitant_medications": 0,
            "exposures": 0,
            "exposures_updated": 0,
            "subjects_updated": 0,
            "skipped_duplicates": 0,
            "validation_rejected": 0,
            "import_batch_id": batch.id,
            "import_batch_label": batch.batch_label,
            "import_mode": import_mode,
            "file_hash": file_hash,
            "coverage": coverage,
        }
        errors = list(parsed.get("errors") or [])
        warnings: list[str] = []
        validation_issues: list[dict] = []

        try:
            existing_subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
            subject_map = {s.subject_number: s.id for s in existing_subjects}
            subject_objs = {s.subject_number: s for s in existing_subjects}

            existing_visit_rows = (
                db.query(Visit, Subject)
                .join(Subject, Visit.subject_id == Subject.id)
                .filter(Subject.study_id == study_id)
                .all()
            )
            visit_map = {}
            visit_objs = {}
            for vis, subj in existing_visit_rows:
                key = (subj.subject_number, vis.visit_name)
                visit_map[key] = vis.id
                visit_objs[key] = vis

            existing_labs = {
                _lab_key(lt.subject_id, lt.visit_id, lt.test_name, (lt.edc_evidence or {}).get("key")): lt
                for lt in db.query(LabTest).join(Subject).filter(Subject.study_id == study_id).all()
            }
            existing_ae_rows = (
                db.query(AdverseEvent)
                .join(Subject)
                .filter(Subject.study_id == study_id)
                .all()
            )
            subject_numbers = {s.id: s.subject_number for s in existing_subjects}
            ae_by_source: dict[tuple[int, str], AdverseEvent] = {}
            ae_by_legacy: dict[tuple, AdverseEvent] = {}
            for ae in existing_ae_rows:
                if ae.source_record_id:
                    ae_by_source[(ae.subject_id, ae.source_record_id)] = ae
                if ae.source_record_id in (None, _fallback_source_id(
                    subject_numbers[ae.subject_id], ae.ae_name, ae.onset_date
                )):
                    ae_by_legacy[(ae.subject_id, ae.ae_name, ae.onset_date)] = ae
            seen_ae_ids: set[int] = set()
            seen_source_keys: set[tuple[int, str]] = set()
            existing_eff = {
                (ep.subject_id, ep.visit_id, ep.endpoint_name)
                for ep in db.query(EfficacyEndpoint).join(Subject).filter(Subject.study_id == study_id).all()
            }

            for subj_data in parsed.get("subjects", []):
                number = subj_data.get("subject_number")
                if not number:
                    continue
                site_number = subj_data.get("site_number")
                site = find_site_by_number(db, study_id, site_number)
                if site_number and site is None:
                    site = Site(study_id=study_id, site_number=site_number,
                                site_name=subj_data.get("site_name") or f"中心 {site_number}", created_by=user_id)
                    db.add(site)
                    db.flush()
                if number in subject_objs:
                    subj = subject_objs[number]
                    changed = False
                    if subj_data.get("arm_group") and not subj.arm_group:
                        subj.arm_group = subj_data["arm_group"]
                        changed = True
                    if subj_data.get("age") is not None and subj.age is None:
                        subj.age = subj_data["age"]
                        changed = True
                    if subj_data.get("gender") and not subj.gender:
                        subj.gender = subj_data["gender"]
                        changed = True
                    if site and subj.site_id != site.id:
                        subj.site_id = site.id
                        changed = True
                    if subj_data.get("status") and subj.status.value != subj_data["status"]:
                        subj.status = SubjectStatus(subj_data["status"])
                        changed = True
                    if changed:
                        stats["subjects_updated"] += 1
                    continue

                try:
                    status = SubjectStatus(subj_data.get("status") or "enrolled")
                except ValueError:
                    status = SubjectStatus.enrolled
                subject = Subject(
                    study_id=study_id,
                    subject_number=number,
                    arm_group=subj_data.get("arm_group"),
                    age=subj_data.get("age"),
                    gender=subj_data.get("gender"),
                    enrollment_date=subj_data.get("enrollment_date"),
                    first_visit_date=subj_data.get("first_visit_date"),
                    last_visit_date=subj_data.get("last_visit_date"),
                    status=status,
                    site_id=site.id if site else None,
                )
                db.add(subject)
                db.flush()
                subject_map[number] = subject.id
                subject_objs[number] = subject
                stats["subjects"] += 1

            for visit_data in parsed.get("visits", []):
                subj_num = visit_data.get("subject_number")
                visit_name = visit_data.get("visit_name")
                subject_id = subject_map.get(subj_num)
                if not subject_id or not visit_name:
                    continue
                key = (subj_num, visit_name)
                try:
                    vstatus = VisitStatus(visit_data.get("status") or "completed")
                except ValueError:
                    vstatus = VisitStatus.completed

                if key in visit_objs:
                    vis = visit_objs[key]
                    explicit = visit_data["explicit_visit"]
                    if visit_data.get("planned_date") and (explicit or vis.planned_date is None):
                        vis.planned_date = visit_data["planned_date"]
                    if visit_data.get("actual_date") and (explicit or vis.actual_date is None):
                        vis.actual_date = visit_data["actual_date"]
                        vis.status = vstatus
                    if visit_data.get("days_from_planned") is not None:
                        vis.days_from_planned = visit_data["days_from_planned"]
                    if visit_data.get("visit_number") is not None and vis.visit_number is None:
                        vis.visit_number = visit_data["visit_number"]
                    stats["skipped_duplicates"] += 1
                    continue

                visit = Visit(
                    subject_id=subject_id,
                    visit_name=visit_name,
                    visit_number=visit_data.get("visit_number"),
                    planned_date=visit_data.get("planned_date"),
                    actual_date=visit_data.get("actual_date"),
                    status=vstatus,
                    days_from_planned=visit_data.get("days_from_planned"),
                )
                db.add(visit)
                db.flush()
                visit_map[key] = visit.id
                visit_objs[key] = visit
                stats["visits"] += 1

            for lab_data in parsed.get("lab_tests", []):
                subj_num = lab_data.get("subject_number")
                subject_id = subject_map.get(subj_num)
                if not subject_id:
                    continue
                visit_id = visit_map.get((subj_num, lab_data.get("visit_name")))
                source_key = lab_data["source_key"]
                dup_key = _lab_key(subject_id, visit_id, lab_data["test_name"], source_key)
                old = existing_labs.get(dup_key)
                if old is not None and not source_key:
                    old = existing_labs[dup_key]
                    incoming = lab_data.get("value")
                    if incoming is not None and old.value is not None and float(old.value) != float(incoming):
                        safe_detect_conflict(
                            db,
                            entity_type="lab_test",
                            entity_key=f"{subject_id}:{visit_id}:{lab_data.get('test_name')}",
                            field_name="value",
                            source_a="lab_direct",
                            value_a=old.value,
                            recorded_at_a=old.created_at,
                            source_b="edc",
                            value_b=incoming,
                        )
                    stats["skipped_duplicates"] += 1
                    continue
                lab_row = dict(lab_data)
                report = validate_instance(lab_row, "LaboratoryResult")
                label = f"LAB {subj_num}/{lab_data.get('test_name')}"
                for line in issues_as_strings(report, label):
                    (errors if "[错误]" in line else warnings).append(line)
                validation_issues.append({"row": label, **report.to_dict()})
                if not report.valid:
                    stats["validation_rejected"] += 1
                    continue
                stamp_provenance(lab_row, "LaboratoryResult")
                grade = self._parse_grade(lab_row.get("grade"))
                try:
                    cs = AECSFlag(lab_row["cs_flag"]) if lab_row.get("cs_flag") and lab_row.get("cs_flag") not in (
                        "Not Applicable", "Not Collected", "Not Provided", "Missing", "Restricted Access",
                    ) else None
                except ValueError:
                    cs = None
                lab_value = lab_row.get("value")
                if isinstance(lab_value, str):
                    lab_value = None
                lab = LabTest(
                    subject_id=subject_id,
                    visit_id=visit_id,
                    test_name=lab_row.get("test_name"),
                    test_code=lab_row.get("test_code"),
                    value=lab_value,
                    unit=lab_row.get("unit") if not isinstance(lab_row.get("unit"), str) or lab_row.get("unit") not in {
                        "Not Applicable", "Not Collected", "Not Provided", "Missing", "Restricted Access",
                    } else None,
                    reference_low=lab_row.get("reference_low"),
                    reference_high=lab_row.get("reference_high"),
                    grade=grade,
                    cs_flag=cs,
                    abnormal_flag=lab_data.get("abnormal_flag"),
                    schema_version=lab_row.get("schema_version"),
                    validator_version=lab_row.get("validator_version"),
                    template_version=lab_row.get("template_version"),
                )
                evidence = {
                    **lab_data["source"], "key": source_key, "batch_id": batch.id,
                    "file": batch.source_filename,
                    "rule": (old.edc_evidence or {}).get("rule") if old else None,
                }
                kind = lab_review_kind(lab, evidence["reference_reported"])
                if old is not None:
                    tracked = ("visit_id", "value", "unit", "reference_low", "reference_high", "grade", "cs_flag", "abnormal_flag")
                    changed = {name: getattr(lab, name) for name in tracked if getattr(lab, name) != getattr(old, name)}
                    if not changed and evidence["fields"] == (old.edc_evidence or {}).get("fields"):
                        stats["skipped_duplicates"] += 1
                        continue
                    for name, value in changed.items():
                        setattr(old, name, value)
                    old.edc_evidence = {**evidence, "rule": kind or ("revised" if evidence["rule"] else None)}
                    stats["lab_tests"] += 1
                    continue
                lab.edc_evidence = {**evidence, "rule": kind}
                db.add(lab)
                existing_labs[dup_key] = lab
                stats["lab_tests"] += 1

            for ae_data in ae_entries:
                subj_num = ae_data.get("subject_number")
                subject_id = subject_map.get(subj_num)
                if not subject_id:
                    if import_mode == "snapshot":
                        raise ValueError("全量 AE 快照包含未识别的受试者")
                    continue
                ae_row = dict(ae_data)
                report = validate_instance(ae_row, "AdverseEvent")
                label = f"AE {subj_num}/{ae_data.get('ae_name')}"
                for line in issues_as_strings(report, label):
                    (errors if "[错误]" in line else warnings).append(line)
                validation_issues.append({"row": label, **report.to_dict()})
                if not report.valid:
                    if import_mode == "snapshot":
                        raise ValueError(f"全量 AE 快照含未通过校验的记录（{label}），未应用删除")
                    stats["validation_rejected"] += 1
                    continue
                stamp_provenance(ae_row, "AdverseEvent")
                nullish = {
                    "Not Applicable", "Not Collected", "Not Provided", "Missing", "Restricted Access",
                }
                rel_raw = ae_row.get("relationship")
                try:
                    rel = AERelationship(rel_raw) if rel_raw and rel_raw not in nullish else None
                except ValueError:
                    rel = None
                onset = ae_row.get("onset_date") if isinstance(ae_row.get("onset_date"), datetime) else ae_data.get("onset_date")
                end_date = ae_row.get("end_date") if isinstance(ae_row.get("end_date"), datetime) else ae_data.get("end_date")
                worsened = ae_row.get("worsened_at") if isinstance(ae_row.get("worsened_at"), datetime) else ae_data.get("worsened_at")
                meddra_soc = ae_row.get("meddra_soc") if ae_row.get("meddra_soc") not in nullish else None
                meddra_pt = ae_row.get("meddra_pt") if ae_row.get("meddra_pt") not in nullish else None
                outcome = ae_row.get("outcome") if ae_row.get("outcome") not in nullish else None
                action_taken = ae_row.get("action_taken") if ae_row.get("action_taken") not in nullish else None
                serious_criteria = ae_row.get("serious_criteria") if ae_row.get("serious_criteria") not in nullish else None
                grade = self._parse_grade(ae_row.get("severity_grade"))
                explicit_source_id = ae_data.get("source_record_id")
                source_id = explicit_source_id or _fallback_source_id(subj_num, ae_row["ae_name"], onset)
                source_key = (subject_id, source_id)
                if explicit_source_id and source_key in seen_source_keys:
                    raise ValueError(f"同一受试者存在重复 AE 源记录标识（{subj_num}/{source_id}）")
                seen_source_keys.add(source_key)
                content = {
                    "ae_name": ae_row.get("ae_name"),
                    "meddra_soc": meddra_soc,
                    "meddra_pt": meddra_pt,
                    "onset_date": onset,
                    "onset_precision": ae_data.get("onset_precision") or "unknown",
                    "worsened_at": worsened,
                    "end_date": end_date,
                    "severity_grade": grade.value if grade else None,
                    "is_sae": bool(ae_row.get("is_sae", False)),
                    "relationship": rel.value if rel else None,
                    "action_taken": action_taken,
                    "outcome": outcome,
                    "serious_criteria": serious_criteria,
                }
                content_hash = _ae_content_hash(content)
                existing = ae_by_source.get(source_key)
                if existing is None:
                    existing = ae_by_legacy.pop((subject_id, ae_row["ae_name"], onset), None)
                if existing is not None:
                    seen_ae_ids.add(existing.id)
                    if existing.source_record_id != source_id:
                        ae_by_source.pop((subject_id, existing.source_record_id), None)
                    existing.source_record_id = source_id
                    ae_by_source[source_key] = existing
                    existing.last_seen_batch_id = batch.id
                    if existing.content_hash == content_hash and existing.deleted_at is None:
                        if existing.import_batch_id != batch.id:
                            existing.change_status = "unchanged"
                        stats["adverse_events_unchanged"] += 1
                        stats["skipped_duplicates"] += 1
                        continue
                    existing.ae_name = content["ae_name"]
                    existing.meddra_soc = meddra_soc
                    existing.meddra_pt = meddra_pt
                    existing.onset_date = onset
                    existing.onset_precision = content["onset_precision"]
                    existing.worsened_at = worsened
                    existing.end_date = end_date
                    existing.severity_grade = grade
                    existing.is_sae = bool(ae_row.get("is_sae", False))
                    existing.is_aesi = bool(ae_data.get("is_aesi", False)) or existing.is_aesi
                    existing.relationship = rel
                    existing.action_taken = action_taken
                    existing.outcome = outcome
                    existing.serious_criteria = serious_criteria
                    existing.content_hash = content_hash
                    existing.change_status = "revised"
                    existing.import_batch_id = batch.id
                    existing.deleted_at = None
                    existing.schema_version = ae_row.get("schema_version") or existing.schema_version
                    existing.validator_version = ae_row.get("validator_version") or existing.validator_version
                    existing.template_version = ae_row.get("template_version") or existing.template_version
                    stats["adverse_events_updated"] += 1
                    continue
                ae = AdverseEvent(
                    subject_id=subject_id,
                    ae_name=ae_row.get("ae_name"),
                    meddra_soc=meddra_soc,
                    meddra_pt=meddra_pt,
                    onset_date=onset,
                    onset_precision=content["onset_precision"],
                    worsened_at=worsened,
                    end_date=end_date,
                    severity_grade=grade,
                    is_sae=bool(ae_row.get("is_sae", False)),
                    is_aesi=bool(ae_data.get("is_aesi", False)),
                    relationship=rel,
                    action_taken=action_taken,
                    outcome=outcome,
                    serious_criteria=serious_criteria,
                    source_record_id=source_id,
                    import_batch_id=batch.id,
                    last_seen_batch_id=batch.id,
                    content_hash=content_hash,
                    change_status="new",
                    schema_version=ae_row.get("schema_version"),
                    validator_version=ae_row.get("validator_version"),
                    template_version=ae_row.get("template_version"),
                )
                db.add(ae)
                db.flush()
                ae_by_source[source_key] = ae
                seen_ae_ids.add(ae.id)
                stats["adverse_events"] += 1

            for ae in existing_ae_rows:
                if ae.id in seen_ae_ids or ae.deleted_at is not None:
                    continue
                if import_mode == "snapshot":
                    legacy_id = _fallback_source_id(subject_numbers[ae.subject_id], ae.ae_name, ae.onset_date)
                    if ae.source_record_id in (None, legacy_id):
                        raise ValueError("全量 AE 快照中存在无法按源标识核对的既有 AE，未应用删除")
                    ae.deleted_at = datetime.utcnow()
                    ae.change_status = "deleted"
                    stats["adverse_events_deleted"] += 1
                else:
                    ae.change_status = "unchanged"

            for eff_data in parsed.get("efficacy", []):
                subj_num = eff_data.get("subject_number")
                subject_id = subject_map.get(subj_num)
                if not subject_id:
                    continue
                visit_id = visit_map.get((subj_num, eff_data.get("visit_name")))
                dup_key = (subject_id, visit_id, eff_data.get("endpoint_name"))
                if dup_key in existing_eff:
                    stats["skipped_duplicates"] += 1
                    continue
                try:
                    etype = EndpointType(eff_data.get("endpoint_type") or "primary")
                except ValueError:
                    etype = EndpointType.primary
                endpoint = EfficacyEndpoint(
                    subject_id=subject_id,
                    visit_id=visit_id,
                    endpoint_name=eff_data.get("endpoint_name"),
                    endpoint_type=etype,
                    value=eff_data.get("value"),
                    unit=eff_data.get("unit"),
                )
                db.add(endpoint)
                existing_eff.add(dup_key)
                stats["efficacy_endpoints"] += 1

            for mh in parsed.get("medical_histories") or []:
                sid = subject_map.get(mh.get("subject_number"))
                name = mh.get("condition_name")
                if not sid or not name:
                    continue
                exists = db.query(MedicalHistory).filter(
                    MedicalHistory.subject_id == sid,
                    MedicalHistory.condition_name == name,
                ).first()
                if exists:
                    stats["skipped_duplicates"] += 1
                    continue
                db.add(MedicalHistory(
                    subject_id=sid,
                    condition_name=name,
                    category=mh.get("category") or "condition",
                    start_date=mh.get("start_date"),
                    ongoing=True if mh.get("ongoing") is None else bool(mh.get("ongoing")),
                ))
                stats["medical_histories"] += 1

            for cm in parsed.get("concomitant_medications") or []:
                sid = subject_map.get(cm.get("subject_number"))
                name = cm.get("drug_name")
                if not sid or not name:
                    continue
                exists = db.query(ConcomitantMedication).filter(
                    ConcomitantMedication.subject_id == sid,
                    ConcomitantMedication.drug_name == name,
                ).first()
                if exists:
                    stats["skipped_duplicates"] += 1
                    continue
                db.add(ConcomitantMedication(
                    subject_id=sid,
                    drug_name=name,
                    dose=cm.get("dose"),
                    frequency=cm.get("frequency"),
                    indication=cm.get("indication"),
                    start_date=cm.get("start_date"),
                    end_date=cm.get("end_date"),
                ))
                stats["concomitant_medications"] += 1

            self._import_exposures(db, study_id, subject_map, parsed.get("exposures") or [], stats)

            imported = (
                stats["subjects"] + stats["visits"] + stats["lab_tests"]
                + stats["adverse_events"] + stats["efficacy_endpoints"]
                + stats["medical_histories"] + stats["concomitant_medications"]
                + stats["exposures"] + stats["exposures_updated"]
            )
            stats["total"] = imported + stats["skipped_duplicates"] + parsed.get("skipped_rows", 0) + stats["validation_rejected"]
            stats["valid"] = imported
            stats["invalid"] = parsed.get("skipped_rows", 0) + stats["validation_rejected"]
            stats["errors"] = errors
            stats["warnings"] = warnings
            stats["validation_issues"] = validation_issues
            stats["format"] = parsed.get("format_type")
            stats["mapped_fields"] = parsed.get("mapped_fields") or {}
            stats["vendor_adapter"] = parsed.get("vendor_adapter")
            stats["virtual_notice"] = parsed.get("virtual_notice")
            stats["template_version"] = parsed.get("template_version")
            from app.services.clinical_dictionary.compiler import VALIDATOR_VERSION
            stats["validator_version"] = VALIDATOR_VERSION

            from app.services.aesi_service import rematch_study
            stats["aesi_matched"] = rematch_study(db, study_id)

            study.edc_source = batch.source_filename
            batch.stats_json = json.dumps(stats, default=str)
            batch.safety_snapshot = capture_batch_snapshot(db, batch)
            db.commit()

            logger.info(f"EDC data imported for study {study_id}: {stats}")
            return stats

        except Exception as e:
            db.rollback()
            logger.error(f"EDC import failed for study {study_id}: {e}")
            raise

    def _import_exposures(self, db: Session, study_id: int, subject_map: dict, rows: list[dict], stats: dict):
        if not rows:
            return
        existing = {
            (record.subject_id, record.edc_record_key): record
            for record in db.query(DrugExposure).filter(
                DrugExposure.study_id == study_id, DrugExposure.edc_record_key.is_not(None),
            )
        }
        seen = {}
        for row in rows:
            subject_id = subject_map[row["subject_number"]]
            source = row["source_record_id"]
            identity = ("source", source) if source else ("span", row["drug_name"], row["dose"])
            record_key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
            key = (subject_id, record_key)
            fields = {
                "drug_name": row["drug_name"],
                "drug_role": row["drug_role"],
                "dose": row["dose"],
                "route": row["route"],
                "start_date": row["start_date"],
                "end_date": row["end_date"],
                "dose_changed": row["dose_changed"],
                "change_reason": row["change_reason"],
            }
            if key in seen:
                if seen[key] != fields:
                    raise ValueError(
                        f"受试者 {row['subject_number']} 存在无法区分的多条给药记录，请提供各自的源记录标识"
                    )
                stats["skipped_duplicates"] += 1
                continue
            seen[key] = fields
            record = existing.get(key)
            if record is None:
                db.add(DrugExposure(study_id=study_id, subject_id=subject_id, edc_record_key=record_key, **fields))
                stats["exposures"] += 1
                continue
            changes = {name: value for name, value in fields.items() if getattr(record, name) != value}
            if not changes:
                stats["skipped_duplicates"] += 1
                continue
            for name, value in changes.items():
                setattr(record, name, value)
            stats["exposures_updated"] += 1

    def get_subject_efficacy(
        self,
        db: Session,
        subject_id: int,
        endpoint_name: Optional[str] = None,
    ) -> list[dict]:
        """受试者级别疗效数据"""
        query = (
            db.query(EfficacyEndpoint, Visit)
            .join(Visit, EfficacyEndpoint.visit_id == Visit.id, isouter=True)
            .filter(EfficacyEndpoint.subject_id == subject_id)
        )
        if endpoint_name:
            query = query.filter(EfficacyEndpoint.endpoint_name == endpoint_name)

        results = []
        for endpoint, visit in query.order_by(Visit.visit_number).all():
            results.append({
                "subject_id": subject_id,
                "endpoint_name": endpoint.endpoint_name,
                "visit_name": visit.visit_name if visit else None,
                "visit": visit.visit_name if visit else None,
                "value": endpoint.value,
                "unit": endpoint.unit,
                "visit_order": visit.visit_number if visit else None,
            })
        return results

    def get_population_efficacy(
        self,
        db: Session,
        study_id: int,
        endpoint_name: str,
    ) -> list[dict]:
        """人群级别疗效统计（按访视）"""
        query = (
            db.query(EfficacyEndpoint, Visit, Subject.arm_group)
            .join(Visit, EfficacyEndpoint.visit_id == Visit.id, isouter=True)
            .join(Subject, EfficacyEndpoint.subject_id == Subject.id)
            .filter(
                Subject.study_id == study_id,
                EfficacyEndpoint.endpoint_name == endpoint_name,
                EfficacyEndpoint.value.isnot(None),
            )
        )

        # 按访视和组别分组统计
        visit_groups = defaultdict(lambda: {"values": [], "arm_groups": set()})
        for endpoint, visit, arm_group in query.all():
            key = (visit.visit_name if visit else "Unknown", visit.visit_number if visit else 999)
            visit_groups[key]["values"].append(endpoint.value)
            if arm_group:
                visit_groups[key]["arm_groups"].add(arm_group)

        results = []
        for (visit_name, visit_order), data in sorted(visit_groups.items(), key=lambda x: x[0][1]):
            values = data["values"]
            results.append({
                "visit_name": visit_name,
                "visit_order": visit_order,
                "endpoint_name": endpoint_name,
                "n": len(values),
                "mean": round(sum(values) / len(values), 2) if values else None,
                "std": round(self._std(values), 2) if len(values) > 1 else None,
                "median": self._median(values),
                "min": min(values) if values else None,
                "max": max(values) if values else None,
                "arm_groups": list(data["arm_groups"]),
            })
        return results

    def get_group_compare_efficacy(
        self,
        db: Session,
        study_id: int,
        endpoint_name: str,
    ) -> list[dict]:
        """组间比较疗效（含 p 值）"""
        query = (
            db.query(EfficacyEndpoint, Visit, Subject.arm_group)
            .join(Visit, EfficacyEndpoint.visit_id == Visit.id, isouter=True)
            .join(Subject, EfficacyEndpoint.subject_id == Subject.id)
            .filter(
                Subject.study_id == study_id,
                EfficacyEndpoint.endpoint_name == endpoint_name,
                EfficacyEndpoint.value.isnot(None),
                Subject.arm_group.isnot(None),
            )
        )

        # 按访视和组别分组
        visit_groups = defaultdict(lambda: defaultdict(list))
        for endpoint, visit, arm_group in query.all():
            visit_name = visit.visit_name if visit else "Unknown"
            visit_groups[visit_name][arm_group].append(endpoint.value)

        results = []
        for visit_name, groups in visit_groups.items():
            group_names = list(groups.keys())
            if len(group_names) < 2:
                results.append({
                    "visit_name": visit_name,
                    "endpoint_name": endpoint_name,
                    "groups": [
                        {
                            "arm_group": g,
                            "n": len(groups[g]),
                            "mean": round(sum(groups[g]) / len(groups[g]), 2),
                            "std": round(self._std(groups[g]), 2) if len(groups[g]) > 1 else None,
                        }
                        for g in group_names
                    ],
                    "p_value": None,
                    "significant": None,
                })
                continue

            # 简单 t 检验（两组比较）
            g1, g2 = groups[group_names[0]], groups[group_names[1]]
            p_value = self._t_test(g1, g2)
            results.append({
                "visit_name": visit_name,
                "endpoint_name": endpoint_name,
                "groups": [
                    {
                        "arm_group": group_names[0],
                        "n": len(g1),
                        "mean": round(sum(g1) / len(g1), 2),
                        "std": round(self._std(g1), 2) if len(g1) > 1 else None,
                    },
                    {
                        "arm_group": group_names[1],
                        "n": len(g2),
                        "mean": round(sum(g2) / len(g2), 2),
                        "std": round(self._std(g2), 2) if len(g2) > 1 else None,
                    },
                ],
                "p_value": round(p_value, 4) if p_value is not None else None,
                "significant": p_value < 0.05 if p_value is not None else None,
            })
        return results

    def get_efficacy_alerts(self, db: Session, study_id: int) -> list[dict]:
        """疗效异常检测（阈值违反、恶化趋势、缺失数据）"""
        alerts = []

        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()

        for subject in subjects:
            # 1. 阈值违反检测
            efficacy_data = db.query(EfficacyEndpoint).filter(
                EfficacyEndpoint.subject_id == subject.id,
                EfficacyEndpoint.value.isnot(None),
            ).all()

            for ep in efficacy_data:
                # 检查极端值
                if ep.value is not None:
                    mean_val = (
                        db.query(sa_func.avg(EfficacyEndpoint.value))
                        .filter(EfficacyEndpoint.endpoint_name == ep.endpoint_name)
                        .scalar()
                    )
                    if mean_val and abs(ep.value - mean_val) > 3 * self._std_from_db(
                        db, EfficacyEndpoint.value, EfficacyEndpoint.endpoint_name == ep.endpoint_name
                    ):
                        alerts.append({
                            "type": "threshold_violation",
                            "subject_id": subject.id,
                            "subject_number": subject.subject_number,
                            "endpoint_name": ep.endpoint_name,
                            "value": ep.value,
                            "mean": round(mean_val, 2),
                            "message": f"Subject {subject.subject_number} {ep.endpoint_name}={ep.value} exceeds 3 SD from mean",
                        })

            # 2. 恶化趋势检测
            visits = (
                db.query(EfficacyEndpoint, Visit)
                .join(Visit, EfficacyEndpoint.visit_id == Visit.id, isouter=True)
                .filter(
                    EfficacyEndpoint.subject_id == subject.id,
                    EfficacyEndpoint.value.isnot(None),
                )
                .order_by(Visit.visit_number)
                .all()
            )

            endpoint_visits = defaultdict(list)
            for ep, visit in visits:
                endpoint_visits[ep.endpoint_name].append((visit.visit_number if visit else 0, ep.value))

            for ep_name, values in endpoint_visits.items():
                if len(values) >= 3:
                    values_sorted = sorted(values, key=lambda x: x[0])
                    vals = [v[1] for v in values_sorted]
                    if self._is_monotonically_worsening(vals):
                        alerts.append({
                            "type": "worsening_trend",
                            "subject_id": subject.id,
                            "subject_number": subject.subject_number,
                            "endpoint_name": ep_name,
                            "values": vals,
                            "message": f"Subject {subject.subject_number} shows worsening trend in {ep_name}",
                        })

            # 3. 缺失数据检测
            planned_visits = db.query(Visit).filter(
                Visit.subject_id == subject.id,
                Visit.status.in_([VisitStatus.planned, VisitStatus.window_violation]),
            ).all()
            for pv in planned_visits:
                efficacy_at_visit = db.query(EfficacyEndpoint).filter(
                    EfficacyEndpoint.visit_id == pv.id,
                ).first()
                if not efficacy_at_visit:
                    alerts.append({
                        "type": "missing_data",
                        "subject_id": subject.id,
                        "subject_number": subject.subject_number,
                        "visit_name": pv.visit_name,
                        "message": f"Subject {subject.subject_number} missing efficacy data at {pv.visit_name}",
                    })

        return alerts

    def get_subject_safety(self, db: Session, subject_id: int) -> dict:
        """受试者级别安全性分析"""
        subject = db.query(Subject).filter(Subject.id == subject_id).first()
        if not subject:
            return {}

        aes = db.query(AdverseEvent).filter(
            AdverseEvent.subject_id == subject_id
        ).all()

        aes_data = []
        grade_dist = defaultdict(int)
        soc_dist = defaultdict(int)

        for ae in aes:
            ae_dict = {
                "ae_name": ae.ae_name,
                "meddra_soc": ae.meddra_soc,
                "meddra_pt": ae.meddra_pt,
                "severity_grade": ae.severity_grade.value if ae.severity_grade else None,
                "is_sae": ae.is_sae,
                "is_aesi": ae.is_aesi,
                "onset_date": ae.onset_date,
                "end_date": ae.end_date,
                "relationship": ae.relationship.value if ae.relationship else None,
                "action_taken": ae.action_taken,
                "outcome": ae.outcome,
            }
            aes_data.append(ae_dict)
            if ae.severity_grade:
                grade_dist[f"Grade {ae.severity_grade.value}"] += 1
            if ae.meddra_soc:
                soc_dist[ae.meddra_soc] += 1

        return {
            "subject_id": subject_id,
            "subject_number": subject.subject_number,
            "arm_group": subject.arm_group,
            "ae_count": len(aes),
            "sae_count": sum(1 for ae in aes if ae.is_sae),
            "aesi_count": sum(1 for ae in aes if ae.is_aesi),
            "grade_distribution": dict(grade_dist),
            "soc_distribution": dict(soc_dist),
            "adverse_events": aes_data,
        }

    def get_population_safety(
        self, db: Session, study_id: int, batch_id: int | None = None, rule_version: str | None = None,
    ) -> dict:
        from app.models.agent_runtime import ClinicalRulePackage
        from app.services.ae_review_service import find_edc_batch
        from app.services.clinical_statistics import analyze_batch_safety, safety_analysis

        batch = find_edc_batch(db, study_id, batch_id)
        if batch is None:
            if rule_version:
                raise ValueError("指定规则版本需要 EDC 批次")
            return safety_analysis(db, study_id)[0]
        snapshot = batch.safety_snapshot
        rule = None
        if rule_version and rule_version != (snapshot["rule"] or {}).get("version"):
            rule = db.query(ClinicalRulePackage).filter_by(study_id=study_id, version=rule_version).filter(
                ClinicalRulePackage.approved_at.is_not(None),
            ).one_or_none()
            if rule is None:
                raise ValueError("该研究没有指定的已批准规则版本")
        return {
            **analyze_batch_safety(study_id, snapshot, rule),
            "import_batch_id": batch.id,
            "import_batch_label": batch.batch_label,
            "business_cutoff": batch.business_cutoff.isoformat() if batch.business_cutoff else None,
        }

    def get_ae_list(
        self,
        db: Session,
        study_id: int,
        soc: Optional[str] = None,
        grade: Optional[int] = None,
        serious: Optional[bool] = None,
        change_status: Optional[str] = None,
        review_status: Optional[str] = None,
        batch_id: Optional[int] = None,
    ):
        """不良事件列表（含增量与审阅状态）"""
        from app.services.ae_review_service import list_study_aes
        payload = list_study_aes(
            db,
            study_id,
            soc=soc,
            grade=grade,
            serious=serious,
            change_status=change_status,
            review_status=review_status,
            batch_id=batch_id,
        )
        return payload

    def get_ae_distribution(self, db: Session, study_id: int) -> list[dict]:
        """不良事件按 SOC/PT 分布（受试者去重）"""
        from app.services.clinical_statistics import safety_analysis
        result = safety_analysis(db, study_id)[0]
        return [
            {
                "soc": row["soc"],
                "pt": None,
                "count": row["subject_count"],
                "event_count": row.get("count"),
                "subject_count": row["subject_count"],
                "subject_rate": row.get("subject_rate"),
            }
            for row in result.get("soc_distribution") or []
        ]

    def list_subjects(self, db: Session, study_id: int) -> list[dict]:
        """受试者列表"""
        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()
        rows = []
        for s in subjects:
            site_number, site_name = site_display(db, s)
            rows.append({
                "id": s.id,
                "subject_id": str(s.id),
                "subject_number": s.subject_number,
                "arm_group": s.arm_group,
                "age": s.age,
                "gender": s.gender,
                "status": s.status.value if s.status else None,
                "enrollment_date": s.enrollment_date,
                "site_id": s.site_id,
                "site_number": site_number,
                "site_name": site_name,
            })
        return rows

    def get_subject_events(self, db: Session, subject_id: int) -> list[dict]:
        """受试者事件时间线"""
        events = []
        # 访视
        for v in db.query(Visit).filter(Visit.subject_id == subject_id).order_by(Visit.visit_number).all():
            events.append({
                "type": "visit",
                "name": v.visit_name,
                "date": v.actual_date or v.planned_date,
                "status": v.status.value if v.status else None,
            })
        # 不良事件
        for ae in db.query(AdverseEvent).filter(AdverseEvent.subject_id == subject_id).order_by(AdverseEvent.onset_date).all():
            events.append({
                "type": "ae",
                "name": ae.ae_name,
                "date": ae.onset_date,
                "status": ae.outcome,
                "severity": ae.severity_grade.value if ae.severity_grade else None,
            })
        # 实验室检查
        for lab in db.query(LabTest).filter(LabTest.subject_id == subject_id).order_by(LabTest.created_at).all():
            events.append({
                "type": "lab",
                "name": lab.test_name,
                "date": lab.created_at,
                "value": lab.value,
                "unit": lab.unit,
                "abnormal": lab.abnormal_flag,
            })
        # 疗效终点
        for ep in db.query(EfficacyEndpoint).filter(EfficacyEndpoint.subject_id == subject_id).all():
            events.append({
                "type": "efficacy",
                "name": ep.endpoint_name,
                "date": ep.created_at,
                "value": ep.value,
                "unit": ep.unit,
            })
        events.sort(key=lambda x: x.get("date") or datetime.min)
        return events

    def get_site_compare_safety(self, db: Session, study_id: int) -> list[dict]:
        """中心级别安全性比较（用于森林图）"""
        subjects = db.query(Subject).filter(Subject.study_id == study_id).all()

        site_data = defaultdict(lambda: {"subjects": [], "teae": 0, "sae": 0, "site_name": ""})

        for subject in subjects:
            site_number, site_name = site_display(db, subject)
            site_data[site_number]["subjects"].append(subject.id)
            site_data[site_number]["site_name"] = site_name

            ae_count = (
                db.query(sa_func.count(AdverseEvent.id))
                .filter(AdverseEvent.subject_id == subject.id)
                .scalar()
            )
            sae_count = (
                db.query(sa_func.count(AdverseEvent.id))
                .filter(
                    AdverseEvent.subject_id == subject.id,
                    AdverseEvent.is_sae == True,
                )
                .scalar()
            )
            if ae_count > 0:
                site_data[site_key]["teae"] += 1
            if sae_count > 0:
                site_data[site_key]["sae"] += 1

        results = []
        total_subjects = len(subjects)
        for site_id, data in site_data.items():
            n = len(data["subjects"])
            teae_rate = data["teae"] / n if n > 0 else 0
            sae_rate = data["sae"] / n if n > 0 else 0

            # 95% CI (Wald)
            teae_ci = self._wald_ci(data["teae"], n)
            sae_ci = self._wald_ci(data["sae"], n)

            results.append({
                "site_id": site_id,
                "site_name": data.get("site_name") or site_id,
                "patient_count": n,
                "teae_rate": round(teae_rate * 100, 1),
                "sae_rate": round(sae_rate * 100, 1),
                "teae_ci_low": round(teae_ci[0] * 100, 1),
                "teae_ci_high": round(teae_ci[1] * 100, 1),
                "sae_ci_low": round(sae_ci[0] * 100, 1),
                "sae_ci_high": round(sae_ci[1] * 100, 1),
            })
        return results

    def get_safety_trend(self, db: Session, study_id: int, period: str = "month") -> dict:
        from app.services.clinical_statistics import safety_trend
        return safety_trend(db, study_id, period)

    def get_subject_lab(self, db: Session, subject_id: int) -> list[dict]:
        """受试者级别实验室检查数据"""
        labs = (
            db.query(LabTest, Visit)
            .join(Visit, LabTest.visit_id == Visit.id, isouter=True)
            .filter(LabTest.subject_id == subject_id)
            .order_by(Visit.visit_number)
            .all()
        )

        results = []
        for lab, visit in labs:
            results.append({
                "test_name": lab.test_name,
                "test_code": lab.test_code,
                "value": lab.value,
                "unit": lab.unit,
                "reference_low": lab.reference_low,
                "reference_high": lab.reference_high,
                "grade": lab.grade.value if lab.grade else None,
                "cs_flag": lab.cs_flag.value if lab.cs_flag else None,
                "abnormal_flag": lab.abnormal_flag,
                "visit_name": visit.visit_name if visit else None,
                "visit_order": visit.visit_number if visit else None,
            })
        return results

    def get_population_lab(self, db: Session, study_id: int, test_name: str) -> list[dict]:
        """人群级别的实验室检查统计（按受试者/访视分组）"""
        labs = (
            db.query(LabTest, Subject, Visit)
            .join(Subject, LabTest.subject_id == Subject.id)
            .join(Visit, LabTest.visit_id == Visit.id, isouter=True)
            .filter(
                Subject.study_id == study_id,
                LabTest.test_name.ilike(f"%{test_name}%"),
            )
            .order_by(Subject.subject_number, Visit.visit_number)
            .all()
        )

        # 按 subject_id 分组
        subj_data = defaultdict(list)
        subj_names = {}
        for lab, subj, visit in labs:
            subj_data[lab.subject_id].append({
                "visit": visit.visit_name if visit else "Unknown",
                "visit_number": visit.visit_number if visit else 0,
                "value": lab.value,
                "unit": lab.unit,
                "lower_normal": lab.reference_low or 0,
                "upper_normal": lab.reference_high or 0,
                "abnormal_flag": lab.abnormal_flag,
            })
            subj_names[lab.subject_id] = subj.subject_number if subj else ""

        results = []
        for subj_id, data in sorted(subj_data.items()):
            data.sort(key=lambda x: x["visit_number"])
            results.append({
                "test_name": test_name,
                "subject_id": subj_names.get(subj_id, str(subj_id)),
                "data": data,
            })
        return results

    def calculate_ctcae_grade(
        self,
        test_name: str,
        value: float,
        reference_high: Optional[float] = None,
    ) -> int:
        from app.services.ctcae_engine import compute_grade
        return compute_grade(test_name, value, reference_high=reference_high)

    def _parse_grade(self, grade_value) -> Optional[AEGrade]:
        """解析等级值"""
        if grade_value is None:
            return None
        if isinstance(grade_value, AEGrade):
            return grade_value
        try:
            g = int(grade_value)
            if 1 <= g <= 5:
                return AEGrade(str(g))
        except (ValueError, TypeError):
            pass
        return None

    # ---- 统计工具方法 ----

    def _std(self, values: list[float]) -> float:
        """计算标准差"""
        if len(values) < 2:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / (len(values) - 1)
        return math.sqrt(variance)

    def _median(self, values: list[float]) -> float:
        """计算中位数"""
        if not values:
            return 0.0
        sorted_vals = sorted(values)
        n = len(sorted_vals)
        if n % 2 == 0:
            return (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2
        return sorted_vals[n // 2]

    def _t_test(self, group1: list[float], group2: list[float]) -> Optional[float]:
        from app.services.clinical_statistics import welch_pvalue
        return welch_pvalue(group1, group2)

    def _t_to_p(self, t: float, df: int) -> float:
        """t 统计量转 p 值（正态近似，df 较大时准确）"""
        # 使用误差函数近似
        x = t * math.sqrt(df / (df + t * t)) if (df + t * t) > 0 else t
        p = 2 * (1 - self._normal_cdf(abs(x) * math.sqrt(df)))
        return max(0, min(1, p))

    def _normal_cdf(self, x: float) -> float:
        """标准正态分布 CDF 近似"""
        return 0.5 * (1 + math.erf(x / math.sqrt(2)))

    def _std_from_db(self, db, column, filter_expr) -> float:
        """从数据库计算标准差"""
        mean_val = db.query(sa_func.avg(column)).filter(filter_expr).scalar()
        if not mean_val:
            return 0.0
        values = db.query(column).filter(filter_expr, column.isnot(None)).all()
        values = [v[0] for v in values if v[0] is not None]
        return self._std(values)

    def _wald_ci(self, successes: int, total: int, confidence: float = 0.95) -> tuple[float, float]:
        from app.services.clinical_statistics import wilson
        return tuple(wilson(successes, total, confidence))

    def _is_monotonically_worsening(self, values: list[float], threshold: int = 3) -> bool:
        """检测恶化趋势（连续上升或下降）"""
        if len(values) < threshold:
            return False
        increasing = all(values[i] <= values[i + 1] for i in range(len(values) - 1))
        decreasing = all(values[i] >= values[i + 1] for i in range(len(values) - 1))
        return increasing or decreasing


monitoring_service = MonitoringService()
