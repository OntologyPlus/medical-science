"""AI document check records and edit history."""
from sqlalchemy import Column, BigInteger, String, Text, Integer, DateTime, Index
from sqlalchemy.sql import func

from app.database import Base


class AiCheckRecord(Base):
    __tablename__ = "ai_check_records"
    __table_args__ = (
        Index("idx_ai_check_submission", "submission_id", "check_status"),
        Index("idx_ai_check_file", "file_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, nullable=True, index=True)
    file_id = Column(BigInteger, nullable=True)
    file_name = Column(String(255), nullable=True)
    version_seq = Column(Integer, nullable=True)
    resource_id = Column(String(64), nullable=True)
    check_mode = Column(String(32), nullable=True)
    check_content = Column(Text, nullable=True)
    ai_model = Column(String(32), nullable=True)
    remarks = Column(String(512), nullable=True)
    check_result = Column(String(80), nullable=True)
    issues = Column(Text, nullable=True)
    check_status = Column(String(32), default="pending")
    check_scope = Column(String(20), default="single")
    composite_folder_id = Column(BigInteger, nullable=True)
    composite_files_json = Column(Text, nullable=True)
    composite_signature = Column(String(512), nullable=True)
    ai_call_record_id = Column(BigInteger, nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    deleted = Column(Integer, default=0)


class AiCheckRecordEditHistory(Base):
    __tablename__ = "ai_check_record_edit_histories"
    __table_args__ = (
        Index("idx_ai_check_edit_record", "ai_check_record_id", "created_at"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, nullable=True)
    submission_id = Column(BigInteger, nullable=True)
    ai_check_record_id = Column(BigInteger, nullable=False, index=True)
    issues_before = Column(Text, nullable=True)
    issues_after = Column(Text, nullable=True)
    reason = Column(String(200), nullable=False)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    deleted = Column(Integer, default=0)
