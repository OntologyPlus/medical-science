"""
Tool Guard 安全闸门服务。

对工具调用进行安全检查，提供三种结果：
- ALLOW: 放行（权限检查通过）
- DENY: 拒绝（权限不足或违反安全策略）
- REQUIRES_APPROVAL: 暂停（需要人工审批后才能继续）

核心功能：
- RBAC 角色权限检查
- 审批流集成（危险操作自动暂停等人工审批）
- 文件路径保护（越界操作被拦截）
- 完整审计日志
"""
from __future__ import annotations

import enum
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from sqlalchemy.orm import Session

from app.models.security import (
    ApprovalRequest,
    ApprovalStatus,
    FileAccessAction,
    FileAccessLog,
    AccessResult,
    ToolPermission,
    PermissionAction,
)
from app.models.user import User, RoleEnum

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Enums & Data classes
# ---------------------------------------------------------------------------

class GuardResult(str, enum.Enum):
    """安全闸门检查结果。"""
    allow = "ALLOW"
    deny = "DENY"
    requires_approval = "REQUIRES_APPROVAL"


@dataclass
class GuardDecision:
    """安全闸门决策结果。"""
    result: GuardResult
    reason: str
    tool_name: str
    approval_request_id: Optional[int] = None
    metadata: Dict[str, Any] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "result": self.result.value,
            "reason": self.reason,
            "tool_name": self.tool_name,
            "approval_request_id": self.approval_request_id,
            "metadata": self.metadata or {},
        }

    def is_allowed(self) -> bool:
        return self.result == GuardResult.allow


# ---------------------------------------------------------------------------
# 配置常量
# ---------------------------------------------------------------------------

# 默认允许的工具列表（所有角色均可使用）
DEFAULT_ALLOWED_TOOLS: Set[str] = {
    "knowledge_evidence", "monitor_candidates", "competitor_delta", "csr_section",
    "search",
    "read_wiki",
    "read_document",
    "read_literature",
    "chat",
    "summarize",
    "distill",
    "list_notebooks",
    "read_notebook",
}

# 需要审批的危险工具列表
REQUIRES_APPROVAL_TOOLS: Set[str] = {
    "delete_notebook",
    "delete_document",
    "delete_wiki_page",
    "export_all_data",
    "bulk_delete",
    "modify_user_role",
    "system_config_change",
}

# 文件访问安全路径（所有文件操作必须在此路径内）
DEFAULT_ALLOWED_BASE_PATHS: List[str] = [
    "./uploads",
    "./data",
]

# 角色权限映射
ROLE_TOOL_PERMISSIONS: Dict[str, Set[str]] = {
    RoleEnum.admin.value: set(),  # admin 拥有所有权限（空集表示无限制）
    **{role.value: DEFAULT_ALLOWED_TOOLS for role in RoleEnum if role != RoleEnum.admin},
}


# ---------------------------------------------------------------------------
# ToolGuardService
# ---------------------------------------------------------------------------

class ToolGuardService:
    """
    工具安全闸门服务。

    核心流程：
    1. 检查文件路径安全性（如适用）
    2. 检查 RBAC 角色权限
    3. 检查显式 ToolPermission 表（覆盖默认角色权限）
    4. 判断是否需要人工审批
    5. 记录审计日志

    用法：
        decision = tool_guard.check(db, user_id, "delete_document", {"document_id": 123})
        if decision.result == GuardResult.allow:
            # 执行操作
        elif decision.result == GuardResult.requires_approval:
            # 暂停，等待审批
        else:
            # 拒绝
    """

    def __init__(
        self,
        allowed_base_paths: Optional[List[str]] = None,
        approval_tools: Optional[Set[str]] = None,
    ) -> None:
        """
        初始化安全闸门。

        Args:
            allowed_base_paths: 允许的文件操作基础路径列表
            approval_tools: 需要审批的危险工具集合
        """
        self.allowed_base_paths = allowed_base_paths or DEFAULT_ALLOWED_BASE_PATHS
        self.approval_tools = approval_tools or REQUIRES_APPROVAL_TOOLS
        self._resolve_base_paths()

    def _resolve_base_paths(self) -> None:
        """将相对路径解析为绝对路径。"""
        resolved = []
        for p in self.allowed_base_paths:
            resolved.append(str(Path(p).resolve()))
        self.allowed_base_paths = resolved

    # ── 公开 API ────────────────────────────────────────────────

    def check(
        self,
        db: Session,
        user_id: int,
        tool_name: str,
        payload: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> GuardDecision:
        """
        对工具调用进行安全检查。

        Args:
            db: 数据库会话
            user_id: 调用者用户 ID
            tool_name: 工具名称
            payload: 工具调用参数（用于文件路径检查和审批流）
            ip_address: 请求来源 IP
            user_agent: 请求 User-Agent
            request_id: 关联的请求 ID

        Returns:
            GuardDecision —— 包含检查结果和原因
        """
        user = self._get_user(db, user_id)
        if not user:
            return self._deny(tool_name, f"User {user_id} not found")

        # Step 1: 文件路径安全检查
        file_decision = self._check_file_access(db, user_id, tool_name, payload)
        if file_decision.result != GuardResult.allow:
            self._log_file_access(
                db, user_id, tool_name, payload, file_decision, ip_address, user_agent, request_id
            )
            return file_decision

        # Step 2: RBAC 角色权限检查
        rbac_decision = self._check_rbac(user, tool_name)
        if rbac_decision.result == GuardResult.deny:
            self._log_access(db, user_id, tool_name, rbac_decision, ip_address, user_agent, request_id)
            return rbac_decision

        # Step 3: 显式权限表检查
        explicit_decision = self._check_explicit_permission(db, user_id, tool_name)
        if explicit_decision.result == GuardResult.deny:
            self._log_access(db, user_id, tool_name, explicit_decision, ip_address, user_agent, request_id)
            return explicit_decision

        # Step 4: 审批流检查
        if tool_name in self.approval_tools:
            approval_decision = self._check_approval_flow(db, user_id, tool_name, payload)
            if approval_decision.result != GuardResult.allow:
                self._log_access(db, user_id, tool_name, approval_decision, ip_address, user_agent, request_id)
                return approval_decision

        # Step 5: 放行
        decision = GuardDecision(
            result=GuardResult.allow,
            reason="All checks passed",
            tool_name=tool_name,
        )
        self._log_access(db, user_id, tool_name, decision, ip_address, user_agent, request_id)
        return decision

    def approve_request(
        self,
        db: Session,
        request_id: int,
        approver_id: int,
        comment: str = "",
    ) -> bool:
        """
        批准审批请求。

        Args:
            db: 数据库会话
            request_id: 审批请求 ID
            approver_id: 审批人 ID
            comment: 审批意见

        Returns:
            True 如果审批成功
        """
        approver = self._get_user(db, approver_id)
        if not approver or approver.role != RoleEnum.admin:
            logger.warning(f"Non-admin user {approver_id} tried to approve request {request_id}")
            return False

        request = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.id == request_id)
            .first()
        )
        if not request:
            return False
        if request.user_id == approver_id:
            return False

        if request.status != ApprovalStatus.pending:
            logger.warning(f"Cannot approve request {request_id}: status={request.status.value}")
            return False

        if request.is_expired():
            request.status = ApprovalStatus.cancelled
            db.commit()
            return False

        request.status = ApprovalStatus.approved
        request.approver_id = approver_id
        request.approved_at = datetime.utcnow()
        request.comment = comment
        db.commit()

        logger.info(f"Approval request {request_id} approved by {approver_id}")
        return True

    def reject_request(
        self,
        db: Session,
        request_id: int,
        approver_id: int,
        comment: str = "",
    ) -> bool:
        """
        拒绝审批请求。

        参数与 approve_request() 相同。
        """
        approver = self._get_user(db, approver_id)
        if not approver or approver.role != RoleEnum.admin:
            return False

        request = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.id == request_id)
            .first()
        )
        if not request or request.status != ApprovalStatus.pending:
            return False

        request.status = ApprovalStatus.rejected
        request.approver_id = approver_id
        request.approved_at = datetime.utcnow()
        request.comment = comment
        db.commit()

        logger.info(f"Approval request {request_id} rejected by {approver_id}")
        return True

    def get_pending_approvals(
        self,
        db: Session,
        user_id: Optional[int] = None,
        tool_name: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        获取待审批的请求列表。

        Args:
            db: 数据库会话
            user_id: 可选，仅获取指定用户的请求
            tool_name: 可选，仅获取指定工具的请求

        Returns:
            待审批请求列表
        """
        query = db.query(ApprovalRequest).filter(
            ApprovalRequest.status == ApprovalStatus.pending
        )

        if user_id is not None:
            query = query.filter(ApprovalRequest.user_id == user_id)
        if tool_name:
            query = query.filter(ApprovalRequest.tool_name == tool_name)

        query = query.order_by(ApprovalRequest.created_at.desc())

        results = []
        for req in query.all():
            results.append({
                "id": req.id,
                "tool_name": req.tool_name,
                "user_id": req.user_id,
                "request_payload": json.loads(req.request_payload) if req.request_payload else {},
                "risk_level": req.risk_level,
                "created_at": req.created_at.isoformat() if req.created_at else None,
                "expires_at": req.expires_at.isoformat() if req.expires_at else None,
                "is_expired": req.is_expired(),
            })
        return results

    def check_file_path(self, file_path: str) -> GuardDecision:
        """
        独立检查文件路径安全性。

        Args:
            file_path: 要检查的文件路径

        Returns:
            GuardDecision
        """
        try:
            resolved = str(Path(file_path).resolve())
        except Exception:
            return GuardDecision(
                result=GuardResult.deny,
                reason=f"Invalid file path: {file_path}",
                tool_name="file_access",
            )

        for base in self.allowed_base_paths:
            if Path(resolved).is_relative_to(Path(base)):
                return GuardDecision(
                    result=GuardResult.allow,
                    reason=f"Path {file_path} is within allowed base path",
                    tool_name="file_access",
                )

        return GuardDecision(
            result=GuardResult.deny,
            reason=f"Path {file_path} is outside allowed base paths",
            tool_name="file_access",
        )

    def set_permission(
        self,
        db: Session,
        user_id: int,
        tool_name: str,
        allowed: bool,
        reason: str = "",
        created_by: Optional[int] = None,
        expires_at: Optional[datetime] = None,
    ) -> ToolPermission:
        """
        设置用户的工具权限。

        Args:
            db: 数据库会话
            user_id: 用户 ID
            tool_name: 工具名称
            allowed: 是否允许
            reason: 权限变更原因
            created_by: 操作管理员 ID
            expires_at: 权限过期时间

        Returns:
            创建或更新的 ToolPermission 记录
        """
        existing = (
            db.query(ToolPermission)
            .filter(
                ToolPermission.user_id == user_id,
                ToolPermission.tool_name == tool_name,
            )
            .first()
        )

        if existing:
            existing.allowed = allowed
            existing.reason = reason
            existing.expires_at = expires_at
            existing.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(existing)
            return existing

        perm = ToolPermission(
            user_id=user_id,
            tool_name=tool_name,
            allowed=allowed,
            reason=reason,
            created_by=created_by,
            expires_at=expires_at,
        )
        db.add(perm)
        db.commit()
        db.refresh(perm)
        return perm

    def get_user_permissions(self, db: Session, user_id: int) -> List[Dict[str, Any]]:
        """获取用户的所有工具权限。"""
        perms = (
            db.query(ToolPermission)
            .filter(ToolPermission.user_id == user_id)
            .all()
        )
        return [
            {
                "id": p.id,
                "tool_name": p.tool_name,
                "allowed": p.allowed,
                "reason": p.reason,
                "expires_at": p.expires_at.isoformat() if p.expires_at else None,
                "is_expired": p.is_expired(),
            }
            for p in perms
        ]

    # ── 内部方法 ────────────────────────────────────────────────

    def _get_user(self, db: Session, user_id: int) -> Optional[User]:
        """获取用户信息。"""
        return (
            db.query(User)
            .filter(User.id == user_id)
            .first()
        )

    def _deny(self, tool_name: str, reason: str) -> GuardDecision:
        """创建拒绝决策。"""
        return GuardDecision(
            result=GuardResult.deny,
            reason=reason,
            tool_name=tool_name,
        )

    def _check_rbac(self, user: User, tool_name: str) -> GuardDecision:
        """
        RBAC 角色权限检查。

        admin 角色拥有所有权限。
        user 角色只能使用 DEFAULT_ALLOWED_TOOLS 中的工具。
        """
        role_perms = ROLE_TOOL_PERMISSIONS.get(user.role.value, set())

        if user.role == RoleEnum.admin:
            return GuardDecision(
                result=GuardResult.allow,
                reason=f"Admin user has full access to {tool_name}",
                tool_name=tool_name,
            )

        if tool_name not in role_perms:
            return GuardDecision(
                result=GuardResult.deny,
                reason=f"Role '{user.role.value}' is not allowed to use tool '{tool_name}'",
                tool_name=tool_name,
            )

        return GuardDecision(
            result=GuardResult.allow,
            reason=f"Role '{user.role.value}' is allowed to use tool '{tool_name}'",
            tool_name=tool_name,
        )

    def _check_explicit_permission(
        self, db: Session, user_id: int, tool_name: str
    ) -> GuardDecision:
        """
        检查显式权限表。

        显式 deny 优先于角色权限。
        显式 allow 可覆盖角色限制。
        """
        perms = (
            db.query(ToolPermission)
            .filter(
                ToolPermission.user_id == user_id,
                ToolPermission.tool_name == tool_name,
            )
            .all()
        )

        for perm in perms:
            if perm.is_expired():
                continue
            if not perm.allowed:
                return GuardDecision(
                    result=GuardResult.deny,
                    reason=f"Explicit deny: {perm.reason or 'No reason provided'}",
                    tool_name=tool_name,
                )

        return GuardDecision(
            result=GuardResult.allow,
            reason="No explicit deny found",
            tool_name=tool_name,
        )

    def _check_file_access(
        self,
        db: Session,
        user_id: int,
        tool_name: str,
        payload: Optional[Dict[str, Any]],
    ) -> GuardDecision:
        """
        文件路径安全检查。

        如果 payload 中包含 file_path 字段，则检查路径是否在允许的基础路径内。
        """
        if not payload:
            return GuardDecision(
                result=GuardResult.allow,
                reason="No file path in payload",
                tool_name=tool_name,
            )

        file_path = payload.get("file_path") or payload.get("path")
        if not file_path:
            return GuardDecision(
                result=GuardResult.allow,
                reason="No file path in payload",
                tool_name=tool_name,
            )

        return self.check_file_path(str(file_path))

    def _check_approval_flow(
        self,
        db: Session,
        user_id: int,
        tool_name: str,
        payload: Optional[Dict[str, Any]],
    ) -> GuardDecision:
        """
        审批流检查。

        1. 检查是否有已批准的审批请求
        2. 如有，返回 allow
        3. 如有 pending 请求，返回 requires_approval
        4. 否则创建新的审批请求
        """
        canonical_payload = json.dumps(payload or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        existing = (
            db.query(ApprovalRequest)
            .filter(
                ApprovalRequest.user_id == user_id,
                ApprovalRequest.tool_name == tool_name,
                ApprovalRequest.request_payload == canonical_payload,
                ApprovalRequest.consumed_at.is_(None),
                ApprovalRequest.status.in_([
                    ApprovalStatus.pending,
                    ApprovalStatus.approved,
                ]),
            )
            .order_by(ApprovalRequest.created_at.desc())
            .first()
        )

        if existing and existing.status == ApprovalStatus.approved:
            if not existing.is_expired():
                return GuardDecision(
                    result=GuardResult.allow,
                    reason="Previously approved",
                    tool_name=tool_name,
                    approval_request_id=existing.id,
                )

        if existing and existing.status == ApprovalStatus.pending and not existing.is_expired():
            return GuardDecision(
                result=GuardResult.requires_approval,
                reason="Approval pending",
                tool_name=tool_name,
                approval_request_id=existing.id,
            )

        # 创建新的审批请求
        payload_json = canonical_payload
        risk_level = self._assess_risk(tool_name, payload)

        request = ApprovalRequest(
            tool_name=tool_name,
            user_id=user_id,
            request_payload=payload_json,
            risk_level=risk_level,
            status=ApprovalStatus.pending,
            expires_at=datetime.utcnow() + timedelta(hours=24),
        )
        db.add(request)
        db.commit()
        db.refresh(request)

        logger.info(
            f"New approval request created: {request.id} "
            f"(user={user_id}, tool={tool_name}, risk={risk_level})"
        )

        return GuardDecision(
            result=GuardResult.requires_approval,
            reason=f"New approval request created (risk: {risk_level})",
            tool_name=tool_name,
            approval_request_id=request.id,
        )

    def consume_approval(self, db: Session, request_id: int, user_id: int, tool_name: str, payload: dict) -> None:
        canonical_payload = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        row = db.query(ApprovalRequest).filter_by(id=request_id).populate_existing().with_for_update().first()
        if not row or row.user_id != user_id or row.tool_name != tool_name or row.request_payload != canonical_payload or row.status != ApprovalStatus.approved or row.consumed_at or row.is_expired():
            raise PermissionError("Approval is expired, consumed or bound to different parameters")
        row.consumed_at = datetime.utcnow()
        db.flush()

    def _assess_risk(self, tool_name: str, payload: Optional[Dict[str, Any]]) -> str:
        """评估操作的风险等级。"""
        critical_tools = {
            "system_config_change",
            "modify_user_role",
            "bulk_delete",
        }
        high_tools = {
            "delete_notebook",
            "export_all_data",
        }

        if tool_name in critical_tools:
            return "critical"
        if tool_name in high_tools:
            return "high"

        if payload:
            file_path = payload.get("file_path") or payload.get("path")
            if file_path and ".." in str(file_path):
                return "high"

        return "medium"

    def _log_access(
        self,
        db: Session,
        user_id: int,
        tool_name: str,
        decision: GuardDecision,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> None:
        """记录访问日志（仅用于非文件操作的审计）。"""
        try:
            logger.info(
                f"[ToolGuard] user={user_id} tool={tool_name} "
                f"result={decision.result.value} reason={decision.reason}"
            )
        except Exception:
            pass

    def _log_file_access(
        self,
        db: Session,
        user_id: int,
        tool_name: str,
        payload: Optional[Dict[str, Any]],
        decision: GuardDecision,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> None:
        """记录文件访问日志到数据库。"""
        file_path = ""
        action = FileAccessAction.read

        if payload:
            file_path = str(payload.get("file_path") or payload.get("path") or "")

            if "delete" in tool_name:
                action = FileAccessAction.delete
            elif "write" in tool_name or "upload" in tool_name:
                action = FileAccessAction.write
            elif "exec" in tool_name:
                action = FileAccessAction.execute
            elif "list" in tool_name:
                action = FileAccessAction.list_dir

        try:
            log = FileAccessLog(
                user_id=user_id,
                file_path=file_path,
                action=action,
                allowed=(decision.result == GuardResult.allow),
                reason=decision.reason,
                ip_address=ip_address,
                user_agent=user_agent,
                request_id=request_id,
            )
            db.add(log)
            db.commit()
        except Exception as e:
            logger.error(f"Failed to log file access: {e}")
            db.rollback()


tool_guard = ToolGuardService()
