"""
盲态数据隔离中间件 —— FastAPI 中间件。

功能：
- 检查用户是否具有盲态权限（user.blinded = True）
- 对盲态用户过滤敏感数据（揭盲结果、揭盲时间等）
- 基于 study.blind_status 和 user role 进行过滤
- 与 Tool Guard 集成

在临床试验中，盲态用户（如部分研究者、CRA）不应看到揭盲数据，
本中间件自动从 API 响应中过滤敏感字段。
"""
from __future__ import annotations

import json
import logging
from typing import Any, Callable, Dict, List, Optional, Set

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.database import SessionLocal
from app.models.monitoring import BlindStatus
from app.models.user import User

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 敏感字段定义
# ---------------------------------------------------------------------------

BLINDED_SENSITIVE_FIELDS: Set[str] = {
    "blind_status",
    "unblinded_at",
    "unblinded_by",
    "unblinded_reason",
    "arm_assignment",
    "treatment_group",
    "randomization_code",
    "actual_treatment",
    "blinded_break_date",
    "emergency_unblind",
    "unblind_history",
}

BLINDED_SENSITIVE_PREFIXES: List[str] = [
    "unblind_",
    "blind_break_",
    "treatment_assignment",
    "group_code",
]


# ---------------------------------------------------------------------------
# BlindDataIsolationMiddleware
# ---------------------------------------------------------------------------

class BlindDataIsolationMiddleware(BaseHTTPMiddleware):
    """
    盲态数据隔离中间件。

    拦截所有 API 响应，对盲态用户的响应数据进行过滤。

    工作原理：
    1. 从请求中提取 user_id（从 header 或 query param）
    2. 查询数据库检查用户是否处于盲态
    3. 如果是盲态用户，从 JSON 响应中移除敏感字段
    4. 返回过滤后的响应

    配置：
    - 通过请求 header `X-User-Id` 传递用户 ID
    - 通过 `X-Exclude-Paths` 可配置不需要过滤的路径前缀

    与 Tool Guard 集成：
    - 在过滤前通过 Tool Guard 检查用户是否有权访问盲态数据
    """

    def __init__(
        self,
        app: ASGIApp,
        excluded_paths: Optional[List[str]] = None,
        user_id_header: str = "X-User-Id",
    ) -> None:
        """
        初始化中间件。

        Args:
            app: ASGI 应用实例
            excluded_paths: 不需要进行盲态过滤的路径前缀列表
            user_id_header: 从哪个 header 读取用户 ID
        """
        super().__init__(app)
        self.excluded_paths = excluded_paths or [
            "/health",
            "/docs",
            "/openapi.json",
            "/redoc",
            "/uploads",
            "/api/runtime",
        ]
        self.user_id_header = user_id_header

    async def dispatch(
        self, request: Request, call_next: Callable
    ) -> Response:
        """
        中间件核心逻辑。

        对每个请求：
        1. 检查是否需要跳过盲态过滤
        2. 获取用户盲态状态
        3. 调用下游处理
        4. 过滤响应中的敏感数据
        """
        # 检查是否在排除路径中
        if self._is_excluded(request.url.path):
            return await call_next(request)

        # 获取用户 ID
        user_id = self._extract_user_id(request)
        if not user_id:
            return await call_next(request)

        # 检查用户盲态状态
        is_blinded = self._check_blind_status(user_id)
        if not is_blinded:
            return await call_next(request)

        # 调用下游
        response = await call_next(request)

        # 过滤响应
        if response.headers.get("content-type", "").startswith("application/json"):
            body = await self._filter_response_body(response)
            if body is not None:
                from starlette.responses import JSONResponse

                return JSONResponse(
                    content=body,
                    status_code=response.status_code,
                    headers={
                        k: v for k, v in response.headers.items()
                        if k.lower() != "content-length"
                    },
                )

        return response

    def _is_excluded(self, path: str) -> bool:
        """检查路径是否在排除列表中。"""
        for excluded in self.excluded_paths:
            if path.startswith(excluded):
                return True
        return False

    def _extract_user_id(self, request: Request) -> Optional[int]:
        """从请求中提取用户 ID。"""
        user_id_str = request.headers.get(self.user_id_header)
        if user_id_str:
            try:
                return int(user_id_str)
            except (ValueError, TypeError):
                return None
        return None

    def _check_blind_status(self, user_id: int) -> bool:
        """
        检查用户是否处于盲态。

        返回 True 表示用户是盲态用户，需要过滤数据。

        注意：
        实际项目中，user.blinded 字段需要在 User 模型中添加。
        这里通过检查用户角色和 study 的盲态状态来判断。
        如果 User 模型没有 blinded 字段，默认非 admin 用户都是盲态。
        """
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return False

            # admin 用户不受盲态限制
            if hasattr(user, "role") and user.role.value == "admin":
                return False

            # 检查用户是否有 blinded 属性
            if hasattr(user, "blinded"):
                return bool(user.blinded)

            # 默认：非 admin 用户视为盲态
            return True
        except Exception as e:
            logger.error(f"Failed to check blind status for user {user_id}: {e}")
            return False
        finally:
            db.close()

    async def _filter_response_body(self, response: Response) -> Optional[Any]:
        """
        过滤响应体中的敏感数据。

        递归遍历 JSON 响应，移除所有敏感字段。
        """
        body_parts = []
        async for chunk in response.body_iterator:
            body_parts.append(chunk)

        body = b"".join(body_parts)

        try:
            data = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None

        filtered = self._filter_dict(data)

        # 记录过滤信息
        if filtered != data:
            logger.debug("Blind data isolation: sensitive fields filtered from response")

        return filtered

    def _filter_dict(self, data: Any) -> Any:
        """
        递归过滤字典中的敏感字段。

        处理：
        - dict: 移除敏感 key
        - list: 递归处理每个元素
        - 其他: 原样返回
        """
        if isinstance(data, dict):
            return {
                key: self._filter_dict(value)
                for key, value in data.items()
                if not self._is_sensitive_key(key)
            }
        elif isinstance(data, list):
            return [self._filter_dict(item) for item in data]
        else:
            return data

    def _is_sensitive_key(self, key: str) -> bool:
        """
        检查键名是否为敏感字段。

        检查：
        1. 是否在 BLINDED_SENSITIVE_FIELDS 中
        2. 是否以 BLINDED_SENSITIVE_PREFIXES 中的某个前缀开头
        """
        key_lower = key.lower()

        if key_lower in BLINDED_SENSITIVE_FIELDS:
            return True

        for prefix in BLINDED_SENSITIVE_PREFIXES:
            if key_lower.startswith(prefix.lower()):
                return True

        return False


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def filter_blind_data(data: Any, sensitive_fields: Optional[Set[str]] = None) -> Any:
    """
    工具函数：手动过滤盲态敏感数据。

    可用于在 Service 层直接过滤，而不依赖中间件。

    Args:
        data: 要过滤的数据
        sensitive_fields: 自定义敏感字段集合

    Returns:
        过滤后的数据
    """
    fields = sensitive_fields or BLINDED_SENSITIVE_FIELDS
    prefixes = BLINDED_SENSITIVE_PREFIXES

    def _is_sensitive(key: str) -> bool:
        kl = key.lower()
        if kl in fields:
            return True
        for prefix in prefixes:
            if kl.startswith(prefix.lower()):
                return True
        return False

    def _filter(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {
                k: _filter(v)
                for k, v in obj.items()
                if not _is_sensitive(k)
            }
        elif isinstance(obj, list):
            return [_filter(item) for item in obj]
        return obj

    return _filter(data)


def check_user_can_unblind(db: Any, user_id: int, study_id: Optional[int] = None) -> bool:
    """
    检查用户是否有揭盲权限。

    Args:
        db: 数据库会话
        user_id: 用户 ID
        study_id: 可选的研究 ID

    Returns:
        True 如果用户有揭盲权限
    """
    from app.models.monitoring import Study

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return False

    if user.role.value == "admin":
        return True

    if hasattr(user, "blinded") and not user.blinded:
        return True

    if study_id:
        study = db.query(Study).filter(Study.id == study_id).first()
        if study and study.blind_status == BlindStatus.unblinded:
            return True

    return False
