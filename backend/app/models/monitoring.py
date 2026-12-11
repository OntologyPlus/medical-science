from sqlalchemy import Column, BigInteger, String, Text, Integer, Float, DateTime, Boolean, JSON, Enum as SAEnum, ForeignKey, Index
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class StudyPhase(str, enum.Enum):
    I = "I"
    II = "II"
    III = "III"


class StudyDesign(str, enum.Enum):
    randomized = "randomized"
    single_arm = "single-arm"
    open_label = "open"
    blinded = "blinded"


class BlindStatus(str, enum.Enum):
    blinded = "blinded"
    unblinded = "unblinded"


class StudyStatus(str, enum.Enum):
    active = "active"
    completed = "completed"
    closed = "closed"


class SubjectStatus(str, enum.Enum):
    enrolled = "enrolled"
    completed = "completed"
    withdrawn = "withdrawn"


class VisitStatus(str, enum.Enum):
    planned = "planned"
    completed = "completed"
    missed = "missed"
    window_violation = "window_violation"


class AEGrade(str, enum.Enum):
    grade_1 = 1
    grade_2 = 2
    grade_3 = 3
    grade_4 = 4
    grade_5 = 5


class AECSFlag(str, enum.Enum):
    cs = "CS"
    ncs = "NCS"


class AERelationship(str, enum.Enum):
    definite = "definite"
    probable = "probable"
    possible = "possible"
    unlikely = "unlikely"
    not_related = "not_related"


class EndpointType(str, enum.Enum):
    primary = "primary"
    secondary = "secondary"
    exploratory = "exploratory"


class Study(Base):
    __tablename__ = "studies"
    __table_args__ = (
        Index("idx_study_disease_area_phase_status", "disease_area", "phase", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(500), nullable=False)
    disease_area = Column(String(200), nullable=True)
    protocol_id = Column(String(100), nullable=True, index=True)
    phase = Column(SAEnum(StudyPhase), nullable=True)
    design = Column(SAEnum(StudyDesign), nullable=True)
    blind_status = Column(SAEnum(BlindStatus), nullable=True)
    status = Column(SAEnum(StudyStatus), default=StudyStatus.active, nullable=False)
    edc_source = Column(String(500), nullable=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    subjects = rel("Subject", back_populates="study", lazy="select")
    aesi_terms = rel("StudyAesiTerm", back_populates="study", lazy="select")


class StudyAesiTerm(Base):
    """研究级 AESI 清单：名称 + 关键词/PT，用于新 AE 自动匹配。"""
    __tablename__ = "study_aesi_terms"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    keywords = Column(String(1000), nullable=False)
    meddra_soc = Column(String(200), nullable=True)
    active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    study = rel("Study", back_populates="aesi_terms")


class MedicalHistory(Base):
    """既往病史（MH）"""
    __tablename__ = "medical_histories"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    subject_id = Column(BigInteger, ForeignKey("subjects.id"), nullable=False, index=True)
    category = Column(String(50), nullable=False, default="condition")  # condition / surgery / allergy
    condition_name = Column(String(500), nullable=False)
    start_date = Column(DateTime, nullable=True)
    ongoing = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    subject = rel("Subject", back_populates="medical_histories")


class ConcomitantMedication(Base):
    """合并用药（CM）"""
    __tablename__ = "concomitant_medications"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    subject_id = Column(BigInteger, ForeignKey("subjects.id"), nullable=False, index=True)
    drug_name = Column(String(500), nullable=False)
    dose = Column(String(200), nullable=True)
    frequency = Column(String(100), nullable=True)
    indication = Column(String(500), nullable=True)
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    subject = rel("Subject", back_populates="concomitant_medications")


class Subject(Base):
    __tablename__ = "subjects"
    first_dose_date = Column(DateTime, nullable=True)
    last_dose_date = Column(DateTime, nullable=True)
    __table_args__ = (
        Index("idx_subject_study_id_arm_group", "study_id", "arm_group"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    site_id = Column(BigInteger, ForeignKey("sites.id"), nullable=True, index=True)
    subject_number = Column(String(50), nullable=False)
    arm_group = Column(String(100), nullable=True)
    age = Column(Integer, nullable=True)
    gender = Column(String(10), nullable=True)
    enrollment_date = Column(DateTime, nullable=True)
    first_visit_date = Column(DateTime, nullable=True)
    last_visit_date = Column(DateTime, nullable=True)
    status = Column(SAEnum(SubjectStatus), default=SubjectStatus.enrolled, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    study = rel("Study", back_populates="subjects")
    visits = rel("Visit", back_populates="subject", lazy="select")
    lab_tests = rel("LabTest", back_populates="subject", lazy="select")
    adverse_events = rel("AdverseEvent", back_populates="subject", lazy="select")
    efficacy_endpoints = rel("EfficacyEndpoint", back_populates="subject", lazy="select")
    medical_histories = rel("MedicalHistory", back_populates="subject", lazy="select")
    concomitant_medications = rel("ConcomitantMedication", back_populates="subject", lazy="select")


class Visit(Base):
    __tablename__ = "visits"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    subject_id = Column(BigInteger, ForeignKey("subjects.id"), nullable=False, index=True)
    visit_name = Column(String(200), nullable=False)
    visit_number = Column(Integer, nullable=True)
    planned_date = Column(DateTime, nullable=True)
    actual_date = Column(DateTime, nullable=True)
    status = Column(SAEnum(VisitStatus), default=VisitStatus.planned, nullable=False)
    days_from_planned = Column(Integer, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    subject = rel("Subject", back_populates="visits")
    lab_tests = rel("LabTest", back_populates="visit", lazy="select")
    efficacy_endpoints = rel("EfficacyEndpoint", back_populates="visit", lazy="select")


class LabTest(Base):
    __tablename__ = "lab_tests"
    __table_args__ = (
        Index("idx_lab_test_subject_id_test_name", "subject_id", "test_name"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    subject_id = Column(BigInteger, ForeignKey("subjects.id"), nullable=False, index=True)
    visit_id = Column(BigInteger, ForeignKey("visits.id"), nullable=True, index=True)
    test_name = Column(String(200), nullable=False)
    test_code = Column(String(50), nullable=True)
    value = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    reference_low = Column(Float, nullable=True)
    reference_high = Column(Float, nullable=True)
    grade = Column(SAEnum(AEGrade), nullable=True)
    cs_flag = Column(SAEnum(AECSFlag), nullable=True)
    abnormal_flag = Column(String(10), nullable=True)
    edc_evidence = Column(JSON, nullable=True)
    schema_version = Column(String(32), nullable=True)
    validator_version = Column(String(32), nullable=True)
    template_version = Column(String(64), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    subject = rel("Subject", back_populates="lab_tests")
    visit = rel("Visit", back_populates="lab_tests")


class AdverseEvent(Base):
    __tablename__ = "adverse_events"
    worsened_at = Column(DateTime, nullable=True)
    onset_precision = Column(String(16), nullable=False, default="unknown", server_default="unknown")
    __table_args__ = (
        Index("idx_ae_subject_id_meddra_soc", "subject_id", "meddra_soc"),
        Index("idx_ae_study_source", "source_record_id"),
        Index("idx_ae_change_status", "change_status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    subject_id = Column(BigInteger, ForeignKey("subjects.id"), nullable=False, index=True)
    ae_name = Column(String(500), nullable=False)
    meddra_soc = Column(String(200), nullable=True)
    meddra_pt = Column(String(200), nullable=True)
    onset_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    severity_grade = Column(SAEnum(AEGrade), nullable=True)
    is_sae = Column(Boolean, default=False, nullable=False)
    is_aesi = Column(Boolean, default=False, nullable=False)
    relationship = Column(SAEnum(AERelationship), nullable=True)
    action_taken = Column(Text, nullable=True)
    outcome = Column(String(200), nullable=True)
    serious_criteria = Column(String(500), nullable=True)
    source_record_id = Column(String(200), nullable=True)
    import_batch_id = Column(BigInteger, ForeignKey("edc_import_batches.id"), nullable=True)
    last_seen_batch_id = Column(BigInteger, ForeignKey("edc_import_batches.id"), nullable=True)
    content_hash = Column(String(64), nullable=True)
    change_status = Column(String(20), nullable=False, default="unchanged", server_default="unchanged")
    deleted_at = Column(DateTime, nullable=True)
    schema_version = Column(String(32), nullable=True)
    validator_version = Column(String(32), nullable=True)
    template_version = Column(String(64), nullable=True)
    parent_ae_id = Column(BigInteger, ForeignKey("adverse_events.id"), nullable=True, index=True)
    created_at = Column(DateTime, server_default=func.now())

    subject = rel("Subject", back_populates="adverse_events")


class EdcImportBatch(Base):
    """一次 EDC 导入批次，用于增量审阅与结果复现。"""
    __tablename__ = "edc_import_batches"
    __table_args__ = (
        Index("idx_edc_batch_study", "study_id", "created_at"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    batch_label = Column(String(120), nullable=False)
    source_filename = Column(String(500), nullable=True)
    business_cutoff = Column(DateTime, nullable=True)
    import_mode = Column(String(20), nullable=False, default="incremental")
    file_hash = Column(String(64), nullable=True)
    stats_json = Column(Text, nullable=True)
    safety_snapshot = Column(JSON(none_as_null=True), nullable=False)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class AeReviewStatus(str, enum.Enum):
    pending = "pending"
    reviewed = "reviewed"
    queried = "queried"


class AeReviewRecord(Base):
    """AE 记录级审阅结论；同一 AE 可有多条历史。"""
    __tablename__ = "ae_review_records"
    __table_args__ = (
        Index("idx_ae_review_ae", "ae_id", "created_at"),
        Index("idx_ae_review_study_status", "study_id", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    ae_id = Column(BigInteger, ForeignKey("adverse_events.id"), nullable=False, index=True)
    record_version = Column(String(64), nullable=False)
    status = Column(String(20), nullable=False, default=AeReviewStatus.reviewed.value)
    conclusion = Column(Text, nullable=True)
    reviewed_by = Column(BigInteger, nullable=True)
    import_batch_id = Column(BigInteger, ForeignKey("edc_import_batches.id"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class MonitorQueryStatus(str, enum.Enum):
    open = "open"
    answered = "answered"
    closed = "closed"
    dismissed = "dismissed"
    mapping_review = "mapping_review"


class MonitorQuery(Base):
    """监察 Query：从待办开出，不物理删除。"""
    __tablename__ = "monitor_queries"
    __table_args__ = (
        Index("idx_mq_study_status", "study_id", "status"),
        Index("uq_mq_study_signal", "study_id", "signal_hash", unique=True),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    subject_id = Column(BigInteger, ForeignKey("subjects.id"), nullable=True, index=True)
    signal_hash = Column(String(64), nullable=False)
    signal_ref = Column(String(500), nullable=False)
    domain = Column(String(20), nullable=False)
    visit_name = Column(String(200), nullable=True)
    rule_code = Column(String(80), nullable=True)
    title = Column(String(500), nullable=False)
    evidence = Column(Text, nullable=True)
    evidence_snapshot = Column(JSON, nullable=True)
    wording = Column(Text, nullable=True)
    site_name = Column(String(200), nullable=True)
    status = Column(String(20), default=MonitorQueryStatus.open.value, nullable=False)
    site_response = Column(Text, nullable=True)
    close_reason = Column(String(500), nullable=True)
    disposition_reason = Column(String(500), nullable=True)
    source_ae_id = Column(BigInteger, ForeignKey("adverse_events.id"), nullable=True)
    record_version = Column(String(64), nullable=True)
    import_batch_id = Column(BigInteger, ForeignKey("edc_import_batches.id"), nullable=True)
    external_query_number = Column(String(100), nullable=True)
    created_by = Column(BigInteger, nullable=True)
    updated_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    answered_at = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)

    study = rel("Study")
    subject = rel("Subject")


class VisitDeviationReview(Base):
    __tablename__ = "visit_deviation_reviews"

    finding_key = Column(String(64), primary_key=True)
    study_id = Column(BigInteger, ForeignKey("studies.id"), nullable=False, index=True)
    evidence = Column(JSON, nullable=False)
    decision = Column(String(20), nullable=False)
    reason = Column(Text, nullable=False)
    external_record = Column(String(120), nullable=True)
    reviewed_by = Column(BigInteger, nullable=False)
    reviewed_at = Column(DateTime, server_default=func.now(), nullable=False)


class ExternalVisitDeviation(Base):
    __tablename__ = "external_visit_deviations"

    study_id = Column(BigInteger, ForeignKey("studies.id"), primary_key=True)
    record_number = Column(String(120), primary_key=True)
    subject_number = Column(String(50), nullable=False)
    visit_name = Column(String(200), nullable=False)
    source_file = Column(String(500), nullable=False)


class EfficacyEndpoint(Base):
    __tablename__ = "efficacy_endpoints"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    subject_id = Column(BigInteger, ForeignKey("subjects.id"), nullable=False, index=True)
    visit_id = Column(BigInteger, ForeignKey("visits.id"), nullable=True, index=True)
    endpoint_name = Column(String(200), nullable=False)
    endpoint_type = Column(SAEnum(EndpointType), default=EndpointType.primary, nullable=False)
    value = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    subject = rel("Subject", back_populates="efficacy_endpoints")
    visit = rel("Visit", back_populates="efficacy_endpoints")
