from sqlalchemy import Column, BigInteger, String, Text, Integer, DateTime, Boolean, Enum as SAEnum, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func
import enum

from app.database import Base


class DrugPhase(str, enum.Enum):
    IND = "IND"
    I = "I"
    II = "II"
    III = "III"
    NDA = "NDA"
    approved = "approved"


class TrialStatus(str, enum.Enum):
    recruiting = "recruiting"
    active = "active"
    completed = "completed"
    terminated = "terminated"


class MilestoneEventType(str, enum.Enum):
    ind = "ind"
    nda = "nda"
    phase_start = "phase_start"
    completion = "completion"
    approval = "approval"
    rejection = "rejection"


class Region(str, enum.Enum):
    cn = "cn"
    us = "us"
    eu = "eu"
    jp = "jp"


class Agency(str, enum.Enum):
    fda = "fda"
    ema = "ema"
    cde = "cde"
    pmda = "pmda"


class RegulatoryActionType(str, enum.Enum):
    approval = "approval"
    acceptance = "acceptance"
    rejection = "rejection"


class Drug(Base):
    __tablename__ = "drugs"
    __table_args__ = (
        Index("idx_drug_target_phase", "target", "phase"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(500), nullable=False)
    name_en = Column(String(500), nullable=True)
    target = Column(String(200), nullable=True)
    manufacturer = Column(String(500), nullable=True)
    phase = Column(SAEnum(DrugPhase), nullable=True)
    indications = Column(JSON, nullable=True)  # JSON list
    approval_dates = Column(JSON, nullable=True)  # JSON: {cn, us, eu, jp}
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    clinical_trials = rel("ClinicalTrial", back_populates="drug", lazy="select")
    milestones = rel("Milestone", back_populates="drug", lazy="select")
    regulatory_info = rel("RegulatoryInfo", back_populates="drug", lazy="select")


class ClinicalTrial(Base):
    __tablename__ = "clinical_trials"
    __table_args__ = (
        Index("idx_clinical_trial_drug_id_status", "drug_id", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    drug_id = Column(BigInteger, ForeignKey("drugs.id"), nullable=False, index=True)
    nct_number = Column(String(50), nullable=True, index=True)
    title = Column(Text, nullable=False)
    phase = Column(SAEnum(DrugPhase), nullable=True)
    design = Column(JSON, nullable=True)  # JSON: randomized/blinded/etc
    enrollment_count = Column(Integer, nullable=True)
    primary_endpoints = Column(JSON, nullable=True)
    secondary_endpoints = Column(JSON, nullable=True)
    inclusion_criteria = Column(Text, nullable=True)
    exclusion_criteria = Column(Text, nullable=True)
    start_date = Column(DateTime, nullable=True)
    completion_date = Column(DateTime, nullable=True)
    status = Column(SAEnum(TrialStatus), nullable=True)
    results_available = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    drug = rel("Drug", back_populates="clinical_trials")


class Milestone(Base):
    __tablename__ = "milestones"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    drug_id = Column(BigInteger, ForeignKey("drugs.id"), nullable=False, index=True)
    event_type = Column(SAEnum(MilestoneEventType), nullable=False)
    event_date = Column(DateTime, nullable=True)
    description = Column(Text, nullable=True)
    region = Column(SAEnum(Region), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    drug = rel("Drug", back_populates="milestones")


class RegulatoryInfo(Base):
    __tablename__ = "regulatory_info"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    drug_id = Column(BigInteger, ForeignKey("drugs.id"), nullable=False, index=True)
    agency = Column(SAEnum(Agency), nullable=False)
    action_type = Column(SAEnum(RegulatoryActionType), nullable=False)
    action_date = Column(DateTime, nullable=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    drug = rel("Drug", back_populates="regulatory_info")
