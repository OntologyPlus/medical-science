from sqlalchemy import Column, BigInteger, String, Text, Integer, DateTime, Boolean, Enum as SAEnum, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.database import Base


class SourceType(str, enum.Enum):
    internal = "internal"
    external = "external"


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        Index("idx_document_notebook_id_doc_category", "notebook_id", "doc_category"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, ForeignKey("notebooks.id"), nullable=False, index=True)
    filename = Column(String(500), nullable=False)
    file_type = Column(String(20), nullable=True)  # pdf/docx/xlsx/txt
    source_type = Column(SAEnum(SourceType), default=SourceType.internal, nullable=False)
    doc_category = Column(String(50), nullable=True, index=True)  # 方案/IB/CSR/文献/竞品
    page_count = Column(Integer, default=0)
    file_path = Column(String(1000), nullable=True)
    summary = Column(Text, nullable=True)
    citation_count = Column(Integer, default=0)
    content_hash = Column(String(64), index=True)  # SHA-256 of file content
    study_id = Column(BigInteger, nullable=True, index=True)
    classification = Column(String(32), nullable=False, default="unclassified", server_default="unclassified")
    approved_for_ai = Column(Boolean, nullable=False, default=False, server_default="0")
    approved_content_hash = Column(String(64), nullable=True)
    is_deleted = Column(Boolean, nullable=False, default=False, server_default="0")
    unique_identifier_hash = Column(String(64), unique=True, index=True)  # SHA-256 of type:filename:notebook_id
    created_at = Column(DateTime, server_default=func.now())

    notebook = relationship("Notebook", back_populates="documents")
    annotations = relationship("Annotation", back_populates="document", lazy="select")
