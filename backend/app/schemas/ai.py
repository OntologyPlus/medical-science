from pydantic import BaseModel, Field
from typing import Optional


class SummaryResponse(BaseModel):
    summary: str
    key_findings: Optional[list[str]] = None


class TimelineEvent(BaseModel):
    date: str
    title: str
    description: str
    event_type: str  # "milestone" | "regulatory" | "safety"


class TimelineResponse(BaseModel):
    events: list[TimelineEvent]


class AudioOverviewResponse(BaseModel):
    id: int
    title: str
    audio_url: str
    duration_seconds: Optional[int] = None
    created_at: str


class KeyFindingsResponse(BaseModel):
    findings: list[str]
