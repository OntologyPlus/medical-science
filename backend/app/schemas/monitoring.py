from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime


class StudyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=500)
    disease_area: Optional[str] = None
    phase: Optional[str] = None
    design: Optional[str] = None
    blind_status: Optional[str] = None


class StudyResponse(BaseModel):
    id: int
    name: str
    disease_area: Optional[str]
    protocol_id: Optional[str]
    phase: Optional[str]
    design: Optional[str]
    blind_status: Optional[str]
    status: str
    subjects_count: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class EfficacyResponse(BaseModel):
    subject_id: int
    endpoint_name: str
    visit_name: Optional[str] = None
    visit: Optional[str] = None
    value: Optional[float] = None
    unit: Optional[str] = None
    visit_order: Optional[int] = None

    class Config:
        from_attributes = True


class SafetySummary(BaseModel):
    study_id: Optional[int] = None
    total_subjects: int = 0
    exposed_subjects: Optional[int] = None
    unknown_exposure_subjects: Optional[int] = None
    unknown_teae_events: Optional[int] = None
    teae_count: Optional[int] = None
    teae_rate: Optional[float] = None
    trae_count: Optional[int] = None
    trae_rate: Optional[float] = None
    sae_count: Optional[int] = None
    sae_rate: Optional[float] = None
    aesi_count: Optional[int] = None
    grade3plus_count: Optional[int] = None
    grade3plus_rate: Optional[float] = None
    grade_distribution: dict = {}
    grade_basis: Optional[str] = None
    soc_distribution: list = []
    pt_top20: list = []
    soc_pt_table: list = []
    by_arm_group: list = []
    denominator_note: Optional[str] = None
    rule_version: Optional[str] = None
    analysis_status: Optional[str] = None
    data_cutoff: Optional[str] = None
    snapshot_hash: Optional[str] = None
    group_visibility: Optional[str] = None
    blinded: Optional[bool] = None
    visibility_note: Optional[str] = None
    empty_reason: Optional[str] = None
    import_batch_id: Optional[int] = None
    import_batch_label: Optional[str] = None

    class Config:
        extra = "allow"


class SiteSafetyData(BaseModel):
    site_id: str
    site_name: str
    patient_count: int
    teae_rate: Optional[float] = None
    sae_rate: Optional[float] = None
    teae_ci_low: Optional[float] = None
    teae_ci_high: Optional[float] = None
    sae_ci_low: Optional[float] = None
    sae_ci_high: Optional[float] = None


class AeReviewCreate(BaseModel):
    conclusion: Optional[str] = None
    status: str = "reviewed"


class AeQueryCreate(BaseModel):
    wording: Optional[str] = None
    external_query_number: Optional[str] = None
    title: Optional[str] = None
