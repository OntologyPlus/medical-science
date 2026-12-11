from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class OnboardingQuestion(BaseModel):
    question: str
    category: str  # "general" | "disease" | "document"
    hint: Optional[str] = None


class OnboardingQuestionsResponse(BaseModel):
    questions: list[OnboardingQuestion]


class HandoverResponse(BaseModel):
    id: int
    notebook_id: int
    file_path: Optional[str]
    status: str  # "completed" | "processing" | "failed"
    created_at: str


# --- New schemas for 2.4.3 ---

class RiskFactor(BaseModel):
    name: str
    severity: str  # "high" | "medium" | "low"
    description: str


class RiskAssessmentResponse(BaseModel):
    level: str  # "high" | "medium" | "low"
    factors: list[RiskFactor]


class OnboardingPathItem(BaseModel):
    order: int
    document_id: int
    filename: str
    reason: str


class OnboardingPathResponse(BaseModel):
    path: list[OnboardingPathItem]


class HandoverPackageResponse(BaseModel):
    id: int
    notebook_id: int
    title: str
    status: str
    summary: Optional[str] = None
    risk_level: Optional[str] = None
    risk_assessment: Optional[dict] = None
    onboarding_path: Optional[list[dict]] = None
    zip_file_path: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class HandoverPackageListResponse(BaseModel):
    items: list[HandoverPackageResponse]
    total: int
