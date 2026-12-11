from sqlalchemy import Column, BigInteger, String, Text, Integer, DateTime, Enum as SAEnum, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.database import Base


class DocumentStatus(str, enum.Enum):
    draft = "draft"
    review = "review"
    final = "final"


class TFLType(str, enum.Enum):
    table = "table"
    figure = "figure"
    listing = "listing"


class DocumentType(str, enum.Enum):
    protocol = "protocol"
    csr = "csr"
    m25 = "m2.5"
    m273 = "m2.7.3"
    m274 = "m2.7.4"


class ReviewStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class Protocol(Base):
    __tablename__ = "protocols"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    synopsis = Column(Text, nullable=True)
    status = Column(SAEnum(DocumentStatus), default=DocumentStatus.draft, nullable=False)
    version = Column(Integer, default=1, nullable=True)
    generated_at = Column(DateTime, server_default=func.now())


class CSR(Base):
    __tablename__ = "csrs"
    __table_args__ = (
        Index("idx_csr_notebook_id_status", "notebook_id", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    study_id = Column(BigInteger, nullable=True, index=True)
    status = Column(SAEnum(DocumentStatus), default=DocumentStatus.draft, nullable=False)
    version = Column(Integer, default=1, nullable=True)
    generated_at = Column(DateTime, server_default=func.now())


class TFLDocument(Base):
    __tablename__ = "tfl_documents"
    __table_args__ = (
        Index("idx_tfl_document_notebook_id_tfl_type", "notebook_id", "tfl_type"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, nullable=False, index=True)
    tfl_number = Column(String(50), nullable=False)  # e.g. "Table 14.1"
    tfl_type = Column(SAEnum(TFLType), nullable=False)
    file_path = Column(String(1000), nullable=True)
    parsed_json = Column(JSON, nullable=True)
    csr_chapter_ref = Column(String(100), nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class DocumentVersion(Base):
    __tablename__ = "document_versions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    document_type = Column(SAEnum(DocumentType), nullable=False)
    document_id = Column(BigInteger, nullable=False, index=True)
    version_number = Column(Integer, nullable=True)
    content = Column(Text, nullable=True)
    file_path = Column(String(1000), nullable=True)
    reviewer_id = Column(BigInteger, nullable=True)
    review_status = Column(SAEnum(ReviewStatus), default=ReviewStatus.pending, nullable=False)
    review_comment = Column(Text, nullable=True)
    electronic_signature = Column(String(500), nullable=True)
    signed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
