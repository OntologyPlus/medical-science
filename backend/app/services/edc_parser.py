import os
import csv
import hashlib
import json
import logging
import re
from datetime import date, datetime
from io import BytesIO, StringIO
from typing import Optional

from app.services.clinical_dictionary.compiler import load_edc_mappings

logger = logging.getLogger(__name__)

# 本系统当前支持的 Listing 布局（厂商 Rave/InForm 全量导出待确认前，以此为准）
_LISTING_COLUMNS = (
    "record_type subject_number arm_group age gender site_number visit_name visit_number planned_date visit_date "
    "test_name value unit cs_flag ae_name meddra_pt meddra_soc severity_grade is_sae relationship endpoint_name "
    "cm_name mh_name mh_category dose route frequency indication ongoing dose_changed change_reason ae_onset_date "
    "onset_precision worsened_at ae_end_date action_taken outcome serious_criteria source_record_id "
    "exposure_start_date exposure_end_date reference_low reference_high"
).split()
_AE_EXAMPLE = {
    "record_type": "AE", "subject_number": "001-099", "site_number": "01", "source_record_id": "AE-001",
    "ae_name": "头痛", "meddra_pt": "头痛", "meddra_soc": "神经系统疾病", "severity_grade": 2,
    "is_sae": "false", "relationship": "possible", "ae_onset_date": "2025-07-10", "onset_precision": "day",
    "ae_end_date": "2025-07-12", "outcome": "recovered",
}
_EXPOSURE_EXAMPLE = {
    "record_type": "EX", "subject_number": "001-099", "site_number": "01",
    "test_name": "产品A", "dose": "300mg", "route": "皮下注射", "exposure_start_date": "2025-07-01",
}


def _build_listing_csv() -> str:
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=_LISTING_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows([
        {"record_type": "SUBJECT", "subject_number": "001-099", "age": 42, "gender": "F", "site_number": "01"},
        {"record_type": "VISIT", "subject_number": "001-099", "visit_name": "第4周", "visit_number": 3,
         "planned_date": "2025-07-01", "visit_date": "2025-07-12"},
        {"record_type": "LAB", "subject_number": "001-099", "visit_name": "第4周", "visit_date": "2025-07-12",
         "test_name": "ALT", "value": 55, "unit": "U/L", "cs_flag": "NCS", "reference_high": 40},
        _AE_EXAMPLE,
        _EXPOSURE_EXAMPLE,
    ])
    return output.getvalue()


LISTING_TEMPLATE_CSV = _build_listing_csv()



def _load_edc_formats() -> dict:
    mappings = load_edc_mappings()
    formats = mappings.get("formats") or {}
    if not formats:
        logger.warning("EDC mappings.yaml 为空，导入将无法识别厂商列名")
    return formats


EDC_FORMATS = _load_edc_formats()
LISTING_TEMPLATE_VERSION = str(load_edc_mappings().get("version") or "listing-1.0.0")

_COVERAGE_DOMAINS = ("subjects", "visits", "lab_tests", "adverse_events", "exposures")
_MM_FORMS = {"参与者信息": "SUBJECT", "访视日期": "VISIT", "研究药物给药": "EX", "不良事件": "AE"}


def _mm_fields(sheet_name, headers):
    form = re.sub(r"^\(\d+\)", "", sheet_name)
    kind = _MM_FORMS.get(form)
    if not kind and "Flag" in headers and {"检查项目", "结果", "单位"} <= set(headers):
        kind = "LAB"
    common = {"subject_number": "受试者" if kind != "SUBJECT" else "参与者筛选号",
              "site_number": "中心编号", "site_name": "研究中心", "subject_status": "受试者状态",
              "visit_name": "访视名称", "source_record_id": "记录号"}
    fields = {
        "VISIT": {"visit_date": "访视日期", "planned_date": "计划访视日期"},
        "LAB": {"test_name": "检查项目", "value": "结果", "unit": "单位", "visit_date": "采样日期",
                "reference_low": "下限", "reference_high": "上限", "reference_text": "参考区间",
                "cs_flag": "临床意义评价"},
        "AE": {"ae_name": "不良事件名称", "ae_onset_date": "开始日期", "ae_end_date": "结束日期",
               "action_taken": "对研究药物采取的措施", "relationship": "与研究药物的关系",
               "outcome": "转归", "is_sae": "是否为SAE？", "is_aesi": "是否为AESI？"},
        "EX": {"exposure_start_date": "开始日期", "exposure_end_date": "结束日期",
               "dose": "实际服药总粒数", "given": "是否进行研究药物给药？"},
    }.get(kind, {})
    if kind == "AE":
        grade = next((h for h in headers if h.startswith("严重程度（CTCAE")), None)
        if grade:
            fields["severity_grade"] = grade
    return kind, {key: header for key, header in {**common, **fields}.items() if header in headers} if kind else {}


def _coverage(sheet, rows, deleted, part, expected_exposures, excluded=0):
    counts = {name: len(part[name]) for name in _COVERAGE_DOMAINS}
    valid_exposures = sum(row["start_date"] is not None for row in part["exposures"])
    counts["exposures"] = valid_exposures
    return {
        "sheet": sheet, "rows": rows, "deleted": deleted, "excluded": excluded, "skipped": part["skipped_rows"],
        "counts": counts, "mapped_fields": part["mapped_fields"],
        "issues": part["errors"],
        "exposure_unconfirmed": valid_exposures < expected_exposures,
    }


class EDCParser:
    """EDC 数据列表解析器"""

    def parse_file(self, file_path: str) -> dict:
        """
        解析 EDC 文件（Excel 或 CSV）

        Returns:
            {
                "subjects": [...],
                "visits": [...],
                "lab_tests": [...],
                "adverse_events": [...],
                "efficacy": [...]
            }
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        ext = os.path.splitext(file_path)[1].lower()
        if ext in (".xlsx", ".xls"):
            return self._parse_excel(file_path)
        elif ext == ".csv":
            return self._parse_csv(file_path)
        else:
            raise ValueError(f"Unsupported file format: {ext}")

    def _parse_excel(self, file_path: str) -> dict:
        """解析 Excel 文件"""
        try:
            import openpyxl
        except ImportError:
            raise ImportError("openpyxl is required for Excel parsing")

        wb = openpyxl.load_workbook(file_path, data_only=True, read_only=True)

        merged = self._empty_result()
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows = [(i, row) for i, row in enumerate(ws.values, 1) if any(v is not None for v in row)]
            if not rows:
                continue
            headers = [str(h).strip() if h is not None else "" for h in rows[0][1]]
            kind, fields = _mm_fields(sheet_name, headers)
            data_rows = []
            deleted = 0
            excluded = 0
            for row_number, values in rows[1:]:
                row = dict(zip(reversed(headers), reversed(values)))
                if str(row.get("Flag") or "").strip().lower() == "deleted":
                    deleted += 1
                    continue
                if kind == "EX":
                    given = row.get(fields.get("given"))
                    if str(given).strip() == "否" or self._parse_float(str(row.get(fields.get("dose")))) == 0:
                        excluded += 1
                        continue
                    row["_given"] = given
                row["_physical_row"] = row_number
                data_rows.append(row)
            part = self._process_data(data_rows, headers, sheet_name, kind, fields)
            merged.setdefault("coverage", []).append(_coverage(
                sheet_name, len(rows) - 1, deleted, part, part["expected_exposures"], excluded,
            ))
            if not part.get("subjects") and not part.get("visits") and not part.get("lab_tests") \
                    and not part.get("adverse_events") and not part.get("efficacy"):
                if not (part["mapped_fields"].get("ae_name") and part["errors"]):
                    continue
            merged = self._merge_parsed(merged, part, sheet_name)

        wb.close()
        return merged

    def _merge_parsed(self, acc: dict, part: dict, sheet_name: str) -> dict:
        seen_subj = {s["subject_number"] for s in acc.get("subjects", [])}
        for s in part.get("subjects", []):
            if s["subject_number"] not in seen_subj:
                acc["subjects"].append(s)
                seen_subj.add(s["subject_number"])
        acc["visits"].extend(part.get("visits") or [])
        acc["visits"] = self._dedupe_visits(acc["visits"])
        acc["lab_tests"].extend(part.get("lab_tests") or [])
        acc["adverse_events"].extend(part.get("adverse_events") or [])
        acc["efficacy"].extend(part.get("efficacy") or [])
        acc.setdefault("medical_histories", []).extend(part.get("medical_histories") or [])
        acc.setdefault("concomitant_medications", []).extend(part.get("concomitant_medications") or [])
        acc.setdefault("exposures", []).extend(part.get("exposures") or [])
        acc["errors"] = list(acc.get("errors") or []) + [
            f"{sheet_name}: {e}" for e in (part.get("errors") or [])
        ]
        acc["skipped_rows"] = acc.get("skipped_rows", 0) + part.get("skipped_rows", 0)
        acc["format_type"] = part.get("format_type") or acc.get("format_type")
        if part.get("vendor_adapter"):
            acc["vendor_adapter"] = part.get("vendor_adapter")
            acc["virtual_notice"] = part.get("virtual_notice")
        mapped = dict(acc.get("mapped_fields") or {})
        mapped.update({f"{sheet_name}.{k}": v for k, v in (part.get("mapped_fields") or {}).items()})
        acc["mapped_fields"] = mapped
        return acc

    def _parse_csv(self, file_path: str) -> dict:
        """解析 CSV 文件"""
        data_rows = []
        headers = []

        # 尝试多种编码
        for encoding in ["utf-8-sig", "gbk", "gb2312", "latin-1"]:
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    reader = csv.DictReader(f)
                    headers = reader.fieldnames or []
                    row_number = reader.line_num + 1
                    for row in reader:
                        data_rows.append({**row, "_physical_row": row_number})
                        row_number = reader.line_num + 1
                break
            except (UnicodeDecodeError, csv.Error):
                continue

        if not data_rows:
            return self._empty_result()

        part = self._process_data(data_rows, headers, "CSV")
        part["coverage"] = [_coverage("CSV", len(data_rows), 0, part, part["expected_exposures"])]
        return part

    def _detect_format(self, headers: list[str]) -> str:
        """自动检测 EDC 厂商格式。短词（Subject）不得在 subject_number 等列名上误匹配。"""
        lowered = [h.lower().strip() for h in headers]
        if "record_type" in lowered or "记录类型" in [h.strip() for h in headers]:
            return "generic"

        for fmt_name, fmt_config in EDC_FORMATS.items():
            if fmt_name == "generic":
                continue
            hits = 0
            for indicator in fmt_config["indicators"]:
                ind = indicator.lower()
                if any(h == ind or h.replace(" ", "") == ind.replace(" ", "") for h in lowered):
                    hits += 1
            if hits >= 2:
                return fmt_name

        return "generic"

    def _map_fields(self, headers: list[str], format_type: str) -> dict[str, Optional[str]]:
        """将 EDC 字段映射到内部模型字段名"""
        fmt_config = EDC_FORMATS.get(format_type, EDC_FORMATS["generic"])
        field_mapping = fmt_config["field_mapping"]

        mapping = {}
        for internal_name, possible_names in field_mapping.items():
            for header in headers:
                header_lower = header.lower().strip()
                if header_lower in [n.lower() for n in possible_names]:
                    mapping[internal_name] = header
                    break

        return mapping

    def _process_data(self, data_rows: list[dict], headers: list[str], sheet: str = "CSV",
                      kind: str | None = None, fields: dict | None = None) -> dict:
        """处理数据行并分类到 subjects/visits/labs/aes/efficacy"""
        format_type = self._detect_format(headers)
        field_map = fields or self._map_fields(headers, format_type)
        errors: list[str] = []
        skipped = 0

        subjects: dict = {}
        visits: list = []
        lab_tests: list = []
        adverse_events: list = []
        efficacy: list = []
        medical_histories: list = []
        concomitant_meds: list = []
        exposures: list = []
        expected_exposures = 0

        for row_idx, row in enumerate(data_rows, start=2):
            row_idx = row.get("_physical_row", row_idx)
            record_type = kind or (self._get_field(row, field_map, "record_type") or "").strip().upper()
            expected_exposures += record_type in ("EX", "EXPOSURE")
            subj_num = self._get_field(row, field_map, "subject_number")
            if not subj_num:
                skipped += 1
                errors.append(f"第 {row_idx} 行缺少受试者编号，已跳过")
                continue

            raw_status = self._get_field(row, field_map, "subject_status")
            source_status = {"完成试验": "completed", "提前退出": "withdrawn", "已入组": "enrolled"}.get(raw_status)
            if subj_num not in subjects:
                subjects[subj_num] = {
                    "subject_number": subj_num,
                    "arm_group": self._get_field(row, field_map, "arm_group"),
                    "age": self._parse_int(self._get_field(row, field_map, "age")),
                    "gender": self._get_field(row, field_map, "gender"),
                    "enrollment_date": None,
                    "first_visit_date": None,
                    "last_visit_date": None,
                    "status": source_status,
                    "site_number": self._get_field(row, field_map, "site_number"),
                    "site_name": self._get_field(row, field_map, "site_name"),
                }
            else:
                for key, mapped in (
                    ("arm_group", "arm_group"),
                    ("gender", "gender"),
                    ("site_number", "site_number"),
                    ("site_name", "site_name"),
                ):
                    val = self._get_field(row, field_map, mapped)
                    if val and not subjects[subj_num].get(key):
                        subjects[subj_num][key] = val
                age = self._parse_int(self._get_field(row, field_map, "age"))
                if age is not None and subjects[subj_num].get("age") is None:
                    subjects[subj_num]["age"] = age
                if source_status is not None and subjects[subj_num]["status"] is None:
                    subjects[subj_num]["status"] = source_status

            visit_name = self._get_field(row, field_map, "visit_name")
            test_name = self._get_field(row, field_map, "test_name")
            ae_name = self._get_field(row, field_map, "ae_name")
            endpoint_name = self._get_field(row, field_map, "endpoint_name")
            value = self._parse_float(self._get_field(row, field_map, "value"))
            visit_date = self._parse_date(self._cell(row, field_map, "visit_date"))
            planned_date = self._parse_date(self._cell(row, field_map, "planned_date"))
            visit_number = self._parse_int(self._get_field(row, field_map, "visit_number"))

            want_visit = record_type in ("", "VISIT", "LAB", "EFFICACY") or bool(visit_name)
            want_lab = record_type == "LAB" or (
                record_type in ("",) and test_name and value is not None and self._is_lab_test(test_name)
            )
            want_eff = record_type == "EFFICACY" or (
                record_type in ("",) and test_name and value is not None and not self._is_lab_test(test_name)
            )
            want_ae = record_type == "AE" or (record_type in ("",) and bool(ae_name))

            if record_type == "SUBJECT":
                want_visit = want_lab = want_eff = want_ae = False
            if record_type in ("MH", "CM", "EX", "EXPOSURE"):
                want_visit = want_lab = want_eff = want_ae = False
            if kind in ("LAB", "AE"):
                want_visit = False

            cm_name = self._get_field(row, field_map, "cm_name")
            mh_name = self._get_field(row, field_map, "mh_name")
            if record_type in ("CM",) or (record_type == "" and cm_name):
                concomitant_meds.append({
                    "subject_number": subj_num,
                    "drug_name": cm_name or test_name,
                    "dose": self._get_field(row, field_map, "dose"),
                    "frequency": self._get_field(row, field_map, "frequency"),
                    "indication": self._get_field(row, field_map, "indication"),
                    "start_date": planned_date or visit_date,
                    "end_date": None,
                })
            if record_type in ("MH",) or (record_type == "" and mh_name):
                medical_histories.append({
                    "subject_number": subj_num,
                    "condition_name": mh_name or test_name,
                    "category": self._get_field(row, field_map, "mh_category") or "condition",
                    "start_date": planned_date or visit_date,
                    "ongoing": self._parse_bool(self._get_field(row, field_map, "ongoing"))
                    if self._get_field(row, field_map, "ongoing") is not None else True,
                })
            if record_type in ("EX", "EXPOSURE") or (
                record_type == "" and self._get_field(row, field_map, "dose") and not cm_name and not test_name
            ):
                start = self._parse_date(self._cell(row, field_map, "exposure_start_date"))
                if start is None or (kind == "EX" and not self._parse_bool(row["_given"])):
                    skipped += 1
                    errors.append(f"第 {row_idx} 行无法确认实际给药或开始日期")
                    if kind == "EX":
                        continue
                source = self._get_field(row, field_map, "exposure_record_id") or self._get_field(row, field_map, "source_record_id")
                exposures.append({
                    "subject_number": subj_num,
                    "source_record_id": f"{visit_name}:{source}" if kind == "EX" and source else source,
                    "drug_name": test_name or self._get_field(row, field_map, "arm_group") or "试验用药",
                    "dose": self._get_field(row, field_map, "dose"),
                    "route": self._get_field(row, field_map, "route"),
                    "start_date": start,
                    "end_date": self._parse_date(self._cell(row, field_map, "exposure_end_date")),
                    "dose_changed": self._parse_bool(self._get_field(row, field_map, "dose_changed")),
                    "change_reason": self._get_field(row, field_map, "change_reason"),
                    "drug_role": "investigational",
                })

            if want_lab and test_name and value is not None:
                source = self._get_field(row, field_map, "source_record_id")
                reference_reported = any(
                    self._cell(row, field_map, key) not in (None, "")
                    for key in ("reference_low", "reference_high", "reference_text")
                )
                raw = {field_map[key]: str(self._cell(row, field_map, key))
                       for key in ("value", "unit", "reference_low", "reference_high", "reference_text", "cs_flag")
                       if self._cell(row, field_map, key) not in (None, "")}
                lab_tests.append({
                    "subject_number": subj_num,
                    "test_name": test_name,
                    "value": value,
                    "unit": self._get_field(row, field_map, "unit"),
                    "visit_name": visit_name,
                    "visit_date": visit_date,
                    "grade": self._parse_grade(self._get_field(row, field_map, "severity_grade")),
                    "cs_flag": self._normalize_cs(self._get_field(row, field_map, "cs_flag")),
                    "abnormal_flag": self._determine_abnormal_flag(value, row, field_map),
                    "reference_low": self._parse_float(self._get_field(row, field_map, "reference_low")),
                    "reference_high": self._parse_float(self._get_field(row, field_map, "reference_high")),
                    "source_key": hashlib.sha256(json.dumps([sheet if kind else "", visit_name if kind else "", source, test_name]).encode()).hexdigest() if source else None,
                    "source": {"sheet": sheet, "row": row_idx, "record_id": source, "fields": raw,
                               "visit": visit_name, "reference_reported": reference_reported},
                })
            elif want_eff and value is not None and (endpoint_name or test_name):
                efficacy.append({
                    "subject_number": subj_num,
                    "endpoint_name": endpoint_name or test_name,
                    "value": value,
                    "unit": self._get_field(row, field_map, "unit"),
                    "visit_name": visit_name,
                    "visit_date": visit_date,
                    "endpoint_type": "primary",
                })

            if want_ae and not ae_name:
                skipped += 1
                errors.append(f"第 {row_idx} 行缺少 AE 名称，已跳过")
            elif want_ae:
                actual_onset = self._parse_date(self._cell(row, field_map, "ae_onset_date"))
                precision = (self._get_field(row, field_map, "onset_precision") or "").lower()
                if precision not in {"day", "month", "year", "unknown"}:
                    precision = "day" if actual_onset else "unknown"
                source_record_id = self._get_field(row, field_map, "source_record_id")
                adverse_events.append({
                    "subject_number": subj_num,
                    "ae_name": ae_name,
                    "meddra_pt": self._get_field(row, field_map, "meddra_pt"),
                    "meddra_soc": self._get_field(row, field_map, "meddra_soc"),
                    "severity_grade": self._parse_grade(self._get_field(row, field_map, "severity_grade")),
                    "is_sae": self._parse_bool(self._get_field(row, field_map, "is_sae")),
                    "is_aesi": False,
                    "onset_date": actual_onset,
                    "onset_precision": precision,
                    "worsened_at": self._parse_date(self._cell(row, field_map, "worsened_at")),
                    "end_date": self._parse_date(self._cell(row, field_map, "ae_end_date"))
                    or self._parse_date(self._cell(row, field_map, "end_date")),
                    "relationship": self._normalize_relationship(
                        self._get_field(row, field_map, "relationship")
                    ),
                    "action_taken": self._get_field(row, field_map, "action_taken"),
                    "outcome": self._get_field(row, field_map, "outcome"),
                    "serious_criteria": self._get_field(row, field_map, "serious_criteria"),
                    "source_record_id": f"{sheet}:{source_record_id}" if kind == "AE" and source_record_id else source_record_id,
                })

            if want_visit and visit_name:
                days_from_planned = None
                if planned_date and visit_date:
                    days_from_planned = (visit_date.date() - planned_date.date()).days
                status = "completed" if visit_date else "planned"
                visits.append({
                    "subject_number": subj_num,
                    "visit_name": visit_name,
                    "visit_date": visit_date,
                    "visit_number": visit_number,
                    "planned_date": planned_date,
                    "actual_date": visit_date,
                    "status": status,
                    "days_from_planned": days_from_planned,
                    "explicit_visit": record_type == "VISIT",
                })

        visits = self._dedupe_visits(visits)

        return {
            "subjects": list(subjects.values()),
            "visits": visits,
            "lab_tests": lab_tests,
            "adverse_events": adverse_events,
            "efficacy": efficacy,
            "medical_histories": medical_histories,
            "concomitant_medications": concomitant_meds,
            "exposures": exposures,
            "format_type": format_type,
            "mapped_fields": field_map,
            "errors": errors,
            "skipped_rows": skipped,
            "expected_exposures": expected_exposures,
            "vendor_adapter": "virtual" if (EDC_FORMATS.get(format_type) or {}).get("virtual") else None,
            "virtual_notice": (
                "【虚拟】Rave/InForm/Viedoc 全量导出格式尚未由厂商确认。"
                "当前仅按公开列名做字段映射演示，导入结果不能替代正式 EDC 接口认证。"
                if (EDC_FORMATS.get(format_type) or {}).get("virtual") else None
            ),
            "template_version": LISTING_TEMPLATE_VERSION,
        }

    def _dedupe_visits(self, visits: list[dict]) -> list[dict]:
        merged: dict = {}
        for v in visits:
            key = (v.get("subject_number"), v.get("visit_name"))
            if key not in merged:
                merged[key] = v
                continue
            cur = merged[key]
            if v["explicit_visit"] and not cur["explicit_visit"]:
                merged[key] = v
                continue
            for fld in ("planned_date", "actual_date", "visit_date", "visit_number", "days_from_planned"):
                if cur.get(fld) is None and v.get(fld) is not None:
                    cur[fld] = v[fld]
            if cur["actual_date"] is not None:
                cur["status"] = "completed"
        return list(merged.values())

    def _cell(self, row: dict, field_map: dict, field_name: Optional[str]):
        if not field_name or field_name not in field_map:
            return None
        return row.get(field_map[field_name])

    def _get_field(self, row: dict, field_map: dict, field_name: Optional[str]) -> Optional[str]:
        """从行数据中提取字段值"""
        value = self._cell(row, field_map, field_name)
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d")
        if isinstance(value, date):
            return value.isoformat()
        text = str(value).strip()
        return text or None

    def _parse_float(self, value: Optional[str]) -> Optional[float]:
        """解析浮点数值"""
        if value is None:
            return None
        try:
            return float(str(value).strip().replace(",", ""))
        except (ValueError, TypeError):
            return None

    def _parse_int(self, value: Optional[str]) -> Optional[int]:
        if value is None:
            return None
        try:
            return int(float(str(value).strip()))
        except (ValueError, TypeError):
            return None

    def _parse_bool(self, value: Optional[str]) -> bool:
        if value is None:
            return False
        return str(value).strip().lower() in {"1", "true", "yes", "y", "是", "sae"}

    def _parse_date(self, value) -> Optional[datetime]:
        """解析日期"""
        if value is None or value == "":
            return None
        if isinstance(value, datetime):
            return value
        if isinstance(value, date):
            return datetime.combine(value, datetime.min.time())
        text = str(value).strip()
        for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%d-%b-%Y", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S"]:
            try:
                return datetime.strptime(text, fmt)
            except (ValueError, TypeError):
                continue
        return None

    def _parse_grade(self, value: Optional[str]) -> Optional[int]:
        """解析等级"""
        if not value:
            return None
        try:
            g = int(str(value).strip().replace("Grade", "").replace("grade", "").strip())
            return g if 1 <= g <= 5 else None
        except (ValueError, TypeError):
            return None

    def _normalize_cs(self, value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        v = value.strip().upper()
        if v in {"CS", "有临床意义"}:
            return "CS"
        if v in {"NCS", "N", "无临床意义"}:
            return "NCS"
        return None

    def _normalize_relationship(self, value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        v = value.strip().lower()
        mapping = {
            "definite": "definite",
            "肯定相关": "definite",
            "probable": "probable",
            "很可能": "probable",
            "possible": "possible",
            "可能": "possible",
            "unlikely": "unlikely",
            "不太可能": "unlikely",
            "not_related": "not_related",
            "无关": "not_related",
            "不相关": "not_related",
        }
        return mapping.get(v)

    def _is_lab_test(self, test_name: str) -> bool:
        """判断是否为实验室检查（基于常见检查名称）"""
        lab_keywords = [
            "alt", "ast", "creat", "bilirubin", "hemoglobin", "hb", "hgb",
            "white blood", "wbc", "neutrophil", "platelet", "plt", "alk phos", "alp",
            "potassium", "sodium", "chloride", "glucose", "albumin", "protein",
            "bun", "uric acid", "calcium", "magnesium", "phosphate",
            "inr", "pt", "aptt", "crp", "esr", "ldh", "ck", "ck-mb",
            "troponin", "bnp", "hba1c",
            "谷丙", "谷草", "肌酐", "白细胞", "血红蛋白", "血小板", "胆红素", "中性粒",
        ]
        test_lower = test_name.lower()
        return any(kw in test_lower for kw in lab_keywords)

    def _determine_abnormal_flag(self, value: float, row: dict, field_map: dict) -> Optional[str]:
        """判断异常标记"""
        return None

    def _empty_result(self) -> dict:
        """返回空结果"""
        return {
            "subjects": [],
            "visits": [],
            "lab_tests": [],
            "adverse_events": [],
            "efficacy": [],
            "medical_histories": [],
            "concomitant_medications": [],
            "exposures": [],
            "format_type": "generic",
            "mapped_fields": {},
            "errors": [],
            "skipped_rows": 0,
            "vendor_adapter": None,
            "virtual_notice": None,
            "template_version": LISTING_TEMPLATE_VERSION,
        }


def build_listing_xlsx_bytes() -> bytes:
    """多 sheet 模板：每张表独立表头，贴近分域导出，不是 Rave/InForm 认证格式。"""
    import openpyxl

    headers = _LISTING_COLUMNS
    sheets = {
        "SUBJECT": [["SUBJECT", "001-099", "产品A 300mg Q4W", 42, "F", "01"]],
        "VISIT": [["VISIT", "001-099", "", "", "", "01", "第4周", 3, "2025-07-01", "2025-07-12"]],
        "LAB": [["LAB", "001-099", "", "", "", "01", "第4周", "", "2025-07-01", "2025-07-12", "ALT", 55, "U/L", "NCS"]],
        "AE": [[_AE_EXAMPLE.get(key) for key in headers]],
        "EFFICACY": [["EFFICACY", "001-099", "", "", "", "01", "第4周", "", "", "2025-07-12", "PASI评分", 12, "分", "", "", "", "", "", "", "", "PASI评分"]],
        "MH": [["MH", "001-099", "", "", "", "01", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "高血压", "condition", "", "", "", "", "true"]],
        "CM": [["CM", "001-099", "", "", "", "01", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "叶酸", "", "", "10mg", "", "qd", "补充"]],
        "EX": [[_EXPOSURE_EXAMPLE.get(key) for key in headers]],
    }
    wb = openpyxl.Workbook()
    first = True
    for name, rows in sheets.items():
        ws = wb.active if first else wb.create_sheet(name)
        if first:
            ws.title = name
            first = False
        ws.append(headers)
        for row in rows:
            padded = list(row) + [""] * max(0, len(headers) - len(row))
            ws.append(padded[: len(headers)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


edc_parser = EDCParser()
