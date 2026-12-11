from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import relationship

from app.database import Base


class LinkType(Base):
    __tablename__ = "link_types"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    source_type = Column(String(100), nullable=False)
    target_type = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    is_bidirectional = Column(Boolean, default=False, nullable=False)
    properties_schema = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)

    links = relationship("Link", back_populates="link_type", lazy="dynamic")


class Link(Base):
    __tablename__ = "links"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    link_type_id = Column(BigInteger, ForeignKey("link_types.id"), nullable=False)
    source_type = Column(String(100), nullable=False)
    source_id = Column(BigInteger, nullable=False)
    target_type = Column(String(100), nullable=False)
    target_id = Column(BigInteger, nullable=False)
    properties = Column(JSON, nullable=True)
    created_by = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)

    link_type = relationship("LinkType", back_populates="links")

    __table_args__ = (
        UniqueConstraint(
            "link_type_id",
            "source_type",
            "source_id",
            "target_type",
            "target_id",
            name="uq_link_uniqueness",
        ),
        Index("idx_link_source", "source_type", "source_id"),
        Index("idx_link_target", "target_type", "target_id"),
    )
