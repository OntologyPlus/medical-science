from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class AnnotationCreate(BaseModel):
    page_number: Optional[int] = None
    highlighted_text: Optional[str] = None
    note: str = Field(..., min_length=1)


class AnnotationResponse(BaseModel):
    id: int
    document_id: int
    user_id: int
    page_number: Optional[int]
    highlighted_text: Optional[str]
    note: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
