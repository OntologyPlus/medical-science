"""Regulatory core file tree and version chain (ectd t_core_file / t_file_version)."""
from sqlalchemy import (
    Column, BigInteger, String, Text, Integer, Boolean, DateTime, ForeignKey, Index,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class RegCoreFile(Base):
    __tablename__ = "reg_core_files"
    __table_args__ = (
        Index("idx_reg_file_submission_parent", "submission_id", "parent_id"),
        Index("idx_reg_file_path", "submission_id", "path", mysql_length={"path": 191}),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, ForeignKey("regulatory_submissions.id"), nullable=False, index=True)
    parent_id = Column(BigInteger, nullable=False, default=0)
    name = Column(String(255), nullable=False)
    path = Column(String(1000), nullable=False)
    object_type = Column(String(20), nullable=False, default="file")
    label = Column(String(50), nullable=True)
    ctd_module = Column(String(10), nullable=True)
    original_name = Column(String(255), nullable=True)
    description = Column(String(1024), nullable=True)
    order_num = Column(Integer, default=0)
    template_file_id = Column(BigInteger, nullable=True)
    status = Column(Integer, default=0)
    ignored = Column(Boolean, default=False)
    is_virtual = Column(Boolean, default=False)
    task_status = Column(Integer, nullable=True)
    ai_ctd_section = Column(String(64), nullable=True)
    ai_classification_json = Column(Text, nullable=True)
    ai_classification_status = Column(String(32), nullable=True)
    ai_classification_at = Column(DateTime, nullable=True)
    ai_classification_source = Column(String(64), nullable=True)
    deleted = Column(Boolean, default=False)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    versions = relationship("RegFileVersion", back_populates="file", lazy="select")


class RegFileVersion(Base):
    __tablename__ = "reg_file_versions"
    __table_args__ = (
        Index("idx_reg_file_ver_file_seq", "file_id", "version_seq"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, ForeignKey("regulatory_submissions.id"), nullable=False, index=True)
    file_id = Column(BigInteger, ForeignKey("reg_core_files.id"), nullable=False, index=True)
    version_seq = Column(Integer, nullable=False)
    version_name = Column(String(100), nullable=True)
    label = Column(String(255), nullable=True)
    change_type = Column(String(20), nullable=True)
    resource_path = Column(String(1000), nullable=False)
    file_size = Column(BigInteger, nullable=True)
    file_type = Column(String(80), nullable=True)
    content_hash = Column(String(64), nullable=True)
    file_name = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    is_current_version = Column(Boolean, default=False)
    deleted = Column(Boolean, default=False)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    file = relationship("RegCoreFile", back_populates="versions")
