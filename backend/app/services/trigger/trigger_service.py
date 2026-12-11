"""
Trigger Engine Service.

提供完整的触发器引擎实现

核心组件:
- TriggerService: 触发器 CRUD + 启用/禁用
- TriggerCompiler: 6 种 pattern 编译器（cron/webhook/content_match/timer/scheduled/manual）
- TriggerRuntime: 触发器运行时，负责监听事件并触发工作流
- EventGovernor: 事件治理（去重/per-trigger 限速/递归保护/fail-closed）

Pattern 类型说明:
- cron: 定时触发，使用 Cron 表达式（依赖 APScheduler）
- webhook: HTTP 事件触发，接收外部 HTTP 请求
- content_match: 内容匹配触发，基于正则表达式匹配内容
- timer: 定时器触发，倒计时后触发
- scheduled: 计划任务触发，指定时间点触发
- manual: 手动触发，由用户主动触发

事件治理策略:
- 幂等性: 基于 eventId/idempotency_key 去重
- 限速: 滑动窗口算法，per-trigger 限速
- 递归保护: 防止 A→B→A 的循环触发
- fail-closed: 未知 pattern 类型默认拒绝处理

注意: APScheduler 需要安装（pip install apscheduler），不在当前 requirements.txt 中。
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Deque, Dict, List, Optional, Set, Tuple

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.trigger import (
    Trigger,
    TriggerEvent,
    PatternType,
    EventStatus,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────

DEFAULT_RATE_LIMIT_WINDOW_SECONDS = 60
DEFAULT_RATE_LIMIT_MAX_EVENTS = 100
DEFAULT_DEDUP_TTL_SECONDS = 300
DEFAULT_RECURSION_MAX_DEPTH = 5
DEFAULT_CLEANUP_INTERVAL_SECONDS = 3600


# ──────────────────────────────────────────────
# Exceptions
# ──────────────────────────────────────────────


class TriggerError(Exception):
    """触发器引擎基础异常。"""


class TriggerCompilationError(TriggerError):
    """触发器编译失败。"""


class TriggerExecutionError(TriggerError):
    """触发器执行失败。"""


class EventGovernanceError(TriggerError):
    """事件治理失败。"""


class PatternNotSupportedError(TriggerCompilationError):
    """不支持的 pattern 类型。"""


class RateLimitExceededError(EventGovernanceError):
    """触发器事件限速超限。"""


class DuplicateEventError(EventGovernanceError):
    """重复事件（已被去重）。"""


class RecursionDetectedError(EventGovernanceError):
    """检测到递归触发。"""


# ──────────────────────────────────────────────
# Data Classes
# ──────────────────────────────────────────────


@dataclass
class CompiledTrigger:
    """
    编译后的触发器。

    包含已验证和解析的触发器配置，可直接用于运行时执行。
    """
    id: int
    name: str
    pattern_type: PatternType
    pattern_config: Dict[str, Any]
    target_workflow_id: Optional[int]
    target_agent_id: Optional[str]
    enabled: bool

    cron_expression: Optional[str] = None
    cron_timezone: Optional[str] = None
    webhook_path: Optional[str] = None
    webhook_secret: Optional[str] = None
    webhook_methods: List[str] = field(default_factory=list)
    content_field: Optional[str] = None
    content_pattern: Optional[str] = None
    content_case_sensitive: bool = False
    timer_delay_seconds: Optional[int] = None
    scheduled_run_at: Optional[datetime] = None
    compiled_regex: Optional[re.Pattern] = None

    def __post_init__(self) -> None:
        if isinstance(self.pattern_config, str):
            try:
                self.pattern_config = json.loads(self.pattern_config)
            except (json.JSONDecodeError, TypeError):
                self.pattern_config = {}


@dataclass
class TriggerEventContext:
    """
    触发事件上下文。

    携带事件执行所需的完整上下文信息。
    """
    event_id: int
    trigger_id: int
    event_type: str
    idempotency_key: Optional[str]
    payload: Dict[str, Any]
    created_at: datetime
    trigger: Optional[CompiledTrigger] = None
    recursion_depth: int = 0
    parent_event_id: Optional[int] = None


# ──────────────────────────────────────────────
# TriggerService
# ──────────────────────────────────────────────


class TriggerService:
    """
    触发器服务。

    提供触发器的完整 CRUD 操作和启用/禁用管理。

    功能:
    - 创建/读取/更新/删除触发器
    - 启用/禁用触发器
    - 按类型/状态查询触发器
    - 验证 trigger pattern_config 格式
    """

    VALID_PATTERN_CONFIGS: Dict[PatternType, Set[str]] = {
        PatternType.cron: {"expression", "timezone"},
        PatternType.webhook: {"path", "secret", "allowed_methods"},
        PatternType.content_match: {"field", "pattern", "case_sensitive"},
        PatternType.timer: {"delay_seconds"},
        PatternType.scheduled: {"run_at"},
        PatternType.manual: set(),
    }

    def __init__(self, db_session: Session) -> None:
        """
        初始化触发器服务。

        Args:
            db_session: SQLAlchemy 数据库会话
        """
        self._db = db_session

    def create_trigger(
        self,
        name: str,
        pattern_type: PatternType,
        pattern_config: Dict[str, Any],
        target_workflow_id: Optional[int] = None,
        target_agent_id: Optional[str] = None,
        description: Optional[str] = None,
        enabled: bool = True,
    ) -> Trigger:
        """
        创建新触发器。

        Args:
            name: 触发器名称
            pattern_type: 触发器模式类型
            pattern_config: 触发器配置字典
            target_workflow_id: 目标工作流 ID
            target_agent_id: 目标 Agent ID
            description: 触发器描述
            enabled: 是否启用

        Returns:
            创建的触发器对象

        Raises:
            TriggerCompilationError: pattern_config 验证失败
        """
        self._validate_pattern_config(pattern_type, pattern_config)

        trigger = Trigger(
            name=name,
            description=description,
            pattern_type=pattern_type,
            pattern_config=json.dumps(pattern_config, ensure_ascii=False),
            target_workflow_id=target_workflow_id,
            target_agent_id=target_agent_id,
            enabled=enabled,
        )
        self._db.add(trigger)
        self._db.flush()
        logger.info(f"Created trigger: id={trigger.id}, name='{name}', pattern_type={pattern_type}")
        return trigger

    def get_trigger(self, trigger_id: int) -> Optional[Trigger]:
        """
        根据 ID 获取触发器。

        Args:
            trigger_id: 触发器 ID

        Returns:
            触发器对象，不存在则返回 None
        """
        return self._db.get(Trigger, trigger_id)

    def list_triggers(
        self,
        pattern_type: Optional[PatternType] = None,
        enabled: Optional[bool] = None,
        target_workflow_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[Trigger], int]:
        """
        分页查询触发器列表。

        Args:
            pattern_type: 按模式类型过滤
            enabled: 按启用状态过滤
            target_workflow_id: 按目标工作流过滤
            page: 页码（从 1 开始）
            page_size: 每页数量

        Returns:
            (触发器列表, 总数)
        """
        stmt = select(Trigger)

        if pattern_type is not None:
            stmt = stmt.where(Trigger.pattern_type == pattern_type)
        if enabled is not None:
            stmt = stmt.where(Trigger.enabled == enabled)
        if target_workflow_id is not None:
            stmt = stmt.where(Trigger.target_workflow_id == target_workflow_id)

        stmt_count = stmt.with_only_columns(func.count(Trigger.id))
        total = self._db.execute(stmt_count).scalar() or 0

        stmt = stmt.order_by(Trigger.created_at.desc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        triggers = self._db.execute(stmt).scalars().all()
        return list(triggers), total

    def update_trigger(
        self,
        trigger_id: int,
        name: Optional[str] = None,
        description: Optional[str] = None,
        pattern_type: Optional[PatternType] = None,
        pattern_config: Optional[Dict[str, Any]] = None,
        target_workflow_id: Optional[int] = None,
        target_agent_id: Optional[str] = None,
    ) -> Optional[Trigger]:
        """
        更新触发器。

        Args:
            trigger_id: 触发器 ID
            name: 新名称
            description: 新描述
            pattern_type: 新模式类型
            pattern_config: 新配置
            target_workflow_id: 新目标工作流 ID
            target_agent_id: 新目标 Agent ID

        Returns:
            更新后的触发器对象，不存在则返回 None

        Raises:
            TriggerCompilationError: pattern_config 验证失败
        """
        trigger = self.get_trigger(trigger_id)
        if trigger is None:
            return None

        if name is not None:
            trigger.name = name
        if description is not None:
            trigger.description = description
        if pattern_type is not None:
            trigger.pattern_type = pattern_type
        if pattern_config is not None:
            self._validate_pattern_config(pattern_type or trigger.pattern_type, pattern_config)
            trigger.pattern_config = json.dumps(pattern_config, ensure_ascii=False)
        if target_workflow_id is not None:
            trigger.target_workflow_id = target_workflow_id
        if target_agent_id is not None:
            trigger.target_agent_id = target_agent_id

        self._db.flush()
        return trigger

    def delete_trigger(self, trigger_id: int) -> bool:
        """
        删除触发器（硬删除，同时删除关联事件）。

        Args:
            trigger_id: 触发器 ID

        Returns:
            是否删除成功
        """
        trigger = self.get_trigger(trigger_id)
        if trigger is None:
            return False

        self._db.delete(trigger)
        self._db.flush()
        logger.info(f"Deleted trigger: id={trigger_id}")
        return True

    def enable_trigger(self, trigger_id: int) -> Optional[Trigger]:
        """
        启用触发器。

        Args:
            trigger_id: 触发器 ID

        Returns:
            更新后的触发器对象，不存在则返回 None
        """
        trigger = self.get_trigger(trigger_id)
        if trigger is None:
            return None

        trigger.enabled = True
        self._db.flush()
        logger.info(f"Enabled trigger: id={trigger_id}")
        return trigger

    def disable_trigger(self, trigger_id: int) -> Optional[Trigger]:
        """
        禁用触发器。

        Args:
            trigger_id: 触发器 ID

        Returns:
            更新后的触发器对象，不存在则返回 None
        """
        trigger = self.get_trigger(trigger_id)
        if trigger is None:
            return None

        trigger.enabled = False
        self._db.flush()
        logger.info(f"Disabled trigger: id={trigger_id}")
        return trigger

    def list_enabled_triggers(
        self, pattern_type: Optional[PatternType] = None
    ) -> List[Trigger]:
        """
        获取所有启用的触发器。

        Args:
            pattern_type: 按模式类型过滤

        Returns:
            启用的触发器列表
        """
        stmt = select(Trigger).where(Trigger.enabled == True)
        if pattern_type is not None:
            stmt = stmt.where(Trigger.pattern_type == pattern_type)
        stmt = stmt.order_by(Trigger.created_at.desc())
        return list(self._db.execute(stmt).scalars().all())

    def get_trigger_events(
        self,
        trigger_id: int,
        status: Optional[EventStatus] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[TriggerEvent], int]:
        """
        分页查询触发器事件列表。

        Args:
            trigger_id: 触发器 ID
            status: 按状态过滤
            page: 页码
            page_size: 每页数量

        Returns:
            (事件列表, 总数)
        """
        stmt = select(TriggerEvent).where(TriggerEvent.trigger_id == trigger_id)

        if status is not None:
            stmt = stmt.where(TriggerEvent.status == status)

        stmt_count = stmt.with_only_columns(func.count(TriggerEvent.id))
        total = self._db.execute(stmt_count).scalar() or 0

        stmt = stmt.order_by(TriggerEvent.created_at.desc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        events = self._db.execute(stmt).scalars().all()
        return list(events), total

    def _validate_pattern_config(
        self, pattern_type: PatternType, pattern_config: Dict[str, Any]
    ) -> None:
        """
        验证 pattern_config 格式。

        Args:
            pattern_type: 模式类型
            pattern_config: 配置字典

        Raises:
            TriggerCompilationError: 验证失败
        """
        allowed_keys = self.VALID_PATTERN_CONFIGS.get(pattern_type)
        if allowed_keys is None:
            raise TriggerCompilationError(f"不支持的 pattern 类型: {pattern_type}")

        if not isinstance(pattern_config, dict):
            raise TriggerCompilationError("pattern_config 必须是字典")

        if pattern_type == PatternType.cron:
            self._validate_cron_config(pattern_config)
        elif pattern_type == PatternType.webhook:
            self._validate_webhook_config(pattern_config)
        elif pattern_type == PatternType.content_match:
            self._validate_content_match_config(pattern_config)
        elif pattern_type == PatternType.timer:
            self._validate_timer_config(pattern_config)
        elif pattern_type == PatternType.scheduled:
            self._validate_scheduled_config(pattern_config)

    def _validate_cron_config(self, config: Dict[str, Any]) -> None:
        """验证 cron 配置。"""
        if "expression" not in config:
            raise TriggerCompilationError("cron 类型必须包含 'expression' 字段")
        expression = config["expression"]
        if not isinstance(expression, str) or len(expression.strip()) == 0:
            raise TriggerCompilationError("cron expression 必须是非空字符串")

        parts = expression.strip().split()
        if len(parts) not in (5, 6):
            raise TriggerCompilationError(
                f"cron expression 格式错误，应为 5 或 6 个字段: {expression}"
            )

    def _validate_webhook_config(self, config: Dict[str, Any]) -> None:
        """验证 webhook 配置。"""
        if "path" not in config:
            raise TriggerCompilationError("webhook 类型必须包含 'path' 字段")
        path = config["path"]
        if not isinstance(path, str) or not path.startswith("/"):
            raise TriggerCompilationError("webhook path 必须以 '/' 开头")

    def _validate_content_match_config(self, config: Dict[str, Any]) -> None:
        """验证 content_match 配置。"""
        if "field" not in config:
            raise TriggerCompilationError("content_match 类型必须包含 'field' 字段")
        if "pattern" not in config:
            raise TriggerCompilationError("content_match 类型必须包含 'pattern' 字段")

        try:
            re.compile(config["pattern"])
        except re.error as e:
            raise TriggerCompilationError(f"content_match pattern 正则表达式无效: {e}") from e

    def _validate_timer_config(self, config: Dict[str, Any]) -> None:
        """验证 timer 配置。"""
        if "delay_seconds" not in config:
            raise TriggerCompilationError("timer 类型必须包含 'delay_seconds' 字段")
        delay = config["delay_seconds"]
        if not isinstance(delay, (int, float)) or delay <= 0:
            raise TriggerCompilationError("delay_seconds 必须是正数")

    def _validate_scheduled_config(self, config: Dict[str, Any]) -> None:
        """验证 scheduled 配置。"""
        if "run_at" not in config:
            raise TriggerCompilationError("scheduled 类型必须包含 'run_at' 字段")
        run_at = config["run_at"]
        if isinstance(run_at, str):
            try:
                datetime.fromisoformat(run_at.replace("Z", "+00:00"))
            except ValueError as e:
                raise TriggerCompilationError(f"run_at 时间格式无效: {e}") from e


# ──────────────────────────────────────────────
# TriggerCompiler
# ──────────────────────────────────────────────


class TriggerCompiler:
    """
    触发器编译器。

    将 Trigger 模型编译为 CompiledTrigger，验证并解析 pattern_config。

    支持 6 种 pattern 类型:
    - cron: 解析 Cron 表达式和时区
    - webhook: 解析 webhook 路径、密钥和允许的方法
    - content_match: 编译正则表达式
    - timer: 解析延迟秒数
    - scheduled: 解析计划执行时间
    - manual: 无特殊配置
    """

    def compile(self, trigger: Trigger) -> CompiledTrigger:
        """
        编译 Trigger 为 CompiledTrigger。

        Args:
            trigger: Trigger ORM 对象

        Returns:
            编译后的触发器

        Raises:
            TriggerCompilationError: 编译失败
            PatternNotSupportedError: 不支持的 pattern 类型
        """
        pattern_config = self._parse_pattern_config(trigger.pattern_config)

        compiled = CompiledTrigger(
            id=trigger.id,
            name=trigger.name,
            pattern_type=trigger.pattern_type,
            pattern_config=pattern_config,
            target_workflow_id=trigger.target_workflow_id,
            target_agent_id=trigger.target_agent_id,
            enabled=trigger.enabled,
        )

        if trigger.pattern_type == PatternType.cron:
            self._compile_cron(compiled, pattern_config)
        elif trigger.pattern_type == PatternType.webhook:
            self._compile_webhook(compiled, pattern_config)
        elif trigger.pattern_type == PatternType.content_match:
            self._compile_content_match(compiled, pattern_config)
        elif trigger.pattern_type == PatternType.timer:
            self._compile_timer(compiled, pattern_config)
        elif trigger.pattern_type == PatternType.scheduled:
            self._compile_scheduled(compiled, pattern_config)
        elif trigger.pattern_type == PatternType.manual:
            self._compile_manual(compiled, pattern_config)
        else:
            raise PatternNotSupportedError(f"不支持的 pattern 类型: {trigger.pattern_type}")

        return compiled

    def compile_many(self, triggers: List[Trigger]) -> List[CompiledTrigger]:
        """
        批量编译触发器。

        Args:
            triggers: Trigger ORM 对象列表

        Returns:
            编译后的触发器列表（跳过编译失败的）
        """
        compiled_list = []
        for trigger in triggers:
            try:
                compiled = self.compile(trigger)
                compiled_list.append(compiled)
            except TriggerCompilationError as e:
                logger.warning(f"Failed to compile trigger id={trigger.id}: {e}")
        return compiled_list

    def _parse_pattern_config(self, pattern_config: Any) -> Dict[str, Any]:
        """解析 pattern_config（支持字符串和字典）。"""
        if isinstance(pattern_config, str):
            try:
                return json.loads(pattern_config)
            except (json.JSONDecodeError, TypeError):
                return {}
        elif isinstance(pattern_config, dict):
            return pattern_config
        return {}

    def _compile_cron(self, compiled: CompiledTrigger, config: Dict[str, Any]) -> None:
        """编译 cron pattern。"""
        compiled.cron_expression = config.get("expression", "").strip()
        compiled.cron_timezone = config.get("timezone", "UTC")

        if not compiled.cron_expression:
            raise TriggerCompilationError("cron expression 不能为空")

    def _compile_webhook(self, compiled: CompiledTrigger, config: Dict[str, Any]) -> None:
        """编译 webhook pattern。"""
        compiled.webhook_path = config.get("path", "").strip()
        compiled.webhook_secret = config.get("secret")
        compiled.webhook_methods = config.get("allowed_methods", ["POST"])

        if not compiled.webhook_path:
            raise TriggerCompilationError("webhook path 不能为空")
        if not compiled.webhook_path.startswith("/"):
            compiled.webhook_path = "/" + compiled.webhook_path

    def _compile_content_match(self, compiled: CompiledTrigger, config: Dict[str, Any]) -> None:
        """编译 content_match pattern。"""
        compiled.content_field = config.get("field", "")
        compiled.content_pattern = config.get("pattern", "")
        compiled.content_case_sensitive = config.get("case_sensitive", False)

        if not compiled.content_field:
            raise TriggerCompilationError("content_match field 不能为空")
        if not compiled.content_pattern:
            raise TriggerCompilationError("content_match pattern 不能为空")

        flags = 0 if compiled.content_case_sensitive else re.IGNORECASE
        try:
            compiled.compiled_regex = re.compile(compiled.content_pattern, flags)
        except re.error as e:
            raise TriggerCompilationError(f"content_match 正则表达式编译失败: {e}") from e

    def _compile_timer(self, compiled: CompiledTrigger, config: Dict[str, Any]) -> None:
        """编译 timer pattern。"""
        delay = config.get("delay_seconds", 0)
        if not isinstance(delay, (int, float)) or delay <= 0:
            raise TriggerCompilationError("timer delay_seconds 必须是正数")
        compiled.timer_delay_seconds = int(delay)

    def _compile_scheduled(self, compiled: CompiledTrigger, config: Dict[str, Any]) -> None:
        """编译 scheduled pattern。"""
        run_at = config.get("run_at")
        if not run_at:
            raise TriggerCompilationError("scheduled run_at 不能为空")

        if isinstance(run_at, str):
            try:
                compiled.scheduled_run_at = datetime.fromisoformat(
                    run_at.replace("Z", "+00:00")
                )
            except ValueError as e:
                raise TriggerCompilationError(f"scheduled run_at 时间格式无效: {e}") from e
        elif isinstance(run_at, datetime):
            compiled.scheduled_run_at = run_at
        else:
            raise TriggerCompilationError("scheduled run_at 必须是 ISO 格式字符串或 datetime 对象")

    def _compile_manual(self, compiled: CompiledTrigger, config: Dict[str, Any]) -> None:
        """编译 manual pattern（无特殊配置）。"""
        pass


# ──────────────────────────────────────────────
# EventGovernor
# ──────────────────────────────────────────────


class EventGovernor:
    """
    事件治理器。

    提供触发器事件的全局治理策略:
    - 幂等去重: 基于 eventId/idempotency_key 的滑动窗口去重
    - per-trigger 限速: 每个触发器独立滑动窗口限速
    - 递归保护: 检测并阻止 A→B→A 的循环触发链
    - fail-closed: 未知 pattern 类型默认拒绝处理

    支持两种后端:
    - memory: 使用内存字典和双端队列（默认，适合单机）
    - redis: 使用 Redis（适合分布式，需要额外配置）
    """

    def __init__(
        self,
        backend: str = "memory",
        redis_client: Optional[Any] = None,
        rate_limit_window: int = DEFAULT_RATE_LIMIT_WINDOW_SECONDS,
        rate_limit_max_events: int = DEFAULT_RATE_LIMIT_MAX_EVENTS,
        dedup_ttl: int = DEFAULT_DEDUP_TTL_SECONDS,
        recursion_max_depth: int = DEFAULT_RECURSION_MAX_DEPTH,
    ) -> None:
        """
        初始化事件治理器。

        Args:
            backend: 后端类型 ("memory" 或 "redis")
            redis_client: Redis 客户端实例（backend="redis" 时必需）
            rate_limit_window: 限速滑动窗口大小（秒）
            rate_limit_max_events: 窗口内最大事件数
            dedup_ttl: 去重记录 TTL（秒）
            recursion_max_depth: 递归保护最大深度
        """
        self._backend = backend
        self._redis = redis_client
        self._rate_limit_window = rate_limit_window
        self._rate_limit_max_events = rate_limit_max_events
        self._dedup_ttl = dedup_ttl
        self._recursion_max_depth = recursion_max_depth

        if backend == "memory":
            self._seen_events: Dict[str, float] = {}
            self._rate_limit_windows: Dict[int, Deque[float]] = defaultdict(deque)
            self._recursion_stack: Dict[int, List[int]] = defaultdict(list)
            self._last_cleanup = time.time()

    def check_idempotency(
        self, trigger_id: int, idempotency_key: Optional[str], event_id: int
    ) -> bool:
        """
        检查事件是否重复（幂等性检查）。

        Args:
            trigger_id: 触发器 ID
            idempotency_key: 幂等键
            event_id: 事件 ID

        Returns:
            True 表示是新事件（允许处理），False 表示重复事件（应跳过）

        Raises:
            DuplicateEventError: 重复事件
        """
        key = self._build_idempotency_key(trigger_id, idempotency_key, event_id)
        now = time.time()

        if self._backend == "redis" and self._redis:
            return self._check_idempotency_redis(key, now)
        else:
            return self._check_idempotency_memory(key, now)

    def check_rate_limit(self, trigger_id: int) -> bool:
        """
        检查触发器是否超过限速。

        Args:
            trigger_id: 触发器 ID

        Returns:
            True 表示未超限（允许处理），False 表示超限（应跳过）

        Raises:
            RateLimitExceededError: 限速超限
        """
        now = time.time()

        if self._backend == "redis" and self._redis:
            return self._check_rate_limit_redis(trigger_id, now)
        else:
            return self._check_rate_limit_memory(trigger_id, now)

    def check_recursion(
        self, trigger_id: int, parent_event_id: Optional[int] = None
    ) -> bool:
        """
        检查是否存在递归触发。

        检测 A→B→A 模式的循环触发链。

        Args:
            trigger_id: 当前触发器 ID
            parent_event_id: 父事件 ID（用于追踪触发链）

        Returns:
            True 表示无递归（允许处理），False 表示检测到递归（应阻止）

        Raises:
            RecursionDetectedError: 检测到递归触发
        """
        if self._backend == "redis" and self._redis:
            return self._check_recursion_redis(trigger_id, parent_event_id)
        else:
            return self._check_recursion_memory(trigger_id, parent_event_id)

    def check_fail_closed(self, pattern_type: PatternType) -> bool:
        """
        检查未知 pattern 类型是否应 fail-closed。

        Args:
            pattern_type: 模式类型

        Returns:
            True 表示已知类型（允许处理），False 表示未知类型（应拒绝）

        Raises:
            PatternNotSupportedError: 未知 pattern 类型
        """
        known_types = {
            PatternType.cron,
            PatternType.webhook,
            PatternType.content_match,
            PatternType.timer,
            PatternType.scheduled,
            PatternType.manual,
        }

        if pattern_type not in known_types:
            logger.warning(f"Unknown pattern type: {pattern_type}, fail-closed")
            return False
        return True

    def record_event(
        self,
        trigger_id: int,
        event_id: int,
        idempotency_key: Optional[str] = None,
        parent_event_id: Optional[int] = None,
    ) -> None:
        """
        记录已处理的事件（更新治理状态）。

        Args:
            trigger_id: 触发器 ID
            event_id: 事件 ID
            idempotency_key: 幂等键
            parent_event_id: 父事件 ID
        """
        now = time.time()
        key = self._build_idempotency_key(trigger_id, idempotency_key, event_id)

        if self._backend == "redis" and self._redis:
            self._record_event_redis(key, trigger_id, now, parent_event_id)
        else:
            self._record_event_memory(key, trigger_id, now, parent_event_id)

    def cleanup_expired(self) -> int:
        """
        清理过期的治理数据。

        Returns:
            清理的记录数
        """
        now = time.time()
        cleaned = 0

        if self._backend == "memory":
            if now - self._last_cleanup < DEFAULT_CLEANUP_INTERVAL_SECONDS:
                return 0

            expired_keys = [
                k for k, ts in self._seen_events.items()
                if now - ts > self._dedup_ttl
            ]
            for key in expired_keys:
                del self._seen_events[key]
                cleaned += 1

            for trigger_id in list(self._rate_limit_windows.keys()):
                window = self._rate_limit_windows[trigger_id]
                cutoff = now - self._rate_limit_window
                while window and window[0] < cutoff:
                    window.popleft()
                if not window:
                    del self._rate_limit_windows[trigger_id]

            for trigger_id in list(self._recursion_stack.keys()):
                if not self._recursion_stack[trigger_id]:
                    del self._recursion_stack[trigger_id]

            self._last_cleanup = now

        return cleaned

    def _build_idempotency_key(
        self, trigger_id: int, idempotency_key: Optional[str], event_id: int
    ) -> str:
        """构建幂等键。"""
        if idempotency_key:
            return f"trigger:{trigger_id}:idem:{idempotency_key}"
        return f"trigger:{trigger_id}:event:{event_id}"

    def _check_idempotency_memory(self, key: str, now: float) -> bool:
        """内存后端幂等检查。"""
        self._cleanup_expired_seen_events(now)

        if key in self._seen_events:
            logger.info(f"Duplicate event detected: key={key}")
            return False

        self._seen_events[key] = now
        return True

    def _check_idempotency_redis(self, key: str, now: float) -> bool:
        """Redis 后端幂等检查。"""
        try:
            result = self._redis.set(key, str(now), nx=True, ex=self._dedup_ttl)
            if not result:
                logger.info(f"Duplicate event detected: key={key}")
                return False
            return True
        except Exception as e:
            logger.error(f"Redis idempotency check failed: {e}")
            return True

    def _cleanup_expired_seen_events(self, now: float) -> None:
        """清理过期的 seen_events。"""
        cutoff = now - self._dedup_ttl
        expired = [k for k, ts in self._seen_events.items() if ts < cutoff]
        for key in expired:
            del self._seen_events[key]

    def _check_rate_limit_memory(self, trigger_id: int, now: float) -> bool:
        """内存后端限速检查。"""
        window = self._rate_limit_windows[trigger_id]
        cutoff = now - self._rate_limit_window

        while window and window[0] < cutoff:
            window.popleft()

        if len(window) >= self._rate_limit_max_events:
            logger.warning(
                f"Rate limit exceeded: trigger_id={trigger_id}, "
                f"count={len(window)}, max={self._rate_limit_max_events}"
            )
            return False

        window.append(now)
        return True

    def _check_rate_limit_redis(self, trigger_id: int, now: float) -> bool:
        """Redis 后端限速检查。"""
        try:
            key = f"rate_limit:trigger:{trigger_id}"
            pipe = self._redis.pipeline()
            cutoff = now - self._rate_limit_window

            pipe.zremrangebyscore(key, 0, cutoff)
            pipe.zcard(key)
            pipe.zadd(key, {str(now): now})
            pipe.expire(key, self._rate_limit_window)

            results = pipe.execute()
            count = results[1]

            if count >= self._rate_limit_max_events:
                logger.warning(
                    f"Rate limit exceeded (redis): trigger_id={trigger_id}, "
                    f"count={count}, max={self._rate_limit_max_events}"
                )
                return False

            return True
        except Exception as e:
            logger.error(f"Redis rate limit check failed: {e}")
            return True

    def _check_recursion_memory(
        self, trigger_id: int, parent_event_id: Optional[int] = None
    ) -> bool:
        """内存后端递归检查。"""
        if parent_event_id is None:
            return True

        stack = self._recursion_stack.get(parent_event_id, [])

        if trigger_id in stack:
            logger.warning(
                f"Recursion detected: trigger_id={trigger_id} already in stack {stack}"
            )
            return False

        if len(stack) >= self._recursion_max_depth:
            logger.warning(
                f"Recursion depth exceeded: trigger_id={trigger_id}, "
                f"depth={len(stack)}, max={self._recursion_max_depth}"
            )
            return False

        return True

    def _check_recursion_redis(
        self, trigger_id: int, parent_event_id: Optional[int] = None
    ) -> bool:
        """Redis 后端递归检查。"""
        if parent_event_id is None:
            return True

        try:
            key = f"recursion:parent:{parent_event_id}"
            stack_raw = self._redis.get(key)

            if stack_raw:
                stack = json.loads(stack_raw)
                if trigger_id in stack:
                    logger.warning(
                        f"Recursion detected (redis): trigger_id={trigger_id}"
                    )
                    return False
                if len(stack) >= self._recursion_max_depth:
                    logger.warning(
                        f"Recursion depth exceeded (redis): trigger_id={trigger_id}"
                    )
                    return False

            return True
        except Exception as e:
            logger.error(f"Redis recursion check failed: {e}")
            return True

    def _record_event_memory(
        self,
        key: str,
        trigger_id: int,
        now: float,
        parent_event_id: Optional[int] = None,
    ) -> None:
        """内存后端记录事件。"""
        self._seen_events[key] = now

        if parent_event_id is not None:
            stack = self._recursion_stack.setdefault(parent_event_id, [])
            stack.append(trigger_id)

    def _record_event_redis(
        self,
        key: str,
        trigger_id: int,
        now: float,
        parent_event_id: Optional[int] = None,
    ) -> None:
        """Redis 后端记录事件。"""
        try:
            self._redis.set(key, str(now), ex=self._dedup_ttl)

            if parent_event_id is not None:
                stack_key = f"recursion:parent:{parent_event_id}"
                stack_raw = self._redis.get(stack_key)
                stack = json.loads(stack_raw) if stack_raw else []
                stack.append(trigger_id)
                self._redis.set(stack_key, json.dumps(stack), ex=self._dedup_ttl)
        except Exception as e:
            logger.error(f"Redis record event failed: {e}")


# ──────────────────────────────────────────────
# TriggerRuntime
# ──────────────────────────────────────────────


class TriggerRuntime:
    """
    触发器运行时。

    负责监听事件并触发工作流。

    功能:
    - 注册触发器并启动调度（cron/scheduled/timer）
    - 处理 webhook 事件
    - 处理 content_match 事件
    - 处理 manual 事件
    - 与 EventGovernor 协作进行事件治理
    - 触发目标工作流执行

    注意: APScheduler 需要安装（pip install apscheduler）。
    如果未安装，cron 调度将不可用，但其他模式仍可正常工作。
    """

    def __init__(
        self,
        governor: Optional[EventGovernor] = None,
        workflow_runner: Optional[Any] = None,
        on_workflow_triggered: Optional[Callable[[int, Dict[str, Any]], Any]] = None,
    ) -> None:
        """
        初始化触发器运行时。

        Args:
            governor: 事件治理器，默认创建新的内存治理器
            workflow_runner: 工作流运行器（WorkflowRunner 实例），用于执行工作流
            on_workflow_triggered: 工作流触发回调，签名为 (workflow_id, payload) -> Any
        """
        self._governor = governor or EventGovernor()
        self._workflow_runner = workflow_runner
        self._on_workflow_triggered = on_workflow_triggered
        self._compiled_triggers: Dict[int, CompiledTrigger] = {}
        self._scheduler_started = False

        self._try_init_scheduler()

    def register_trigger(self, compiled: CompiledTrigger) -> None:
        """
        注册触发器到运行时。

        Args:
            compiled: 编译后的触发器
        """
        self._compiled_triggers[compiled.id] = compiled
        self._schedule_trigger(compiled)
        logger.info(f"Registered trigger: id={compiled.id}, name='{compiled.name}'")

    def unregister_trigger(self, trigger_id: int) -> bool:
        """
        注销触发器。

        Args:
            trigger_id: 触发器 ID

        Returns:
            是否成功注销
        """
        if trigger_id in self._compiled_triggers:
            compiled = self._compiled_triggers.pop(trigger_id)
            self._unschedule_trigger(compiled)
            logger.info(f"Unregistered trigger: id={trigger_id}")
            return True
        return False

    def handle_webhook_event(
        self,
        trigger_id: int,
        path: str,
        method: str,
        payload: Dict[str, Any],
        secret: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        parent_event_id: Optional[int] = None,
    ) -> Optional[TriggerEventContext]:
        """
        处理 webhook 事件。

        Args:
            trigger_id: 触发器 ID
            path: webhook 路径
            method: HTTP 方法
            payload: 请求 payload
            secret: webhook 密钥（用于验证）
            idempotency_key: 幂等键
            parent_event_id: 父事件 ID

        Returns:
            事件上下文（如果触发成功），否则返回 None
        """
        compiled = self._compiled_triggers.get(trigger_id)
        if not compiled or compiled.pattern_type != PatternType.webhook:
            logger.warning(f"Trigger {trigger_id} not found or not webhook type")
            return None

        if compiled.webhook_path != path:
            logger.warning(f"Webhook path mismatch: expected={compiled.webhook_path}, got={path}")
            return None

        if method not in compiled.webhook_methods:
            logger.warning(f"Webhook method not allowed: {method}")
            return None

        if secret and compiled.webhook_secret:
            if secret != compiled.webhook_secret:
                logger.warning("Webhook secret verification failed")
                return None

        return self._process_event(
            trigger_id=trigger_id,
            event_type="webhook",
            payload=payload,
            idempotency_key=idempotency_key,
            parent_event_id=parent_event_id,
        )

    def handle_content_match_event(
        self,
        trigger_id: int,
        content: Dict[str, Any],
        idempotency_key: Optional[str] = None,
        parent_event_id: Optional[int] = None,
    ) -> Optional[TriggerEventContext]:
        """
        处理 content_match 事件。

        检查内容是否匹配触发器的正则表达式。

        Args:
            trigger_id: 触发器 ID
            content: 待匹配的内容字典
            idempotency_key: 幂等键
            parent_event_id: 父事件 ID

        Returns:
            事件上下文（如果匹配成功），否则返回 None
        """
        compiled = self._compiled_triggers.get(trigger_id)
        if not compiled or compiled.pattern_type != PatternType.content_match:
            logger.warning(f"Trigger {trigger_id} not found or not content_match type")
            return None

        if compiled.compiled_regex is None:
            logger.warning(f"Trigger {trigger_id} has no compiled regex")
            return None

        field_value = content.get(compiled.content_field, "")
        if not isinstance(field_value, str):
            field_value = str(field_value)

        if not compiled.compiled_regex.search(field_value):
            logger.info(f"Content not matched: field={compiled.content_field}, value={field_value}")
            return None

        return self._process_event(
            trigger_id=trigger_id,
            event_type="content_match",
            payload={"matched_field": compiled.content_field, "content": content},
            idempotency_key=idempotency_key,
            parent_event_id=parent_event_id,
        )

    def handle_manual_trigger(
        self,
        trigger_id: int,
        payload: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        parent_event_id: Optional[int] = None,
    ) -> Optional[TriggerEventContext]:
        """
        处理手动触发事件。

        Args:
            trigger_id: 触发器 ID
            payload: 触发 payload
            idempotency_key: 幂等键
            parent_event_id: 父事件 ID

        Returns:
            事件上下文
        """
        compiled = self._compiled_triggers.get(trigger_id)
        if not compiled or compiled.pattern_type != PatternType.manual:
            logger.warning(f"Trigger {trigger_id} not found or not manual type")
            return None

        return self._process_event(
            trigger_id=trigger_id,
            event_type="manual",
            payload=payload or {},
            idempotency_key=idempotency_key,
            parent_event_id=parent_event_id,
        )

    def start_scheduler(self) -> None:
        """
        启动调度器。

        注意: 需要安装 APScheduler（pip install apscheduler）。
        """
        if self._scheduler and not self._scheduler_started:
            self._scheduler.start()
            self._scheduler_started = True
            logger.info("Trigger scheduler started")

    def shutdown_scheduler(self) -> None:
        """关闭调度器。"""
        if self._scheduler and self._scheduler_started:
            self._scheduler.shutdown(wait=False)
            self._scheduler_started = False
            logger.info("Trigger scheduler shutdown")

    def cleanup(self) -> int:
        """
        清理过期的治理数据。

        Returns:
            清理的记录数
        """
        return self._governor.cleanup_expired()

    def _try_init_scheduler(self) -> None:
        """尝试初始化 APScheduler。"""
        self._scheduler = None
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.triggers.cron import CronTrigger as APSchedulerCronTrigger

            self._scheduler = BackgroundScheduler()
            self._apscheduler_cron_trigger = APSchedulerCronTrigger
            logger.info("APScheduler initialized successfully")
        except ImportError:
            logger.warning(
                "APScheduler not installed. Cron scheduling will not be available. "
                "Install with: pip install apscheduler"
            )
            self._apscheduler_cron_trigger = None

    def _schedule_trigger(self, compiled: CompiledTrigger) -> None:
        """调度触发器。"""
        if not self._scheduler or not self._scheduler_started:
            return

        if compiled.pattern_type == PatternType.cron:
            self._schedule_cron(compiled)
        elif compiled.pattern_type == PatternType.scheduled:
            self._schedule_once(compiled)
        elif compiled.pattern_type == PatternType.timer:
            self._schedule_timer(compiled)

    def _unschedule_trigger(self, compiled: CompiledTrigger) -> None:
        """注销触发器调度。"""
        if not self._scheduler:
            return

        try:
            job_id = f"trigger_{compiled.id}"
            self._scheduler.remove_job(job_id)
        except Exception:
            pass

    def _schedule_cron(self, compiled: CompiledTrigger) -> None:
        """调度 cron 触发器。"""
        if not self._scheduler or not self._apscheduler_cron_trigger:
            return

        try:
            job_id = f"trigger_{compiled.id}"
            cron_parts = compiled.cron_expression.split()

            trigger_kwargs = {}
            if len(cron_parts) >= 5:
                trigger_kwargs["minute"] = cron_parts[0]
                trigger_kwargs["hour"] = cron_parts[1]
                trigger_kwargs["day"] = cron_parts[2]
                trigger_kwargs["month"] = cron_parts[3]
                trigger_kwargs["day_of_week"] = cron_parts[4]
            if len(cron_parts) == 6:
                trigger_kwargs["second"] = cron_parts[0]
                trigger_kwargs["minute"] = cron_parts[1]
                trigger_kwargs["hour"] = cron_parts[2]
                trigger_kwargs["day"] = cron_parts[3]
                trigger_kwargs["month"] = cron_parts[4]
                trigger_kwargs["day_of_week"] = cron_parts[5]

            cron_trigger = self._apscheduler_cron_trigger(
                timezone=compiled.cron_timezone or "UTC",
                **trigger_kwargs,
            )

            self._scheduler.add_job(
                func=self._on_cron_fire,
                trigger=cron_trigger,
                args=[compiled.id],
                id=job_id,
                replace_existing=True,
            )
            logger.info(f"Cron trigger scheduled: id={compiled.id}, expression={compiled.cron_expression}")
        except Exception as e:
            logger.error(f"Failed to schedule cron trigger id={compiled.id}: {e}")

    def _schedule_once(self, compiled: CompiledTrigger) -> None:
        """调度一次性触发器（scheduled）。"""
        if not self._scheduler:
            return

        try:
            from apscheduler.triggers.date import DateTrigger

            job_id = f"trigger_{compiled.id}"
            run_at = compiled.scheduled_run_at
            if run_at.tzinfo is None:
                run_at = run_at.replace(tzinfo=timezone.utc)

            self._scheduler.add_job(
                func=self._on_cron_fire,
                trigger=DateTrigger(run_date=run_at),
                args=[compiled.id],
                id=job_id,
                replace_existing=True,
            )
            logger.info(f"Scheduled trigger scheduled: id={compiled.id}, run_at={run_at}")
        except Exception as e:
            logger.error(f"Failed to schedule trigger id={compiled.id}: {e}")

    def _schedule_timer(self, compiled: CompiledTrigger) -> None:
        """调度 timer 触发器。"""
        if not self._scheduler:
            return

        try:
            from apscheduler.triggers.date import DateTrigger
            from datetime import timedelta

            job_id = f"trigger_{compiled.id}"
            run_at = datetime.now(timezone.utc) + timedelta(seconds=compiled.timer_delay_seconds)

            self._scheduler.add_job(
                func=self._on_cron_fire,
                trigger=DateTrigger(run_date=run_at),
                args=[compiled.id],
                id=job_id,
                replace_existing=True,
            )
            logger.info(f"Timer trigger scheduled: id={compiled.id}, delay={compiled.timer_delay_seconds}s")
        except Exception as e:
            logger.error(f"Failed to schedule timer trigger id={compiled.id}: {e}")

    def _on_cron_fire(self, trigger_id: int) -> None:
        """Cron 触发器回调。"""
        try:
            self._process_event(
                trigger_id=trigger_id,
                event_type="cron",
                payload={"fired_at": datetime.now(timezone.utc).isoformat()},
            )
        except Exception as e:
            logger.error(f"Cron trigger execution failed: id={trigger_id}, error={e}")

    def _process_event(
        self,
        trigger_id: int,
        event_type: str,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
        parent_event_id: Optional[int] = None,
    ) -> Optional[TriggerEventContext]:
        """
        处理触发事件（核心流程）。

        Args:
            trigger_id: 触发器 ID
            event_type: 事件类型
            payload: 事件 payload
            idempotency_key: 幂等键
            parent_event_id: 父事件 ID

        Returns:
            事件上下文
        """
        compiled = self._compiled_triggers.get(trigger_id)
        if not compiled:
            logger.warning(f"Trigger not found: id={trigger_id}")
            return None

        if not compiled.enabled:
            logger.info(f"Trigger disabled: id={trigger_id}")
            return None

        if not self._governor.check_fail_closed(compiled.pattern_type):
            logger.warning(f"Unknown pattern type, fail-closed: id={trigger_id}")
            return None

        event_id = self._generate_event_id(trigger_id, event_type, idempotency_key)

        if not self._governor.check_idempotency(trigger_id, idempotency_key, event_id):
            logger.info(f"Duplicate event skipped: trigger_id={trigger_id}, key={idempotency_key}")
            return None

        if not self._governor.check_rate_limit(trigger_id):
            logger.warning(f"Rate limit exceeded, event skipped: trigger_id={trigger_id}")
            return None

        if not self._governor.check_recursion(trigger_id, parent_event_id):
            logger.warning(f"Recursion detected, event skipped: trigger_id={trigger_id}")
            return None

        self._governor.record_event(trigger_id, event_id, idempotency_key, parent_event_id)

        context = TriggerEventContext(
            event_id=event_id,
            trigger_id=trigger_id,
            event_type=event_type,
            idempotency_key=idempotency_key,
            payload=payload,
            created_at=datetime.now(timezone.utc),
            trigger=compiled,
            parent_event_id=parent_event_id,
        )

        self._trigger_workflow(context)

        return context

    def _trigger_workflow(self, context: TriggerEventContext) -> None:
        """
        触发目标工作流。

        Args:
            context: 事件上下文
        """
        compiled = context.trigger
        if not compiled:
            return

        workflow_id = compiled.target_workflow_id
        if not workflow_id:
            logger.info(f"No target workflow for trigger: id={compiled.id}")
            return

        payload = {
            "trigger_id": compiled.id,
            "trigger_name": compiled.name,
            "event_type": context.event_type,
            "event_id": context.event_id,
            "payload": context.payload,
            "fired_at": context.created_at.isoformat(),
        }

        try:
            if self._on_workflow_triggered:
                self._on_workflow_triggered(workflow_id, payload)
                logger.info(
                    f"Workflow triggered via callback: workflow_id={workflow_id}, "
                    f"trigger_id={compiled.id}"
                )
            elif self._workflow_runner:
                self._workflow_runner.run(
                    workflow_id=workflow_id,
                    payload=payload,
                    created_by=f"trigger:{compiled.id}",
                )
                logger.info(
                    f"Workflow triggered via runner: workflow_id={workflow_id}, "
                    f"trigger_id={compiled.id}"
                )
            else:
                logger.info(
                    f"Workflow would be triggered (no runner configured): "
                    f"workflow_id={workflow_id}, trigger_id={compiled.id}"
                )
        except Exception as e:
            logger.error(f"Failed to trigger workflow: workflow_id={workflow_id}, error={e}")

    def _generate_event_id(
        self, trigger_id: int, event_type: str, idempotency_key: Optional[str]
    ) -> int:
        """生成事件 ID。"""
        raw = f"{trigger_id}:{event_type}:{idempotency_key or ''}:{time.time()}"
        hash_val = hashlib.md5(raw.encode()).hexdigest()
        return int(hash_val[:8], 16)
