from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

DecisionCategory = Literal[
    "protocol_deviation",
    "signal_confirmation",
    "medical_review",
    "ib_consistency",
    "other",
]
LinkType = Literal["CAUSED", "INFLUENCED", "PRECEDENT_FOR"]
ConflictStrategy = Literal["credibility_weighted", "most_recent"]
TemporalDomain = Literal["meddra_version", "protocol_version", "lab_reference"]


class DecisionCreate(BaseModel):
    category: str = Field(..., min_length=1, max_length=64)
    scenario: str = Field(..., min_length=1)
    reasoning: Optional[str] = None
    outcome: str = Field(..., min_length=1, max_length=200)
    confidence: Optional[float] = Field(None, ge=0, le=1)
    study_id: Optional[int] = None
    subject_id: Optional[int] = None
    target_type: Optional[str] = None
    target_id: Optional[int] = None
    target_ref: Optional[str] = None
    extra: Optional[dict[str, Any]] = None


class DecisionLinkCreate(BaseModel):
    from_decision_id: int
    to_decision_id: int
    relationship_type: LinkType = "INFLUENCED"


class SourceRegister(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    credibility_score: float = Field(..., ge=0, le=1)
    display_name: Optional[str] = None


class ConflictResolve(BaseModel):
    strategy: ConflictStrategy = "credibility_weighted"
    resolved_value: Optional[str] = None


class TemporalFactCreate(BaseModel):
    domain: TemporalDomain
    fact_key: str = Field(..., min_length=1, max_length=200)
    value: Any
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    notes: Optional[str] = None
