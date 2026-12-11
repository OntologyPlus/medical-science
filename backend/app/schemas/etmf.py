from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


# ── TMF 参考模型 ──────────────────────────────────────────

class TMFArtifactDefResponse(BaseModel):
    id: int
    section_id: int
    artifact_code: str
    artifact_name: str
    artifact_order: int
    is_mandatory: bool
    description: Optional[str] = None
    filing_timing: Optional[str] = None

    class Config:
        from_attributes = True


class TMFSectionResponse(BaseModel):
    id: int
    zone_id: int
    section_code: str
    section_name: str
    section_order: int
    description: Optional[str] = None
    artifacts: Optional[List[TMFArtifactDefResponse]] = None

    class Config:
        from_attributes = True


class TMFZoneResponse(BaseModel):
    id: int
    zone_code: str
    zone_name: str
    zone_order: int
    description: Optional[str] = None
    sections: Optional[List[TMFSectionResponse]] = None

    class Config:
        from_attributes = True


# ── TMF 文档实例 ──────────────────────────────────────────

class TMFDocumentCreate(BaseModel):
    artifact_def_id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=500)
    document_number: Optional[str] = None
    file_path: Optional[str] = None
    file_name: Optional[str] = None
    file_size: Optional[int] = None
    status: Optional[str] = "draft"
    version: Optional[str] = "1.0"
    document_date: Optional[datetime] = None
    has_watermark: Optional[bool] = False
    notes: Optional[str] = None


class TMFDocumentUpdate(BaseModel):
    title: Optional[str] = None
    document_number: Optional[str] = None
    file_path: Optional[str] = None
    file_name: Optional[str] = None
    file_size: Optional[int] = None
    status: Optional[str] = None
    version: Optional[str] = None
    reviewed_by: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    document_date: Optional[datetime] = None
    has_watermark: Optional[bool] = None
    qc_status: Optional[str] = None
    qc_reviewer: Optional[int] = None
    qc_review_date: Optional[datetime] = None
    qc_findings: Optional[str] = None
    notes: Optional[str] = None


class TMFDocumentResponse(BaseModel):
    id: int
    study_id: int
    artifact_def_id: Optional[int] = None
    title: str
    document_number: Optional[str] = None
    file_path: Optional[str] = None
    file_name: Optional[str] = None
    file_size: Optional[int] = None
    status: Optional[str] = None
    version: Optional[str] = None
    uploaded_by: Optional[int] = None
    reviewed_by: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    document_date: Optional[datetime] = None
    has_watermark: Optional[bool] = None
    qc_status: Optional[str] = None
    qc_reviewer: Optional[int] = None
    qc_review_date: Optional[datetime] = None
    qc_findings: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── 完整性检查 ──────────────────────────────────────────

class TMFCompletenessCheckResponse(BaseModel):
    id: int
    study_id: int
    check_date: datetime
    total_artifacts: int
    filed_count: int
    missing_count: int
    draft_count: int
    under_review_count: int
    completeness_percent: Optional[float] = None
    missing_artifacts: Optional[Any] = None
    findings: Optional[str] = None
    checked_by: Optional[int] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TMFCompletenessDashboard(BaseModel):
    total: int = 0
    filed: int = 0
    missing: int = 0
    draft: int = 0
    percent: float = 0.0
    by_zone: dict = {}
