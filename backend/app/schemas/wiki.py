from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class WikiPageCreate(BaseModel):
    title: str
    content: Optional[str] = None
    page_type: Optional[str] = "topic"  # entity/concept/topic/comparison
    tags: Optional[list[str]] = None
    source_document_ids: Optional[list[int]] = None


class WikiPageUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    page_type: Optional[str] = None
    tags: Optional[list[str]] = None
    source_document_ids: Optional[list[int]] = None


class WikiPageResponse(BaseModel):
    id: int
    notebook_id: int
    title: str
    slug: str
    content: Optional[str] = None
    page_type: str
    source_document_ids: Optional[list[int]] = None
    tags: Optional[list[str]] = None
    version: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class WikiSearchResult(BaseModel):
    page: WikiPageResponse
    relevance_score: float
    matched_section: Optional[str] = None


class WikiLintResult(BaseModel):
    total_pages: int
    issues: list[dict]  # [{"type": "orphan/conflict/outdated", "page_id": x, "description": "..."}]
    suggestions: list[str]
