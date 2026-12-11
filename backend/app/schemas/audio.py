from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class AudioGenerateRequest(BaseModel):
    notebook_id: int
    document_id: Optional[int] = None
    voice: Optional[str] = None


class AudioResponse(BaseModel):
    audio_url: str
    duration: str
    text_summary: str
    created_at: str
