import enum
from sqlalchemy import Column, BigInteger, String, DateTime, Enum as SAEnum, Boolean, Text
from sqlalchemy.sql import func

from app.database import Base


class RoleEnum(str, enum.Enum):
    admin = "admin"
    medical_monitor = "medical_monitor"
    writer = "writer"
    reviewer = "reviewer"
    readonly = "readonly"


class User(Base):
    __tablename__ = "users"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=True)
    password_hash = Column(String(255), nullable=True)
    role = Column(SAEnum(RoleEnum), default=RoleEnum.readonly, nullable=False)
    display_name = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_blind_authorized = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    @property
    def permissions(self) -> list[str]:
        perms = {
            RoleEnum.admin: [
                "study:read", "study:write", "study:delete",
                "safety:read", "safety:write", "safety:approve",
                "writing:read", "writing:write", "writing:approve",
                "competitor:read", "competitor:write",
                "knowledge:read", "knowledge:write",
                "user:manage", "system:manage",
                "blind_data:access",
            ],
            RoleEnum.medical_monitor: [
                "study:read", "study:write",
                "safety:read", "safety:write", "safety:approve",
                "competitor:read",
                "knowledge:read", "knowledge:write",
                "blind_data:access",
            ],
            RoleEnum.writer: [
                "study:read",
                "safety:read",
                "writing:read", "writing:write",
                "competitor:read",
                "knowledge:read", "knowledge:write",
            ],
            RoleEnum.reviewer: [
                "study:read",
                "safety:read",
                "writing:read", "writing:approve",
                "competitor:read",
                "knowledge:read",
            ],
            RoleEnum.readonly: [
                "study:read",
                "competitor:read",
                "knowledge:read",
            ],
        }
        return perms.get(self.role, [])

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions
