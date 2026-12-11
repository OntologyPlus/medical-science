from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum
from app.schemas.document import DocumentResponse


class MemberRoleEnum(str, Enum):
    owner = "owner"
    member = "member"
    readonly = "readonly"


class NotebookCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    disease_area: Optional[str] = None


class NotebookUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    disease_area: Optional[str] = None


class NotebookMemberAdd(BaseModel):
    user_id: int
    role: MemberRoleEnum = MemberRoleEnum.readonly


class NotebookResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    disease_area: Optional[str]
    created_by: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class NotebookMemberResponse(BaseModel):
    id: int
    notebook_id: int
    user_id: int
    role: MemberRoleEnum
    joined_at: datetime

    class Config:
        from_attributes = True


class NotebookDetailResponse(NotebookResponse):
    members: list[NotebookMemberResponse] = []
    documents: list[DocumentResponse] = []
