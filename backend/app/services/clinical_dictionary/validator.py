"""从编译后的 LinkML schema 做字段级校验（required / recommended / 枚举 / 范围 / 缺失语义）。"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from typing import Any, Iterable

from app.services.clinical_dictionary.compiler import (
    VALIDATOR_VERSION,
    compile_all,
    get_compiled_class,
    load_edc_mappings,
)

PRIMITIVE_RANGES = {"string", "integer", "float", "double", "boolean", "date", "datetime", "uri"}
NULL_VALUE_ALIASES = {
    "not applicable": "Not Applicable",
    "na": "Not Applicable",
    "n/a": "Not Applicable",
    "不适用": "Not Applicable",
    "not collected": "Not Collected",
    "nc": "Not Collected",
    "未采集": "Not Collected",
    "not provided": "Not Provided",
    "np": "Not Provided",
    "未提供": "Not Provided",
    "missing": "Missing",
    "缺失": "Missing",
    "restricted access": "Restricted Access",
    "受限访问": "Restricted Access",
    "盲态": "Restricted Access",
}


@dataclass
class ValidationIssue:
    severity: str  # error | warning
    field: str
    message: str
    code: str
    value: Any = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ValidationReport:
    class_name: str
    valid: bool
    issues: list[ValidationIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "class_name": self.class_name,
            "valid": self.valid,
            "issues": [i.to_dict() for i in self.issues],
        }


def _null_menu_values(compiled: dict[str, Any]) -> set[str]:
    enum = (compiled.get("enums") or {}).get("NullValueMenu") or {}
    return {str(v["value"]) for v in enum.get("values") or []}


def normalize_null_value(value: Any, null_values: set[str]) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text in null_values:
        return text
    return NULL_VALUE_ALIASES.get(text.lower())


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _coerce_type(value: Any, range_name: str) -> tuple[bool, Any]:
    if range_name in {"string", "uri"}:
        return True, str(value).strip()
    if range_name == "integer":
        try:
            if isinstance(value, bool):
                return False, value
            return True, int(value)
        except (TypeError, ValueError):
            return False, value
    if range_name in {"float", "double"}:
        try:
            if isinstance(value, bool):
                return False, value
            return True, float(str(value).replace(",", ""))
        except (TypeError, ValueError):
            return False, value
    if range_name == "boolean":
        if isinstance(value, bool):
            return True, value
        text = str(value).strip().lower()
        if text in {"1", "true", "yes", "y", "是"}:
            return True, True
        if text in {"0", "false", "no", "n", "否"}:
            return True, False
        return False, value
    if range_name in {"date", "datetime"}:
        if isinstance(value, datetime):
            return True, value
        if isinstance(value, date):
            return True, datetime.combine(value, datetime.min.time())
        text = str(value).strip()
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%b-%Y", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S"):
            try:
                return True, datetime.strptime(text, fmt)
            except ValueError:
                continue
        return False, value
    return True, value


def _enum_member_set(compiled: dict[str, Any], enum_name: str) -> set[str]:
    enum = (compiled.get("enums") or {}).get(enum_name) or {}
    return {str(v["value"]) for v in enum.get("values") or []}


def _slot_ranges(slot: dict[str, Any]) -> list[str]:
    ranges: list[str] = []
    if slot.get("range"):
        ranges.append(str(slot["range"]))
    for item in slot.get("any_of") or []:
        if isinstance(item, dict) and item.get("range"):
            ranges.append(str(item["range"]))
    return ranges or ["string"]


def validate_instance(instance: dict[str, Any], class_name: str) -> ValidationReport:
    compiled = compile_all()
    class_spec = (compiled.get("classes") or {}).get(class_name)
    if not class_spec:
        return ValidationReport(
            class_name=class_name,
            valid=False,
            issues=[ValidationIssue("error", "", f"未知校验类 {class_name}", "unknown_class")],
        )

    issues: list[ValidationIssue] = []
    null_values = _null_menu_values(compiled)
    attributes: dict[str, Any] = class_spec.get("attributes") or {}

    for field_name, slot in attributes.items():
        raw = instance.get(field_name)
        empty = _is_empty(raw)
        ranges = _slot_ranges(slot)
        allows_null_menu = "NullValueMenu" in ranges
        normalized_null = None if empty else normalize_null_value(raw, null_values)

        if empty:
            if slot.get("required"):
                issues.append(ValidationIssue(
                    "error", field_name, f"{field_name} 为必填项", "required", raw,
                ))
            elif slot.get("recommended"):
                issues.append(ValidationIssue(
                    "warning", field_name,
                    f"{field_name} 为推荐项但未填；若缺失请使用受控缺失值",
                    "recommended", raw,
                ))
            continue

        if normalized_null:
            if not allows_null_menu and "NullValueMenu" not in ranges:
                issues.append(ValidationIssue(
                    "error", field_name,
                    f"{field_name} 不允许受控缺失值 {normalized_null}",
                    "null_not_allowed", raw,
                ))
            instance[field_name] = normalized_null
            continue

        typed_ok = False
        last_error = "取值不符合约束"
        for range_name in ranges:
            if range_name == "NullValueMenu":
                continue
            if range_name in compiled.get("enums", {}):
                members = _enum_member_set(compiled, range_name)
                text = str(raw).strip()
                # AEGrade stored as 1 / "1" / Grade 2
                grade = text.replace("Grade", "").replace("grade", "").strip()
                if text in members or grade in members:
                    instance[field_name] = grade if grade in members else text
                    typed_ok = True
                    break
                last_error = f"{field_name} 必须为 {range_name} 之一: {', '.join(sorted(members))}"
                continue
            ok, coerced = _coerce_type(raw, range_name)
            if not ok:
                last_error = f"{field_name} 无法解析为 {range_name}"
                continue
            if range_name == "string" and slot.get("pattern"):
                if not re.fullmatch(str(slot["pattern"]), str(coerced)):
                    last_error = f"{field_name} 不符合格式 {slot['pattern']}"
                    continue
            if range_name in {"integer", "float", "double"}:
                minimum = slot.get("minimum_value")
                maximum = slot.get("maximum_value")
                try:
                    minimum = float(minimum) if minimum is not None else None
                    maximum = float(maximum) if maximum is not None else None
                except (TypeError, ValueError):
                    minimum = maximum = None
                if minimum is not None and coerced < minimum:
                    last_error = f"{field_name} 小于最小值 {minimum}"
                    continue
                if maximum is not None and coerced > maximum:
                    last_error = f"{field_name} 大于最大值 {maximum}"
                    continue
            if range_name in {"date", "datetime"} and field_name in {"onset_date", "end_date"}:
                if isinstance(coerced, datetime) and coerced.date() > date.today():
                    last_error = f"{field_name} 不能晚于今天"
                    continue
            instance[field_name] = coerced
            typed_ok = True
            break

        if not typed_ok:
            issues.append(ValidationIssue("error", field_name, last_error, "invalid_value", raw))

    onset = instance.get("onset_date")
    end = instance.get("end_date")
    if isinstance(onset, datetime) and isinstance(end, datetime) and end < onset:
        issues.append(ValidationIssue(
            "error", "end_date", "结束日期不能早于发生日期", "date_order", end,
        ))

    errors = [i for i in issues if i.severity == "error"]
    return ValidationReport(class_name=class_name, valid=not errors, issues=issues)


def validate_records(records: Iterable[dict[str, Any]], class_name: str) -> list[ValidationReport]:
    return [validate_instance(dict(row), class_name) for row in records]


def listing_template_version() -> str:
    mappings = load_edc_mappings()
    return str(mappings.get("version") or "listing-1.0.0")


def stamp_provenance(row: dict[str, Any], class_name: str) -> dict[str, Any]:
    spec = get_compiled_class(class_name)
    row["schema_version"] = spec.get("schema_version")
    row["validator_version"] = VALIDATOR_VERSION
    row["template_version"] = listing_template_version()
    return row


def issues_as_strings(report: ValidationReport, row_label: str) -> list[str]:
    lines = []
    for issue in report.issues:
        prefix = "错误" if issue.severity == "error" else "警告"
        lines.append(f"{row_label} [{prefix}] {issue.message}")
    return lines
