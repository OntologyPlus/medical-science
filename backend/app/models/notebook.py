from sqlalchemy import Column, BigInteger, String, Text, DateTime, Boolean, Enum as SAEnum, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.database import Base


class MemberRole(str, enum.Enum):
    owner = "owner"
    member = "member"
    readonly = "readonly"


class Notebook(Base):
    __tablename__ = "notebooks"
    __table_args__ = (
        Index("idx_notebook_created_by_updated_at", "created_by", "updated_at"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    disease_area = Column(String(100), nullable=True, index=True)
    created_by = Column(BigInteger, nullable=False, index=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Soft delete: notebooks (and transitively their documents) previously were
    # hard-deleted with a cascading DELETE, which is not acceptable for GxP data
    # that may be subject to retention/audit requirements. Deletion now only
    # flips this flag; nothing is physically removed from the database.
    is_deleted = Column(Boolean, default=False, nullable=False, index=True)
    deleted_at = Column(DateTime, nullable=True)
    deleted_by = Column(BigInteger, nullable=True)

    members = relationship("NotebookMember", back_populates="notebook", lazy="select")
    documents = relationship("Document", back_populates="notebook", lazy="select")
    chat_sessions = relationship("ChatSession", back_populates="notebook", lazy="select")


class NotebookMember(Base):
    __tablename__ = "notebook_members"
    __table_args__ = (
        UniqueConstraint("notebook_id", "user_id", name="uk_notebook_user"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, ForeignKey("notebooks.id"), nullable=False)
    user_id = Column(BigInteger, nullable=False)
    role = Column(SAEnum(MemberRole), default=MemberRole.readonly, nullable=False)
    joined_at = Column(DateTime, server_default=func.now())

    notebook = relationship("Notebook", back_populates="members")
