"""Module-level review processes (release/publish)."""
from sqlalchemy import Column, BigInteger, String, Text, Integer, DateTime, Index
from sqlalchemy.sql import func

from app.database import Base


class ReviewProcess(Base):
    __tablename__ = "review_processes"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, nullable=False, index=True)
    project_id = Column(BigInteger, nullable=True)
    type = Column(String(20), nullable=False)
    module = Column(String(10), nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    risk_resource_id = Column(BigInteger, nullable=True)
    review_stage = Column(String(50), nullable=False)
    stage_status = Column(Integer, default=0)
    status = Column(Integer, default=0)
    submit_times = Column(Integer, default=0)
    latest_review_time = Column(DateTime, nullable=True)
    deleted = Column(Integer, default=0)
    created_by = Column(BigInteger, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ReviewProcessReviewer(Base):
    __tablename__ = "review_process_reviewers"
    __table_args__ = (
        Index("idx_review_reviewer", "reviewer_id", "review_stage"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    process_id = Column(BigInteger, nullable=False, index=True)
    submission_id = Column(BigInteger, nullable=False, index=True)
    reviewer_id = Column(BigInteger, nullable=False)
    reviewer_name = Column(String(100), nullable=True)
    review_stage = Column(String(50), nullable=False)
    level = Column(Integer, default=1)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class ReviewRecord(Base):
    __tablename__ = "review_records"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    process_id = Column(BigInteger, nullable=False, index=True)
    submission_id = Column(BigInteger, nullable=False, index=True)
    review_stage = Column(String(20), nullable=False)
    reviewer_id = Column(BigInteger, nullable=True)
    reviewer_name = Column(String(50), nullable=True)
    review_result = Column(String(20), nullable=True)
    status = Column(Integer, nullable=True)
    review_comment = Column(Text, nullable=True)
    review_time = Column(DateTime, nullable=True)
    review_details = Column(Text, nullable=True)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class FileReviewDetail(Base):
    __tablename__ = "file_review_details"
    __table_args__ = (
        Index("idx_file_review_file", "file_id", "deleted"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    process_id = Column(BigInteger, nullable=False, index=True)
    submission_id = Column(BigInteger, nullable=False, index=True)
    file_id = Column(BigInteger, nullable=False)
    review_status = Column(Integer, default=0)
    reviewer_id = Column(BigInteger, nullable=True)
    reviewer_name = Column(String(20), nullable=True)
    review_comment = Column(Text, nullable=True)
    valid = Column(Integer, nullable=True)
    deleted = Column(Integer, default=0)
    created_by = Column(BigInteger, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
