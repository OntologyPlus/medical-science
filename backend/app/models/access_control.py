from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.mysql import JSON

from app.database import Base


class ObjectACL(Base):
    __tablename__ = "object_acls"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    object_type = Column(String(100), nullable=False)
    object_id = Column(BigInteger, nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    role = Column(String(50), nullable=True)
    permission = Column(String(50), nullable=False)
    conditions = Column(JSON, nullable=True)
    granted_by = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    expires_at = Column(DateTime, nullable=True)
