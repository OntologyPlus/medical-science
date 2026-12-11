"""Audit context extraction for operation logging."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Optional

from fastapi import Request

from app.models.user import User


@dataclass
class AuditContext:
    user_id: int
    user_name: Optional[str] = None
    ip_address: Optional[str] = None
    trace_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    operator_role: Optional[str] = None
    channel: str = "USER"


def audit_context_from_request(request: Request, user: Optional[User] = None) -> AuditContext:
    trace_id = request.headers.get("X-Trace-Id") or str(uuid.uuid4())
    user_id = user.id if user else 0
    user_name = user.username if user else "system"
    role = user.role.value if user and hasattr(user.role, "value") else None
    return AuditContext(
        user_id=user_id,
        user_name=user_name,
        ip_address=request.client.host if request.client else None,
        trace_id=trace_id,
        operator_role=role,
        channel="USER" if user else "SYSTEM",
    )
