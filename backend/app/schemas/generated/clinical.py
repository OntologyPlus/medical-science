"""由 backend/schemas/linkml/*.yaml 派生的校验模型。修改字段请先改 YAML 再同步本文件。"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import ClassVar, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.clinical_dictionary.validator import (
    VALIDATOR_VERSION,
    listing_template_version,
    validate_instance,
)


class NullValue(str, Enum):
    not_applicable = "Not Applicable"
    not_collected = "Not Collected"
    not_provided = "Not Provided"
    missing = "Missing"
    restricted_access = "Restricted Access"


class AEGradeValue(str, Enum):
    g1 = "1"
    g2 = "2"
    g3 = "3"
    g4 = "4"
    g5 = "5"


class AERelationshipValue(str, Enum):
    definite = "definite"
    probable = "probable"
    possible = "possible"
    unlikely = "unlikely"
    not_related = "not_related"


class AEOutcomeValue(str, Enum):
    recovered = "recovered"
    recovering = "recovering"
    not_recovered = "not_recovered"
    fatal = "fatal"
    unknown = "unknown"


class ProvenanceStamp(BaseModel):
    schema_id: str
    schema_version: str
    validator_version: str = VALIDATOR_VERSION
    template_version: str = Field(default_factory=listing_template_version)


class _SchemaValidated(BaseModel):
    model_config = ConfigDict(extra="allow")

    schema_version: Optional[str] = None
    validator_version: Optional[str] = None
    template_version: Optional[str] = None

    @model_validator(mode="after")
    def _run_linkml_validator(self):
        class_name = getattr(type(self), "_linkml_class", None)
        if not class_name:
            return self
        report = validate_instance(self.model_dump(), class_name)
        errors = [i.message for i in report.issues if i.severity == "error"]
        if errors:
            raise ValueError("; ".join(errors))
        return self


class AdverseEventRecord(_SchemaValidated):
    _linkml_class: ClassVar[str] = "AdverseEvent"

    subject_number: str = Field(..., min_length=1, max_length=50)
    ae_name: str = Field(..., min_length=1, max_length=500)
    meddra_pt: Optional[str] = None
    meddra_soc: Optional[str] = None
    meddra_pt_code: Optional[str] = None
    onset_date: Optional[Union[datetime, NullValue, str]] = None
    onset_precision: str = Field(default="day", pattern="^(day|month|year|unknown)$")
    worsened_at: Optional[Union[datetime, NullValue, str]] = None
    end_date: Optional[Union[datetime, NullValue, str]] = None
    severity_grade: Optional[Union[AEGradeValue, NullValue, str, int]] = None
    is_sae: bool = False
    relationship: Optional[Union[AERelationshipValue, NullValue, str]] = None
    outcome: Optional[Union[AEOutcomeValue, NullValue, str]] = None
    action_taken: Optional[str] = None

    @field_validator("meddra_pt_code")
    @classmethod
    def _pt_code_shape(cls, value: Optional[str]) -> Optional[str]:
        if value is None or value in {n.value for n in NullValue}:
            return value
        text = str(value).strip()
        if text and not text.isdigit():
            raise ValueError("meddra_pt_code 必须为数字编码或受控缺失值")
        return text or None


class LaboratoryResultRecord(_SchemaValidated):
    _linkml_class: ClassVar[str] = "LaboratoryResult"

    subject_number: str = Field(..., min_length=1, max_length=50)
    test_name: str = Field(..., min_length=1, max_length=200)
    test_code: Optional[str] = None
    value: Optional[Union[float, NullValue, str]] = None
    unit: Optional[str] = None
    reference_low: Optional[float] = None
    reference_high: Optional[float] = None
    visit_name: Optional[str] = None
    cs_flag: Optional[str] = None
    grade: Optional[Union[AEGradeValue, NullValue, str, int]] = None
