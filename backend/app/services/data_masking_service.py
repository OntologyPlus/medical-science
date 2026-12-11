"""
Data Masking Service — 个人信息保护合规。

提供受试者敏感字段脱敏功能：
- 姓名：张三 → 张**
- 身份证号：110101199001011234 → 1101****1234
- 手机号：13812345678 → 138****5678
- 邮箱：user@example.com → u***@example.com
- 地址：北京市朝阳区 → 北京市***
"""
from __future__ import annotations

import logging
import re
from typing import Any, Optional

logger = logging.getLogger(__name__)


def _mask_name(name: str) -> str:
    if not name or len(name) < 2:
        return "***"
    return name[0] + "*" * (len(name) - 1)


def _mask_id_number(id_num: str) -> str:
    cleaned = re.sub(r'[^0-9Xx]', '', id_num)
    if len(cleaned) < 8:
        return "***"
    return cleaned[:4] + "****" + cleaned[-4:]


def _mask_phone(phone: str) -> str:
    digits = re.sub(r'[^0-9]', '', phone)
    if len(digits) < 7:
        return "***"
    return digits[:3] + "****" + digits[-4:]


def _mask_email(email: str) -> str:
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    if len(local) <= 1:
        return "*" + "@" + domain
    return local[0] + "***" + "@" + domain


def _mask_address(address: str) -> str:
    if not address or len(address) < 3:
        return "***"
    return address[:3] + "***"


class DataMaskingService:
    """数据脱敏服务"""

    MASKING_RULES = {
        "subject_name": {
            "patterns": ["subject_name", "name", "patient_name", "姓名"],
            "mask": _mask_name,
        },
        "id_number": {
            "patterns": ["id_number", "id_card", "identity", "身份证"],
            "mask": _mask_id_number,
        },
        "phone": {
            "patterns": ["phone", "mobile", "telephone", "电话", "手机"],
            "mask": _mask_phone,
        },
        "email": {
            "patterns": ["email", "邮箱"],
            "mask": _mask_email,
        },
        "address": {
            "patterns": ["address", "地址"],
            "mask": _mask_address,
        },
    }

    def mask_field(self, field_name: str, value: Any) -> Any:
        if value is None:
            return None

        str_value = str(value)
        lower_name = field_name.lower()

        for rule_name, rule in self.MASKING_RULES.items():
            for pattern in rule["patterns"]:
                if pattern in lower_name:
                    return rule["mask"](str_value)

        return value

    def mask_dict(self, data: dict, extra_sensitive_fields: Optional[list[str]] = None) -> dict:
        if not data:
            return data

        masked = {}
        sensitive_fields = set()
        for rule in self.MASKING_RULES.values():
            sensitive_fields.update(rule["patterns"])

        if extra_sensitive_fields:
            sensitive_fields.update(f.lower() for f in extra_sensitive_fields)

        for key, value in data.items():
            lower_key = key.lower()
            is_sensitive = any(p in lower_key for p in sensitive_fields)

            if is_sensitive and value is not None:
                masked[key] = self.mask_field(key, value)
            elif isinstance(value, dict):
                masked[key] = self.mask_dict(value, extra_sensitive_fields)
            elif isinstance(value, list):
                masked[key] = [
                    self.mask_dict(item, extra_sensitive_fields) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                masked[key] = value

        return masked

    def mask_subject_data(self, subject: dict) -> dict:
        return self.mask_dict(subject, extra_sensitive_fields=[
            "initials", "date_of_birth", "dob",
        ])


data_masking_service = DataMaskingService()
