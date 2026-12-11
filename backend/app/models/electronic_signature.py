"""
Electronic Signature Model — 21 CFR Part 11 Compliance.

Key requirements:
- Signature is bound to a specific document version
- Signature timestamp has legal effect
- Signature history is immutable (cannot be deleted)
- Reason for signing is mandatory
- Each signature is linked to an authenticated user
"""
from __future__ import annotations

import enum
from sqlalchemy import Column, BigInteger, String, DateTime, Boolean, Enum as SAEnum, Text, ForeignKey, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class SignatureType(str, enum.Enum):
    author = "author"
    reviewer = "reviewer"
    approver = "approver"


class SignatureStatus(str, enum.Enum):
    pending = "pending"
    signed = "signed"
    rejected = "rejected"
    withdrawn = "withdrawn"


class ElectronicSignature(Base):
    """
    电子签名记录表。

    符合 21 CFR Part 11 要求：
    - 签名与文档版本绑定（document_type + document_id + version_id）
    - 签名时间戳具有法律效力
    - 签名历史不可删除（无 delete 接口）
    - 签名原因必填
    - 每次签名关联已认证用户
    """
    __tablename__ = "electronic_signatures"
    __table_args__ = (
        Index("idx_esig_document", "document_type", "document_id", "version_id"),
        Index("idx_esig_user", "user_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    document_type = Column(String(50), nullable=False)
    document_id = Column(BigInteger, nullable=False)
    version_id = Column(BigInteger, nullable=True)
    user_id = Column(BigInteger, nullable=False)
    username = Column(String(100), nullable=False)
    signature_type = Column(SAEnum(SignatureType), nullable=False)
    status = Column(SAEnum(SignatureStatus), default=SignatureStatus.pending, nullable=False)
    reason = Column(Text, nullable=False)
    meaning = Column(String(255), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    signed_at = Column(DateTime, nullable=True)
    document_hash = Column(String(64), nullable=True)
    hash_scheme = Column(String(32), nullable=False, default="content-v1", server_default="legacy-id-v0")
    signature_hash = Column(String(64), nullable=True)
    locked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<ElectronicSignature(id={self.id}, doc={self.document_type}:{self.document_id}, user={self.username}, type={self.signature_type}, status={self.status})>"


class DocumentReviewStatus(str, enum.Enum):
    draft = "draft"
    under_review = "under_review"
    reviewed = "reviewed"
    approved = "approved"
    rejected = "rejected"
    superseded = "superseded"
