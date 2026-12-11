from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class PICOSchema(BaseModel):
    population: Optional[str] = None
    intervention: Optional[str] = None
    comparison: Optional[str] = None
    outcome: Optional[str] = None
    study_design: Optional[str] = None


class LiteratureCreate(BaseModel):
    title: str
    authors: Optional[list[str]] = None
    journal: Optional[str] = None
    publication_year: Optional[int] = None
    doi: Optional[str] = None
    pmid: Optional[str] = None
    disease_area: Optional[str] = None
    abstract: Optional[str] = None


class LiteratureResponse(BaseModel):
    id: int
    notebook_id: int
    title: str
    authors: Optional[list[str]] = None
    journal: Optional[str] = None
    publication_year: Optional[int] = None
    doi: Optional[str] = None
    pmid: Optional[str] = None
    disease_area: Optional[str] = None
    abstract: Optional[str] = None
    pico: Optional[PICOSchema] = None
    file_path: Optional[str] = None
    file_type: Optional[str] = None
    page_count: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class LiteratureAnnotationCreate(BaseModel):
    page_number: Optional[int] = None
    highlighted_text: Optional[str] = None
    note: Optional[str] = None
    color: Optional[str] = "yellow"


class LiteratureAnnotationResponse(BaseModel):
    id: int
    literature_id: int
    user_id: int
    page_number: Optional[int] = None
    highlighted_text: Optional[str] = None
    note: Optional[str] = None
    color: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class LiteratureSearchResult(BaseModel):
    literature: LiteratureResponse
    relevance_score: float
    matched_text: Optional[str] = None
