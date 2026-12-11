"""Compliance audit runs, reports, and GAP analysis."""
from sqlalchemy import Column, BigInteger, String, Text, Integer, DateTime, Index
from sqlalchemy.sql import func

from app.database import Base


class ComplianceAuditRun(Base):
    __tablename__ = "compliance_audit_runs"
    __table_args__ = (
        Index("idx_comp_audit_submission", "submission_id", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, nullable=False, index=True)
    specification_id = Column(BigInteger, nullable=True)
    specification_version = Column(String(64), nullable=True)
    scope_directory_id = Column(BigInteger, nullable=True)
    status = Column(String(32), default="DRAFT")
    initiated_by = Column(BigInteger, nullable=False)
    initiator_name = Column(String(128), nullable=True)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    issue_count = Column(Integer, default=0)
    high_risk_count = Column(Integer, default=0)
    ai_call_record_id = Column(BigInteger, nullable=True)
    error_message = Column(Text, nullable=True)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ComplianceAuditReportVersion(Base):
    __tablename__ = "compliance_audit_report_versions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, nullable=False, index=True)
    version_no = Column(Integer, nullable=False, default=1)
    status = Column(String(32), default="DRAFT")
    title = Column(String(512), nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class ComplianceAuditReportSection(Base):
    __tablename__ = "compliance_audit_report_sections"
    __table_args__ = (
        Index("idx_comp_report_section", "version_id", "section_key"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    version_id = Column(BigInteger, nullable=False, index=True)
    section_key = Column(String(64), nullable=False)
    section_title = Column(String(256), nullable=True)
    content_json = Column(Text, nullable=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class GapReportRecord(Base):
    __tablename__ = "gap_report_records"
    __table_args__ = (
        Index("idx_gap_report_submission", "submission_id", "ctd_module"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, nullable=False, index=True)
    ctd_module = Column(String(10), nullable=False, default="M3")
    status = Column(String(20), default="pending")
    error_message = Column(Text, nullable=True)
    markdown_url = Column(String(512), nullable=True)
    word_url = Column(String(512), nullable=True)
    markdown_content = Column(Text, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    ai_call_record_id = Column(BigInteger, nullable=True)
    deleted = Column(Integer, default=0)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
