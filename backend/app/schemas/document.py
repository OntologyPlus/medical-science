from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class SourceTypeEnum(str, Enum):
    internal = "internal"
    external = "external"


class DocumentResponse(BaseModel):
    id: int
    notebook_id: int
    filename: str
    file_type: Optional[str]
    source_type: SourceTypeEnum
    doc_category: Optional[str]
    page_count: int
    summary: Optional[str]
    citation_count: int
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentUploadResponse(BaseModel):
    document_id: int
    filename: str
    status: str  # "processing" | "completed" | "failed"
    message: Optional[str] = None


class DocumentChunkResponse(BaseModel):
    chunk_index: int
    page_number: Optional[int]
    section_title: Optional[str]
    content: str
