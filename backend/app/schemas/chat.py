from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class MessageRoleEnum(str, Enum):
    user = "user"
    assistant = "assistant"


class ChatMessageSource(BaseModel):
    chunk_id: Optional[int] = None
    chunk_index: Optional[int] = None
    document_id: Optional[int] = None
    document_name: Optional[str] = None
    filename: Optional[str] = None
    page: Optional[int] = None
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    text: Optional[str] = None
    content: Optional[str] = None


class ChatMessageCreate(BaseModel):
    content: str = Field(..., min_length=1)


class ChatMessageResponse(BaseModel):
    id: int
    session_id: int
    role: MessageRoleEnum
    content: str
    sources: Optional[list[ChatMessageSource]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ChatSessionCreate(BaseModel):
    title: Optional[str] = None


class ChatSessionResponse(BaseModel):
    id: int
    notebook_id: int
    title: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class ChatSessionDetailResponse(ChatSessionResponse):
    messages: list[ChatMessageResponse] = []
