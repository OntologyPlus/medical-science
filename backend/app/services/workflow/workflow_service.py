"""
Workflow Engine Service.

提供完整的工作流引擎实现，使用 Jinja2 作为条件表达式引擎。

核心组件:
- WorkflowService: 工作流 CRUD + 版本管理
- WorkflowCompiler: DSL 解析 + 验证 + AST 生成（支持 sequential/conditional/fan_out/collect 模式）
- WorkflowRuntime: 线性执行器，支持 Payload Spill
- WorkflowRunner: 运行工作流（创建 run → 编译 → 执行 → 持久化每步结果）

DSL 定义示例:
{
    "name": "my_workflow",
    "steps": [
        {
            "name": "step_1",
            "mode": "sequential",
            "action": "some_action",
            "config": {"param1": "{{ payload.key }}"},
            "condition": "{{ payload.flag == true }}",
            "retries": 3,
        },
        {
            "name": "branch_step",
            "mode": "conditional",
            "branches": [
                {"condition": "{{ payload.type == 'A' }}", "steps": [...]},
                {"condition": "{{ payload.type == 'B' }}", "steps": [...]},
            ],
        },
        {
            "name": "fan_out_step",
            "mode": "fan_out",
            "items_key": "payload.items",
            "steps": [...],
        },
        {
            "name": "collect_step",
            "mode": "collect",
            "collect_key": "fan_out_step.results",
        },
    ]
}
"""
from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from jinja2 import BaseLoader, Environment, UndefinedError, nodes
from jinja2.sandbox import SandboxedEnvironment
from jinja2.runtime import Undefined
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.workflow import (
    RunStatus,
    StepMode,
    StepStatus,
    Workflow,
    WorkflowPayload,
    WorkflowRevision,
    WorkflowRun,
    WorkflowStatus,
    WorkflowStepRun,
)

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────

DEFAULT_PAYLOAD_SPILL_THRESHOLD = 1024 * 1024  # 1MB
DEFAULT_PAYLOAD_TTL_HOURS = 24
MAX_STEP_RETRIES = 3


# ──────────────────────────────────────────────
# AST Node Definitions
# ──────────────────────────────────────────────

@dataclass
class ActionDef:
    """动作定义：描述一个可执行的步骤。"""
    name: str
    action: str
    config: Dict[str, Any] = field(default_factory=dict)
    condition: Optional[str] = None
    retries: int = 0
    timeout_seconds: Optional[int] = None


@dataclass
class BranchDef:
    """条件分支定义。"""
    condition: str
    steps: List["ASTNode"]


@dataclass
class FanOutDef:
    """扇出（并行分发）定义。"""
    items_key: str
    steps: List["ASTNode"]


@dataclass
class CollectDef:
    """收集结果定义。"""
    collect_key: str
    output_key: Optional[str] = None


@dataclass
class ASTNode:
    """
    AST 节点。

    工作流 DSL 编译后的抽象语法树节点，支持四种模式:
    - sequential: 顺序执行
    - conditional: 条件分支
    - fan_out: 并行分发
    - collect: 收集结果
    """
    name: str
    mode: StepMode
    action: Optional[ActionDef] = None
    branches: List[BranchDef] = field(default_factory=list)
    fan_out: Optional[FanOutDef] = None
    collect: Optional[CollectDef] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


# ──────────────────────────────────────────────
# Exceptions
# ──────────────────────────────────────────────

class WorkflowError(Exception):
    """工作流引擎基础异常。"""


class WorkflowCompilationError(WorkflowError):
    """DSL 编译失败。"""


class WorkflowValidationError(WorkflowError):
    """DSL 验证失败。"""


class WorkflowExecutionError(WorkflowError):
    """工作流执行失败。"""


class StepExecutionError(WorkflowExecutionError):
    """步骤执行失败。"""


class ConditionEvaluationError(WorkflowExecutionError):
    """条件表达式求值失败。"""


# ──────────────────────────────────────────────
# Jinja2 Environment Setup
# ──────────────────────────────────────────────

def _create_jinja_env() -> Environment:
    """
    创建 Jinja2 环境，用于条件表达式求值。

    配置:
    - undefined=StrictUndefined: 严格模式，未定义变量抛出异常
    - 安全过滤器: 防止执行危险操作
    """
    from jinja2 import StrictUndefined

    env = SandboxedEnvironment(
        loader=BaseLoader(),
        undefined=StrictUndefined,
        autoescape=False,
    )

    env.globals.update({
        "true": True,
        "false": False,
        "none": None,
    })

    return env


JINJA_ENV = _create_jinja_env()


# ──────────────────────────────────────────────
# Expression Evaluator
# ──────────────────────────────────────────────

def evaluate_condition(expression: str, context: Dict[str, Any]) -> bool:
    """
    使用 Jinja2 求值条件表达式。

    Args:
        expression: Jinja2 表达式，如 "{{ payload.flag == true }}"
        context: 上下文变量字典

    Returns:
        表达式求值结果（布尔值）

    Raises:
        ConditionEvaluationError: 表达式求值失败
    """
    if not expression:
        return True

    template_str = expression.strip()
    if not template_str.startswith("{{") or not template_str.endswith("}}"):
        template_str = f"{{{{ {template_str} }}}}"

    try:
        template = JINJA_ENV.from_string(template_str)
        result = template.render(**context)
        if result.lower() in ("true", "1", "yes"):
            return True
        if result.lower() in ("false", "0", "no", ""):
            return False
        return bool(result)
    except UndefinedError as e:
        raise ConditionEvaluationError(f"条件表达式中引用了未定义的变量: {e}") from e
    except Exception as e:
        raise ConditionEvaluationError(f"条件表达式求值失败: {expression}, 错误: {e}") from e


def evaluate_template(template_str: str, context: Dict[str, Any]) -> str:
    """
    使用 Jinja2 渲染模板字符串。

    Args:
        template_str: Jinja2 模板字符串
        context: 上下文变量字典

    Returns:
        渲染后的字符串
    """
    if not template_str:
        return template_str

    try:
        template = JINJA_ENV.from_string(template_str)
        return template.render(**context)
    except UndefinedError as e:
        logger.warning(f"模板渲染中引用了未定义的变量: {e}")
        return template_str
    except Exception as e:
        logger.warning(f"模板渲染失败: {e}")
        return template_str


def resolve_template_value(value: Any, context: Dict[str, Any]) -> Any:
    """
    递归解析值中的 Jinja2 模板表达式。

    支持嵌套的字典和列表结构。

    Args:
        value: 待解析的值（可以是字符串、字典、列表或基本类型）
        context: 上下文变量字典

    Returns:
        解析后的值
    """
    if isinstance(value, str):
        rendered = evaluate_template(value, context)
        try:
            return json.loads(rendered)
        except (json.JSONDecodeError, TypeError):
            return rendered
    elif isinstance(value, dict):
        return {k: resolve_template_value(v, context) for k, v in value.items()}
    elif isinstance(value, list):
        return [resolve_template_value(item, context) for item in value]
    else:
        return value


# ──────────────────────────────────────────────
# Payload Spill Manager
# ──────────────────────────────────────────────

class PayloadSpillManager:
    """
    Payload 溢出管理器。

    当步骤的输入/输出数据超过阈值时，将数据溢出到 WorkflowPayload 表，
    避免单次查询加载过多数据。
    """

    def __init__(
        self,
        db_session: Session,
        run_id: int,
        spill_threshold: int = DEFAULT_PAYLOAD_SPILL_THRESHOLD,
        ttl_hours: int = DEFAULT_PAYLOAD_TTL_HOURS,
    ) -> None:
        """
        初始化 Payload 溢出管理器。

        Args:
            db_session: SQLAlchemy 数据库会话
            run_id: 工作流运行实例 ID
            spill_threshold: 溢出阈值（字节），默认 1MB
            ttl_hours: payload 过期时间（小时），默认 24 小时
        """
        self._db = db_session
        self._run_id = run_id
        self._spill_threshold = spill_threshold
        self._ttl_hours = ttl_hours

    def _estimate_size(self, data: Any) -> int:
        """估算数据序列化后的大小（字节）。"""
        serialized = json.dumps(data, ensure_ascii=False)
        return len(serialized.encode("utf-8"))

    def store(
        self,
        key: str,
        value: Any,
        expires_at: Optional[datetime] = None,
    ) -> Tuple[bool, Optional[int]]:
        """
        存储 payload。

        如果数据超过阈值，则溢出到 WorkflowPayload 表。

        Args:
            key: payload 键
            value: payload 值
            expires_at: 过期时间

        Returns:
            (spilled, payload_id): spilled 表示是否溢出到数据库，payload_id 是溢出记录的 ID
        """
        data_size = self._estimate_size(value)
        if data_size > self._spill_threshold:
            if expires_at is None:
                expires_at = datetime.now(timezone.utc) + timedelta(hours=self._ttl_hours)

            payload_record = WorkflowPayload(
                run_id=self._run_id,
                key=key,
                value=json.dumps(value, ensure_ascii=False),
                size_bytes=data_size,
                expires_at=expires_at,
            )
            self._db.add(payload_record)
            self._db.flush()
            logger.info(
                f"Payload spilled to DB: run_id={self._run_id}, key={key}, size={data_size} bytes"
            )
            return True, payload_record.id
        return False, None

    def load(self, key: str) -> Optional[Any]:
        """
        从 WorkflowPayload 表加载溢出数据。

        Args:
            key: payload 键

        Returns:
            反序列化后的数据，如果不存在或已过期则返回 None
        """
        stmt = select(WorkflowPayload).where(
            WorkflowPayload.run_id == self._run_id,
            WorkflowPayload.key == key,
        )
        result = self._db.execute(stmt).scalar_one_or_none()

        if result is None:
            return None

        if result.is_expired():
            logger.warning(f"Payload expired: run_id={self._run_id}, key={key}")
            return None

        return json.loads(result.value)

    def cleanup_expired(self) -> int:
        """
        清理已过期的 payload 记录。

        Returns:
            清理的记录数
        """
        stmt = select(WorkflowPayload).where(
            WorkflowPayload.run_id == self._run_id,
            WorkflowPayload.expires_at < datetime.now(timezone.utc),
        )
        records = self._db.execute(stmt).scalars().all()
        count = len(records)
        for record in records:
            self._db.delete(record)
        self._db.flush()
        return count


# ──────────────────────────────────────────────
# WorkflowCompiler
# ──────────────────────────────────────────────

class WorkflowCompiler:
    """
    工作流 DSL 编译器。

    将 JSON DSL 定义解析、验证并编译为可执行的 AST（抽象语法树）。

    支持的模式:
    - sequential: 顺序执行步骤
    - conditional: 条件分支（if/else 语义）
    - fan_out: 并行分发（对集合中的每个元素执行步骤）
    - collect: 收集 fan_out 的结果

    DSL 规范:
    {
        "name": "workflow_name",
        "steps": [
            {
                "name": "step_name",
                "mode": "sequential|conditional|fan_out|collect|action",
                "action": "action_name",          # sequential/action 模式
                "config": {...},                   # 动作配置，支持 Jinja2 模板
                "condition": "{{ expression }}",   # sequential/conditional 模式
                "retries": 0,                      # 重试次数
                "branches": [...],                 # conditional 模式
                "items_key": "payload.items",      # fan_out 模式
                "steps": [...],                    # fan_out/conditional 模式
                "collect_key": "step_name.results", # collect 模式
            }
        ]
    }
    """

    VALID_MODES = {m.value for m in StepMode}

    def compile(self, definition: Dict[str, Any]) -> List[ASTNode]:
        """
        编译 DSL 定义为 AST 节点列表。

        Args:
            definition: DSL 定义字典

        Returns:
            编译后的 AST 节点列表

        Raises:
            WorkflowCompilationError: 编译失败
            WorkflowValidationError: DSL 验证失败
        """
        if not isinstance(definition, dict):
            raise WorkflowCompilationError("DSL 定义必须是 JSON 对象")

        if "steps" not in definition:
            raise WorkflowCompilationError("DSL 定义必须包含 'steps' 字段")

        steps_raw = definition["steps"]
        if not isinstance(steps_raw, list):
            raise WorkflowCompilationError("'steps' 必须是数组")

        if len(steps_raw) == 0:
            raise WorkflowCompilationError("'steps' 不能为空")

        ast_nodes = []
        for idx, step_raw in enumerate(steps_raw):
            try:
                node = self._compile_step(step_raw, path=f"steps[{idx}]")
                ast_nodes.append(node)
            except WorkflowCompilationError:
                raise
            except Exception as e:
                raise WorkflowCompilationError(f"编译步骤 steps[{idx}] 失败: {e}") from e

        return ast_nodes

    def _compile_step(self, step_raw: Dict[str, Any], path: str) -> ASTNode:
        """
        编译单个步骤定义。

        Args:
            step_raw: 原始步骤定义字典
            path: 当前路径（用于错误报告）

        Returns:
            编译后的 AST 节点
        """
        if not isinstance(step_raw, dict):
            raise WorkflowCompilationError(f"{path}: 步骤定义必须是对象")

        name = step_raw.get("name", f"unnamed_{path}")
        mode_str = step_raw.get("mode", "sequential")

        if mode_str not in self.VALID_MODES:
            raise WorkflowCompilationError(
                f"{path}: 无效的模式 '{mode_str}'，必须是 {self.VALID_MODES}"
            )

        mode = StepMode(mode_str)

        if mode == StepMode.sequential or mode == StepMode.action:
            return self._compile_sequential_step(step_raw, path)
        elif mode == StepMode.conditional:
            return self._compile_conditional_step(step_raw, path)
        elif mode == StepMode.fan_out:
            return self._compile_fan_out_step(step_raw, path)
        elif mode == StepMode.collect:
            return self._compile_collect_step(step_raw, path)
        else:
            raise WorkflowCompilationError(f"{path}: 未处理模式 {mode}")

    def _compile_sequential_step(self, step_raw: Dict[str, Any], path: str) -> ASTNode:
        """编译顺序执行步骤。"""
        action = step_raw.get("action")
        if not action:
            raise WorkflowCompilationError(f"{path}: sequential/action 模式必须指定 'action'")

        config = step_raw.get("config", {})
        if not isinstance(config, dict):
            raise WorkflowCompilationError(f"{path}: 'config' 必须是对象")

        condition = step_raw.get("condition")
        retries = int(step_raw.get("retries", 0))

        return ASTNode(
            name=step_raw["name"],
            mode=StepMode.sequential,
            action=ActionDef(
                name=step_raw["name"],
                action=action,
                config=config,
                condition=condition,
                retries=retries,
            ),
            metadata=step_raw.get("metadata", {}),
        )

    def _compile_conditional_step(self, step_raw: Dict[str, Any], path: str) -> ASTNode:
        """编译条件分支步骤。"""
        branches_raw = step_raw.get("branches")
        if not branches_raw or not isinstance(branches_raw, list):
            raise WorkflowCompilationError(f"{path}: conditional 模式必须包含 'branches' 数组")

        branches = []
        for idx, branch_raw in enumerate(branches_raw):
            branch_path = f"{path}.branches[{idx}]"
            condition = branch_raw.get("condition")
            if not condition:
                raise WorkflowCompilationError(f"{branch_path}: 分支必须指定 'condition'")

            sub_steps_raw = branch_raw.get("steps", [])
            sub_steps = []
            for sub_idx, sub_raw in enumerate(sub_steps_raw):
                sub_steps.append(
                    self._compile_step(sub_raw, path=f"{branch_path}.steps[{sub_idx}]")
                )

            branches.append(BranchDef(condition=condition, steps=sub_steps))

        return ASTNode(
            name=step_raw["name"],
            mode=StepMode.conditional,
            branches=branches,
            metadata=step_raw.get("metadata", {}),
        )

    def _compile_fan_out_step(self, step_raw: Dict[str, Any], path: str) -> ASTNode:
        """编译扇出步骤。"""
        items_key = step_raw.get("items_key")
        if not items_key:
            raise WorkflowCompilationError(f"{path}: fan_out 模式必须指定 'items_key'")

        sub_steps_raw = step_raw.get("steps", [])
        if not sub_steps_raw:
            raise WorkflowCompilationError(f"{path}: fan_out 模式必须包含 'steps' 数组")

        sub_steps = []
        for idx, sub_raw in enumerate(sub_steps_raw):
            sub_steps.append(
                self._compile_step(sub_raw, path=f"{path}.steps[{idx}]")
            )

        fan_out_def = FanOutDef(items_key=items_key, steps=sub_steps)

        return ASTNode(
            name=step_raw["name"],
            mode=StepMode.fan_out,
            fan_out=fan_out_def,
            metadata=step_raw.get("metadata", {}),
        )

    def _compile_collect_step(self, step_raw: Dict[str, Any], path: str) -> ASTNode:
        """编译收集结果步骤。"""
        collect_key = step_raw.get("collect_key")
        if not collect_key:
            raise WorkflowCompilationError(f"{path}: collect 模式必须指定 'collect_key'")

        collect_def = CollectDef(
            collect_key=collect_key,
            output_key=step_raw.get("output_key"),
        )

        return ASTNode(
            name=step_raw["name"],
            mode=StepMode.collect,
            collect=collect_def,
            metadata=step_raw.get("metadata", {}),
        )

    def validate(self, definition: Dict[str, Any]) -> List[str]:
        """
        验证 DSL 定义，返回验证错误列表。

        Args:
            definition: DSL 定义字典

        Returns:
            验证错误列表，空列表表示验证通过
        """
        errors: List[str] = []

        if not isinstance(definition, dict):
            errors.append("DSL 定义必须是 JSON 对象")
            return errors

        if not definition.get("name"):
            errors.append("工作流必须包含 'name'")

        steps_raw = definition.get("steps")
        if not steps_raw:
            errors.append("工作流必须包含 'steps'")
            return errors

        if not isinstance(steps_raw, list):
            errors.append("'steps' 必须是数组")
            return errors

        step_names = set()
        for idx, step in enumerate(steps_raw):
            name = step.get("name", f"unnamed_{idx}")
            if name in step_names:
                errors.append(f"步骤名称重复: '{name}'")
            step_names.add(name)

        return errors


# ──────────────────────────────────────────────
# Action Registry
# ──────────────────────────────────────────────

class ActionRegistry:
    """
    动作注册表。

    管理工作流中可执行的动作（Action），支持动态注册和查找。
    """

    def __init__(self) -> None:
        self._actions: Dict[str, Callable] = {}

    def register(self, name: str, func: Callable) -> None:
        """
        注册一个动作。

        Args:
            name: 动作名称
            func: 可调用对象，签名为 func(config: dict, context: dict) -> Any
        """
        self._actions[name] = func

    def unregister(self, name: str) -> None:
        """注销一个动作。"""
        self._actions.pop(name, None)

    def get(self, name: str) -> Optional[Callable]:
        """获取已注册的动作。"""
        return self._actions.get(name)

    def list_actions(self) -> List[str]:
        """列出所有已注册的动作名称。"""
        return list(self._actions.keys())

    def execute(self, name: str, config: Dict[str, Any], context: Dict[str, Any]) -> Any:
        """
        执行一个动作。

        Args:
            name: 动作名称
            config: 动作配置
            context: 当前上下文

        Returns:
            动作执行结果

        Raises:
            StepExecutionError: 动作不存在或执行失败
        """
        func = self._actions.get(name)
        if func is None:
            raise StepExecutionError(f"未注册的动作: '{name}'")

        try:
            result = func(config, context)
            return result
        except Exception as e:
            raise StepExecutionError(f"动作 '{name}' 执行失败: {e}") from e


# 全局动作注册表
GLOBAL_ACTION_REGISTRY = ActionRegistry()


# ──────────────────────────────────────────────
# WorkflowRuntime
# ──────────────────────────────────────────────

class WorkflowRuntime:
    """
    工作流运行时执行器。

    线性执行 AST 节点，支持:
    - sequential: 顺序执行
    - conditional: 条件分支
    - fan_out: 并行分发（串行模拟，结果收集到列表）
    - collect: 收集 fan_out 的结果
    - Payload Spill: 大 payload 溢出到数据库

    执行上下文:
    - payload: 输入数据
    - step_results: 每步的执行结果
    - fan_out_results: fan_out 收集的结果
    """

    def __init__(
        self,
        db_session: Session,
        run: WorkflowRun,
        registry: Optional[ActionRegistry] = None,
        spill_threshold: int = DEFAULT_PAYLOAD_SPILL_THRESHOLD,
    ) -> None:
        """
        初始化运行时。

        Args:
            db_session: 数据库会话
            run: 工作流运行实例
            registry: 动作注册表，默认使用全局注册表
            spill_threshold: Payload 溢出阈值
        """
        self._db = db_session
        self._run = run
        self._registry = registry or GLOBAL_ACTION_REGISTRY
        self._spill_manager = PayloadSpillManager(db_session, run.id, spill_threshold)
        self._context: Dict[str, Any] = {}
        self._step_results: Dict[str, Any] = {}
        self._fan_out_results: Dict[str, List[Any]] = {}

    @property
    def context(self) -> Dict[str, Any]:
        """获取当前执行上下文（只读）。"""
        return dict(self._context)

    def initialize(self, payload: Dict[str, Any]) -> None:
        """
        初始化执行上下文。

        Args:
            payload: 初始输入数据
        """
        self._context = {
            "payload": deepcopy(payload),
            "step_results": self._step_results,
            "fan_out_results": self._fan_out_results,
        }

    def execute(self, ast_nodes: List[ASTNode]) -> Dict[str, Any]:
        """
        执行 AST 节点列表。

        Args:
            ast_nodes: 编译后的 AST 节点列表

        Returns:
            最终执行上下文

        Raises:
            WorkflowExecutionError: 执行失败
        """
        for node in ast_nodes:
            try:
                self._execute_node(node)
            except StepExecutionError as e:
                raise WorkflowExecutionError(
                    f"步骤 '{node.name}' 执行失败: {e}"
                ) from e

        return self._context

    def _execute_node(self, node: ASTNode) -> Any:
        """
        执行单个 AST 节点。

        Args:
            node: AST 节点

        Returns:
            节点执行结果
        """
        if node.mode == StepMode.sequential:
            return self._execute_sequential(node)
        elif node.mode == StepMode.conditional:
            return self._execute_conditional(node)
        elif node.mode == StepMode.fan_out:
            return self._execute_fan_out(node)
        elif node.mode == StepMode.collect:
            return self._execute_collect(node)
        else:
            raise WorkflowExecutionError(f"不支持的执行模式: {node.mode}")

    def _execute_sequential(self, node: ASTNode) -> Any:
        """
        执行顺序步骤。

        流程:
        1. 检查条件（如果有）
        2. 解析配置中的模板
        3. 执行动作（带重试）
        4. 将结果存入上下文
        """
        action_def = node.action
        if action_def is None:
            raise StepExecutionError(f"步骤 '{node.name}' 未定义 action")

        if action_def.condition:
            if not evaluate_condition(action_def.condition, self._context):
                logger.info(f"步骤 '{node.name}' 条件不满足，跳过")
                self._step_results[node.name] = None
                return None

        resolved_config = resolve_template_value(action_def.config, self._context)

        max_attempts = action_def.retries + 1
        last_error: Optional[Exception] = None

        for attempt in range(max_attempts):
            try:
                result = self._registry.execute(
                    action_def.action,
                    resolved_config,
                    self._context,
                )
                self._step_results[node.name] = result
                self._context["step_results"][node.name] = result
                return result
            except Exception as e:
                last_error = e
                logger.warning(
                    f"步骤 '{node.name}' 第 {attempt + 1} 次尝试失败: {e}"
                )
                if attempt < max_attempts - 1:
                    continue

        raise StepExecutionError(
            f"步骤 '{node.name}' 执行失败（已重试 {action_def.retries} 次）"
        ) from last_error

    def _execute_conditional(self, node: ASTNode) -> Any:
        """
        执行条件分支步骤。

        按顺序检查每个分支的条件，执行第一个满足条件的分支。
        """
        for idx, branch in enumerate(node.branches):
            if evaluate_condition(branch.condition, self._context):
                logger.info(f"条件分支 '{node.name}' 匹配分支 [{idx}]")
                for step in branch.steps:
                    self._execute_node(step)
                return self._context.get("step_results", {}).get(node.name)

        logger.info(f"条件分支 '{node.name}' 没有匹配的分支")
        self._step_results[node.name] = None
        return None

    def _execute_fan_out(self, node: ASTNode) -> List[Any]:
        """
        执行扇出步骤。

        从上下文中获取 items_key 指定的列表，
        对每个元素执行子步骤，收集所有结果。

        注意: 当前实现为串行模拟，后续可扩展为真正的并行执行。
        """
        if node.fan_out is None:
            raise StepExecutionError(f"步骤 '{node.name}' 未定义 fan_out")

        items = self._resolve_items_key(node.fan_out.items_key)
        if not items:
            logger.warning(f"扇出步骤 '{node.name}' 没有找到任何 items")
            self._step_results[node.name] = []
            return []

        results = []
        for idx, item in enumerate(items):
            item_context = deepcopy(self._context)
            item_context["item"] = item
            item_context["item_index"] = idx
            item_context["payload"] = item

            item_results = {}
            try:
                for step in node.fan_out.steps:
                    self._execute_node_in_context(step, item_context, item_results)
                results.append({
                    "item_index": idx,
                    "item": item,
                    "results": dict(item_results),
                })
            except Exception as e:
                logger.error(f"扇出步骤 '{node.name}' 第 {idx} 个 item 执行失败: {e}")
                results.append({
                    "item_index": idx,
                    "item": item,
                    "error": str(e),
                })

        self._fan_out_results[node.name] = results
        self._step_results[node.name] = results
        self._context["fan_out_results"][node.name] = results
        return results

    def _execute_collect(self, node: ASTNode) -> Any:
        """
        执行收集步骤。

        从 fan_out_results 中收集指定 key 的结果。
        """
        if node.collect is None:
            raise StepExecutionError(f"步骤 '{node.name}' 未定义 collect")

        collected = self._fan_out_results.get(node.collect.collect_key, [])
        output_key = node.collect.output_key or f"{node.name}_collected"

        self._step_results[node.name] = collected
        self._context["step_results"][node.name] = collected
        self._context["payload"][output_key] = collected

        return collected

    def _execute_node_in_context(
        self,
        node: ASTNode,
        context: Dict[str, Any],
        results: Dict[str, Any],
    ) -> Any:
        """
        在指定上下文中执行节点（用于 fan_out 的子步骤）。

        Args:
            node: AST 节点
            context: 执行上下文
            results: 结果收集字典

        Returns:
            节点执行结果
        """
        if node.mode == StepMode.sequential:
            action_def = node.action
            if action_def is None:
                raise StepExecutionError(f"步骤 '{node.name}' 未定义 action")

            if action_def.condition:
                if not evaluate_condition(action_def.condition, context):
                    results[node.name] = None
                    return None

            resolved_config = resolve_template_value(action_def.config, context)
            max_attempts = action_def.retries + 1
            last_error: Optional[Exception] = None

            for attempt in range(max_attempts):
                try:
                    result = self._registry.execute(
                        action_def.action,
                        resolved_config,
                        context,
                    )
                    results[node.name] = result
                    context["step_results"][node.name] = result
                    return result
                except Exception as e:
                    last_error = e
                    if attempt < max_attempts - 1:
                        continue

            raise StepExecutionError(
                f"步骤 '{node.name}' 执行失败（已重试 {action_def.retries} 次）"
            ) from last_error

        elif node.mode == StepMode.conditional:
            for branch in node.branches:
                if evaluate_condition(branch.condition, context):
                    for step in branch.steps:
                        self._execute_node_in_context(step, context, results)
                    return results.get(node.name)
            results[node.name] = None
            return None

        else:
            raise WorkflowExecutionError(f"fan_out 子步骤不支持模式: {node.mode}")

    def _resolve_items_key(self, items_key: str) -> List[Any]:
        """
        从上下文中解析 items_key 指定的列表。

        Args:
            items_key: 键路径，如 "payload.items" 或 "step_name.results"

        Returns:
            解析出的列表
        """
        parts = items_key.split(".")
        current: Any = self._context

        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return []

        if isinstance(current, list):
            return current
        return []

    def spill_payload(self, key: str, value: Any) -> Optional[int]:
        """
        将 payload 溢出到数据库。

        Args:
            key: payload 键
            value: payload 值

        Returns:
            WorkflowPayload 记录 ID，如果未溢出则返回 None
        """
        spilled, payload_id = self._spill_manager.store(key, value)
        if spilled:
            return payload_id
        return None

    def load_spilled_payload(self, key: str) -> Optional[Any]:
        """
        从数据库加载溢出的 payload。

        Args:
            key: payload 键

        Returns:
            反序列化后的数据
        """
        return self._spill_manager.load(key)


# ──────────────────────────────────────────────
# WorkflowService
# ──────────────────────────────────────────────

class WorkflowService:
    """
    工作流服务。

    提供工作流的完整 CRUD 操作和版本管理。

    功能:
    - 创建/读取/更新/删除工作流
    - 发布工作流（创建新版本）
    - 版本管理（查询/回滚）
    - 状态管理（草稿/发布/归档/删除）
    """

    def __init__(self, db_session: Session) -> None:
        """
        初始化工作流服务。

        Args:
            db_session: SQLAlchemy 数据库会话
        """
        self._db = db_session

    # ── CRUD Operations ──────────────────────

    def create_workflow(
        self,
        name: str,
        definition: Dict[str, Any],
        description: Optional[str] = None,
        created_by: Optional[str] = None,
    ) -> Workflow:
        """
        创建新工作流（草稿状态）。

        Args:
            name: 工作流名称
            definition: DSL 定义字典
            description: 工作流描述
            created_by: 创建者

        Returns:
            创建的工作流对象

        Raises:
            WorkflowValidationError: DSL 验证失败
        """
        compiler = WorkflowCompiler()
        errors = compiler.validate(definition)
        if errors:
            raise WorkflowValidationError(f"DSL 验证失败: {'; '.join(errors)}")

        workflow = Workflow(
            name=name,
            description=description,
            definition=json.dumps(definition, ensure_ascii=False),
            version=1,
            status=WorkflowStatus.draft,
            created_by=created_by,
        )
        self._db.add(workflow)
        self._db.flush()
        logger.info(f"Created workflow: id={workflow.id}, name='{name}'")
        return workflow

    def get_workflow(self, workflow_id: int) -> Optional[Workflow]:
        """
        根据 ID 获取工作流。

        Args:
            workflow_id: 工作流 ID

        Returns:
            工作流对象，不存在则返回 None
        """
        return self._db.get(Workflow, workflow_id)

    def list_workflows(
        self,
        status: Optional[WorkflowStatus] = None,
        created_by: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[Workflow], int]:
        """
        分页查询工作流列表。

        Args:
            status: 按状态过滤
            created_by: 按创建者过滤
            page: 页码（从 1 开始）
            page_size: 每页数量

        Returns:
            (工作流列表, 总数)
        """
        stmt = select(Workflow).where(Workflow.status != WorkflowStatus.deleted)

        if status:
            stmt = stmt.where(Workflow.status == status)
        if created_by:
            stmt = stmt.where(Workflow.created_by == created_by)

        stmt_count = stmt.with_only_columns(func.count(Workflow.id))
        total = self._db.execute(stmt_count).scalar() or 0

        stmt = stmt.order_by(Workflow.updated_at.desc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        workflows = self._db.execute(stmt).scalars().all()
        return list(workflows), total

    def update_workflow(
        self,
        workflow_id: int,
        name: Optional[str] = None,
        description: Optional[str] = None,
        definition: Optional[Dict[str, Any]] = None,
    ) -> Optional[Workflow]:
        """
        更新工作流（仅限草稿状态）。

        Args:
            workflow_id: 工作流 ID
            name: 新名称
            description: 新描述
            definition: 新 DSL 定义

        Returns:
            更新后的工作流对象，不存在则返回 None

        Raises:
            WorkflowError: 工作流非草稿状态，不允许更新
            WorkflowValidationError: DSL 验证失败
        """
        workflow = self.get_workflow(workflow_id)
        if workflow is None:
            return None

        if workflow.status != WorkflowStatus.draft:
            raise WorkflowError(f"工作流 '{workflow.name}' 非草稿状态，不允许更新")

        if name is not None:
            workflow.name = name
        if description is not None:
            workflow.description = description
        if definition is not None:
            compiler = WorkflowCompiler()
            errors = compiler.validate(definition)
            if errors:
                raise WorkflowValidationError(f"DSL 验证失败: {'; '.join(errors)}")
            workflow.definition = json.dumps(definition, ensure_ascii=False)

        self._db.flush()
        return workflow

    def delete_workflow(self, workflow_id: int) -> bool:
        """
        软删除工作流。

        Args:
            workflow_id: 工作流 ID

        Returns:
            是否删除成功
        """
        workflow = self.get_workflow(workflow_id)
        if workflow is None:
            return False

        workflow.status = WorkflowStatus.deleted
        self._db.flush()
        logger.info(f"Soft deleted workflow: id={workflow_id}")
        return True

    # ── Version Management ───────────────────

    def publish_workflow(
        self, workflow_id: int, created_by: Optional[str] = None
    ) -> Workflow:
        """
        发布工作流，创建新版本。

        Args:
            workflow_id: 工作流 ID
            created_by: 发布者

        Returns:
            发布后的工作流对象

        Raises:
            WorkflowError: 工作流不存在或没有有效定义
        """
        workflow = self.get_workflow(workflow_id)
        if workflow is None:
            raise WorkflowError(f"工作流不存在: id={workflow_id}")

        if not workflow.definition:
            raise WorkflowError(f"工作流 '{workflow.name}' 没有定义，无法发布")

        compiler = WorkflowCompiler()
        definition = json.loads(workflow.definition)
        errors = compiler.validate(definition)
        if errors:
            raise WorkflowValidationError(f"DSL 验证失败: {'; '.join(errors)}")

        new_version = workflow.version + 1

        revision = WorkflowRevision(
            workflow_id=workflow_id,
            version=new_version,
            definition=workflow.definition,
            created_by=created_by,
        )
        self._db.add(revision)

        workflow.version = new_version
        workflow.status = WorkflowStatus.published

        self._db.flush()
        logger.info(
            f"Published workflow: id={workflow_id}, version={new_version}"
        )
        return workflow

    def get_revision(
        self, workflow_id: int, version: int
    ) -> Optional[WorkflowRevision]:
        """
        获取指定版本的工作流定义。

        Args:
            workflow_id: 工作流 ID
            version: 版本号

        Returns:
            版本记录，不存在则返回 None
        """
        stmt = select(WorkflowRevision).where(
            WorkflowRevision.workflow_id == workflow_id,
            WorkflowRevision.version == version,
        )
        return self._db.execute(stmt).scalar_one_or_none()

    def list_revisions(self, workflow_id: int) -> List[WorkflowRevision]:
        """
        列出工作流的所有版本。

        Args:
            workflow_id: 工作流 ID

        Returns:
            版本记录列表
        """
        stmt = (
            select(WorkflowRevision)
            .where(WorkflowRevision.workflow_id == workflow_id)
            .order_by(WorkflowRevision.version.desc())
        )
        return list(self._db.execute(stmt).scalars().all())

    def rollback_to_version(
        self, workflow_id: int, target_version: int
    ) -> Optional[Workflow]:
        """
        回滚到指定版本。

        Args:
            workflow_id: 工作流 ID
            target_version: 目标版本号

        Returns:
            回滚后的工作流对象，不存在则返回 None

        Raises:
            WorkflowError: 版本不存在
        """
        revision = self.get_revision(workflow_id, target_version)
        if revision is None:
            raise WorkflowError(
                f"版本不存在: workflow_id={workflow_id}, version={target_version}"
            )

        workflow = self.get_workflow(workflow_id)
        if workflow is None:
            return None

        workflow.definition = revision.definition
        workflow.status = WorkflowStatus.draft

        self._db.flush()
        logger.info(
            f"Rolled back workflow: id={workflow_id} to version={target_version}"
        )
        return workflow

    # ── Run Management ───────────────────────

    def create_run(
        self,
        workflow_id: int,
        payload: Dict[str, Any],
        revision_id: Optional[int] = None,
        created_by: Optional[str] = None,
    ) -> WorkflowRun:
        """
        创建工作流运行实例。

        Args:
            workflow_id: 工作流 ID
            payload: 输入数据
            revision_id: 指定运行的版本 ID，None 则使用最新版本
            created_by: 创建者

        Returns:
            创建的运行实例

        Raises:
            WorkflowError: 工作流不存在或未发布
        """
        workflow = self.get_workflow(workflow_id)
        if workflow is None:
            raise WorkflowError(f"工作流不存在: id={workflow_id}")

        if workflow.status != WorkflowStatus.published:
            raise WorkflowError(
                f"工作流 '{workflow.name}' 未发布，无法运行（状态: {workflow.status}）"
            )

        if revision_id is None:
            latest_revision = self.get_revision(workflow_id, workflow.version)
            revision_id = latest_revision.id if latest_revision else None

        payload_str = json.dumps(payload, ensure_ascii=False)
        payload_size = len(payload_str.encode("utf-8"))

        if payload_size > DEFAULT_PAYLOAD_SPILL_THRESHOLD:
            run = WorkflowRun(
                workflow_id=workflow_id,
                revision_id=revision_id,
                status=RunStatus.pending,
                payload=None,
                created_by=created_by,
            )
            self._db.add(run)
            self._db.flush()

            spill_manager = PayloadSpillManager(self._db, run.id)
            spill_manager.store("initial_payload", payload)
        else:
            run = WorkflowRun(
                workflow_id=workflow_id,
                revision_id=revision_id,
                status=RunStatus.pending,
                payload=payload_str,
                created_by=created_by,
            )
            self._db.add(run)
            self._db.flush()

        logger.info(f"Created run: id={run.id}, workflow_id={workflow_id}")
        return run

    def get_run(self, run_id: int) -> Optional[WorkflowRun]:
        """
        获取运行实例。

        Args:
            run_id: 运行实例 ID

        Returns:
            运行实例，不存在则返回 None
        """
        return self._db.get(WorkflowRun, run_id)

    def get_step_runs(self, run_id: int) -> List[WorkflowStepRun]:
        """
        获取运行实例的所有步骤记录。

        Args:
            run_id: 运行实例 ID

        Returns:
            步骤记录列表
        """
        stmt = (
            select(WorkflowStepRun)
            .where(WorkflowStepRun.run_id == run_id)
            .order_by(WorkflowStepRun.step_index)
        )
        return list(self._db.execute(stmt).scalars().all())

    def list_runs(
        self,
        workflow_id: int,
        status: Optional[RunStatus] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[WorkflowRun], int]:
        """
        分页查询工作流的运行实例。

        Args:
            workflow_id: 工作流 ID
            status: 按状态过滤
            page: 页码
            page_size: 每页数量

        Returns:
            (运行实例列表, 总数)
        """
        stmt = select(WorkflowRun).where(WorkflowRun.workflow_id == workflow_id)

        if status:
            stmt = stmt.where(WorkflowRun.status == status)

        stmt_count = stmt.with_only_columns(func.count(WorkflowRun.id))
        total = self._db.execute(stmt_count).scalar() or 0

        stmt = stmt.order_by(WorkflowRun.created_at.desc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        runs = self._db.execute(stmt).scalars().all()
        return list(runs), total


# ──────────────────────────────────────────────
# WorkflowRunner
# ──────────────────────────────────────────────

class WorkflowRunner:
    """
    工作流运行器。

    协调工作流的完整执行流程:
    1. 创建工作流运行实例
    2. 加载并编译 DSL 定义
    3. 初始化运行时
    4. 执行 AST 节点
    5. 持久化每步结果
    6. 处理异常和状态更新

    支持每步可重放。
    """

    def __init__(
        self,
        db_session: Session,
        workflow_service: WorkflowService,
        registry: Optional[ActionRegistry] = None,
    ) -> None:
        """
        初始化工作流运行器。

        Args:
            db_session: 数据库会话
            workflow_service: 工作流服务实例
            registry: 动作注册表，默认使用全局注册表
        """
        self._db = db_session
        self._workflow_service = workflow_service
        self._registry = registry or GLOBAL_ACTION_REGISTRY

    def run(
        self,
        workflow_id: int,
        payload: Dict[str, Any],
        revision_id: Optional[int] = None,
        created_by: Optional[str] = None,
    ) -> WorkflowRun:
        """
        运行工作流。

        完整的执行流程:
        1. 创建 WorkflowRun 记录
        2. 获取并解析 DSL 定义
        3. 编译为 AST
        4. 初始化运行时并执行
        5. 持久化每步结果
        6. 更新运行状态

        Args:
            workflow_id: 工作流 ID
            payload: 输入数据
            revision_id: 指定版本，None 则使用最新版本
            created_by: 创建者

        Returns:
            运行实例（包含最终状态）
        """
        run = self._workflow_service.create_run(
            workflow_id=workflow_id,
            payload=payload,
            revision_id=revision_id,
            created_by=created_by,
        )

        try:
            return self._execute_run(run, payload)
        except Exception as e:
            self._fail_run(run, str(e))
            raise

    def _execute_run(self, run: WorkflowRun, payload: Dict[str, Any]) -> WorkflowRun:
        """
        执行工作流运行实例。

        Args:
            run: 运行实例
            payload: 初始输入数据

        Returns:
            更新后的运行实例
        """
        run.status = RunStatus.running
        run.started_at = datetime.now(timezone.utc)
        self._db.flush()

        definition = self._load_definition(run)
        compiler = WorkflowCompiler()
        ast_nodes = compiler.compile(definition)

        runtime = WorkflowRuntime(self._db, run, self._registry)
        runtime.initialize(payload)

        step_index = 0
        for node in ast_nodes:
            step_run = self._create_step_run(run.id, step_index, node)
            step_index += 1

            try:
                runtime._execute_node(node)
                self._complete_step_run(step_run, runtime)
            except Exception as e:
                self._fail_step_run(step_run, str(e))
                self._fail_run(run, f"步骤 '{node.name}' 执行失败: {e}")
                return run

        run.status = RunStatus.completed
        run.completed_at = datetime.now(timezone.utc)
        self._db.flush()

        return run

    def _load_definition(self, run: WorkflowRun) -> Dict[str, Any]:
        """
        加载工作流 DSL 定义。

        优先从指定版本加载，否则从工作流当前定义加载。

        Args:
            run: 运行实例

        Returns:
            DSL 定义字典
        """
        if run.revision_id:
            stmt = select(WorkflowRevision).where(
                WorkflowRevision.id == run.revision_id
            )
            revision = self._db.execute(stmt).scalar_one_or_none()
            if revision:
                return json.loads(revision.definition)

        stmt = select(Workflow).where(Workflow.id == run.workflow_id)
        workflow = self._db.execute(stmt).scalar_one_or_none()
        if workflow and workflow.definition:
            return json.loads(workflow.definition)

        raise WorkflowError(f"无法加载工作流定义: run_id={run.id}")

    def _create_step_run(
        self, run_id: int, step_index: int, node: ASTNode
    ) -> WorkflowStepRun:
        """
        创建步骤运行记录。

        Args:
            run_id: 运行实例 ID
            step_index: 步骤索引
            node: AST 节点

        Returns:
            创建的步骤运行记录
        """
        step_run = WorkflowStepRun(
            run_id=run_id,
            step_index=step_index,
            step_name=node.name,
            step_mode=node.mode,
            status=StepStatus.running,
            started_at=datetime.now(timezone.utc),
        )
        self._db.add(step_run)
        self._db.flush()
        return step_run

    def _complete_step_run(
        self, step_run: WorkflowStepRun, runtime: WorkflowRuntime
    ) -> None:
        """
        标记步骤运行完成。

        Args:
            step_run: 步骤运行记录
            runtime: 运行时实例
        """
        step_run.status = StepStatus.completed
        step_run.completed_at = datetime.now(timezone.utc)

        result = runtime.context.get("step_results", {}).get(step_run.step_name)
        if result is not None:
            output_str = json.dumps(result, ensure_ascii=False)
            if len(output_str.encode("utf-8")) > DEFAULT_PAYLOAD_SPILL_THRESHOLD:
                runtime.spill_payload(
                    f"step_{step_run.step_index}_output", result
                )
                step_run.output_data = json.dumps({"spilled": True})
            else:
                step_run.output_data = output_str

        self._db.flush()

    def _fail_step_run(self, step_run: WorkflowStepRun, error: str) -> None:
        """
        标记步骤运行失败。

        Args:
            step_run: 步骤运行记录
            error: 错误信息
        """
        step_run.status = StepStatus.failed
        step_run.error_message = error
        step_run.completed_at = datetime.now(timezone.utc)
        self._db.flush()

    def _fail_run(self, run: WorkflowRun, error: str) -> None:
        """
        标记运行失败。

        Args:
            run: 运行实例
            error: 错误信息
        """
        run.status = RunStatus.failed
        run.error_message = error
        run.completed_at = datetime.now(timezone.utc)
        self._db.flush()

    def replay_step(
        self, run_id: int, step_index: int, context: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        重放指定步骤。

        从已完成的运行中加载上下文，重新执行指定步骤。

        Args:
            run_id: 运行实例 ID
            step_index: 步骤索引
            context: 可选的上下文覆盖

        Returns:
            重放结果

        Raises:
            WorkflowError: 运行不存在或步骤不存在
        """
        run = self._workflow_service.get_run(run_id)
        if run is None:
            raise WorkflowError(f"运行实例不存在: id={run_id}")

        step_runs = self._workflow_service.get_step_runs(run_id)
        target_step = None
        for sr in step_runs:
            if sr.step_index == step_index:
                target_step = sr
                break

        if target_step is None:
            raise WorkflowError(f"步骤不存在: run_id={run_id}, step_index={step_index}")

        definition = self._load_definition(run)
        compiler = WorkflowCompiler()
        ast_nodes = compiler.compile(definition)

        if step_index >= len(ast_nodes):
            raise WorkflowError(
                f"步骤索引超出范围: step_index={step_index}, max={len(ast_nodes) - 1}"
            )

        target_node = ast_nodes[step_index]

        initial_payload = self._resolve_initial_payload(run)
        if context is not None:
            initial_payload.update(context)

        runtime = WorkflowRuntime(self._db, run, self._registry)
        runtime.initialize(initial_payload)

        for i in range(step_index):
            runtime._execute_node(ast_nodes[i])

        runtime._execute_node(target_node)

        result = runtime.context.get("step_results", {}).get(target_node.name)
        return result

    def _resolve_initial_payload(self, run: WorkflowRun) -> Dict[str, Any]:
        """
        解析运行实例的初始 payload。

        Args:
            run: 运行实例

        Returns:
            初始 payload 字典
        """
        if run.payload:
            return json.loads(run.payload)

        spill_manager = PayloadSpillManager(self._db, run.id)
        spilled = spill_manager.load("initial_payload")
        if spilled is not None:
            return spilled

        return {}
