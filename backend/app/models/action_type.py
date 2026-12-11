from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import BigInteger, Boolean, Column, DateTime, String, Text, func
from sqlalchemy.dialects.mysql import JSON

from app.database import Base


class ActionType(Base):
    __tablename__ = "action_types"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    display_name = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    target_object_type = Column(String(100), nullable=True)
    parameters_schema = Column(JSON, nullable=True)
    requires_approval = Column(Boolean, default=False, nullable=False)
    approval_role = Column(String(50), nullable=True)
    side_effects = Column(JSON, nullable=True)
    ai_executable = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=func.now(), nullable=False)
