"""
安全数据模型 —— Tool Guard 安全闸门的 SQLAlchemy ORM 模型。

包含：
- ToolPermission: 工具权限表
- ApprovalRequest: 审批请求表
- FileAccessLog: 文件访问日志表
"""
import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func as sql_func,
)
from sqlalchemy.orm import Mapped, relationship
from sqlalchemy.sql import func

from app.database import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class PermissionAction(str, enum.Enum):
    """权限动作。"""
    allow = "allow"
    deny = "deny"


class ApprovalStatus(str, enum.Enum):
    """审批状态。"""
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class FileAccessAction(str, enum.Enum):
    """文件访问动作。"""
    read = "read"
    write = "write"
    delete = "delete"
    execute = "execute"
    list_dir = "list_dir"


class AccessResult(str, enum.Enum):
    """访问结果。"""
    allowed = "allowed"
    denied = "denied"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class ToolPermission(Base):
    """
    工具权限表。

    记录每个用户对特定工具的访问权限。
    支持 allow / deny 两种动作，deny 优先于 allow。
    """

    __tablename__ = "tool_permissions"
    __table_args__ = (
        Index("idx_tool_perm_user_tool", "user_id", "tool_name"),
        Index("idx_tool_perm_tool_name", "tool_name"),
        Index("idx_tool_perm_user_id", "user_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    tool_name = Column(String(255), nullable=False, index=True)
    allowed = Column(Boolean, default=True, nullable=False)
    reason = Column(Text, nullable=True)
    created_by = Column(BigInteger, nullable=True)  # 管理员 ID
    created_at = Column(DateTime, server_default=sql_func.now())
    updated_at = Column(DateTime, server_default=sql_func.now(), onupdate=sql_func.now())
    expires_at = Column(DateTime, nullable=True)  # 权限过期时间

    def __repr__(self) -> str:
        return (
            f"<ToolPermission(id={self.id}, user_id={self.user_id}, "
            f"tool='{self.tool_name}', allowed={self.allowed})>"
        )

    def is_expired(self) -> bool:
        """检查权限是否已过期。"""
        if self.expires_at is None:
            return False
        return datetime.utcnow() > self.expires_at


class ApprovalRequest(Base):
    """
    审批请求表。

    当工具操作需要人工审批时（如危险操作），创建一条审批请求记录。
    审批人批准后，操作才可继续执行。
    """

    __tablename__ = "approval_requests"
    consumed_at = Column(DateTime, nullable=True)
    __table_args__ = (
        Index("idx_approval_status", "status"),
        Index("idx_approval_user", "user_id"),
        Index("idx_approval_approver", "approver_id"),
        Index("idx_approval_created", "created_at"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    tool_name = Column(String(255), nullable=False, index=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    request_payload = Column(Text, nullable=False)  # JSON: 请求的操作参数
    risk_level = Column(String(50), default="medium", nullable=True)  # low/medium/high/critical
    status = Column(
        SAEnum(ApprovalStatus),
        default=ApprovalStatus.pending,
        nullable=False,
        index=True,
    )
    approver_id = Column(BigInteger, nullable=True, index=True)  # 审批人 ID
    approved_at = Column(DateTime, nullable=True)
    comment = Column(Text, nullable=True)  # 审批意见
    created_at = Column(DateTime, server_default=sql_func.now())
    expires_at = Column(DateTime, nullable=True)  # 审批请求过期时间

    def __repr__(self) -> str:
        return (
            f"<ApprovalRequest(id={self.id}, tool='{self.tool_name}', "
            f"user_id={self.user_id}, status={self.status.value})>"
        )

    def is_expired(self) -> bool:
        """检查审批请求是否已过期。"""
        if self.expires_at is None:
            return False
        return datetime.utcnow() > self.expires_at


class FileAccessLog(Base):
    """
    文件访问日志表。

    记录所有文件相关操作（读/写/删除/执行），
    包括是否被允许及拒绝原因。用于审计和安全分析。
    """

    __tablename__ = "file_access_logs"
    __table_args__ = (
        Index("idx_file_log_user_time", "user_id", "created_at"),
        Index("idx_file_log_action", "action"),
        Index("idx_file_log_allowed", "allowed"),
        Index("idx_file_log_created", "created_at"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    file_path = Column(String(1024), nullable=False)  # No index - too long for MySQL
    action = Column(SAEnum(FileAccessAction), nullable=False, index=True)
    allowed = Column(Boolean, default=True, nullable=False, index=True)
    reason = Column(Text, nullable=True)  # 拒绝原因或放行备注
    ip_address = Column(String(45), nullable=True)  # IPv6 max 45 chars
    user_agent = Column(String(512), nullable=True)
    request_id = Column(String(64), nullable=True)  # 关联的请求 ID
    created_at = Column(DateTime, server_default=sql_func.now(), index=True)

    def __repr__(self) -> str:
        return (
            f"<FileAccessLog(id={self.id}, user_id={self.user_id}, "
            f"path='{self.file_path}', action={self.action.value}, allowed={self.allowed})>"
        )
