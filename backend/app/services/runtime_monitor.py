"""
运行时监控服务 —— 运行时控制台的后端核心。

追踪所有正在运行的 AI 任务（workflow_run, agent_run, skill_execute 等），
实时统计 token 使用量、执行进度、状态，支持一键终止长任务。
"""
from __future__ import annotations

import enum
import logging
import threading
import time
import uuid
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Protocol

from sqlalchemy.orm import Session

from app.database import get_db
from app.models.workflow import WorkflowRun, WorkflowStepRun, RunStatus

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class TaskType(str, enum.Enum):
    """AI 任务类型。"""
    workflow_run = "workflow_run"
    agent_run = "agent_run"
    skill_execute = "skill_execute"
    wiki_process = "wiki_process"
    rag_search = "rag_search"
    llm_call = "llm_call"
    document_distill = "document_distill"
    custom = "custom"


class TaskStatus(str, enum.Enum):
    """任务运行状态。"""
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"
    paused = "paused"


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

class TaskRecord:
    """
    运行时任务的内存记录。

    为每个正在运行的任务创建一条记录，追踪其状态、进度、token 消耗等。
    """

    def __init__(
        self,
        task_id: str,
        task_type: TaskType,
        name: str,
        user_id: Optional[int] = None,
        parent_task_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.task_id = task_id
        self.task_type = task_type
        self.name = name
        self.user_id = user_id
        self.parent_task_id = parent_task_id
        self.status = TaskStatus.pending
        self.metadata: Dict[str, Any] = metadata or {}

        self.progress: float = 0.0              # 0.0 - 1.0
        self.progress_label: str = ""            # 人类可读的进度描述
        self.total_tokens: int = 0               # 累计 token 消耗
        self.prompt_tokens: int = 0
        self.completion_tokens: int = 0

        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.error_message: Optional[str] = None

        self.cancel_requested = False
        self._cancel_event = threading.Event()

        # DB 关联 ID（如果有）
        self.db_run_id: Optional[int] = None

    def start(self) -> None:
        """标记任务开始运行。"""
        self.status = TaskStatus.running
        self.started_at = datetime.utcnow()

    def update_progress(self, progress: float, label: str = "") -> None:
        """
        更新任务进度。

        Args:
            progress: 进度值 0.0 - 1.0
            label: 可选的人类可读进度描述
        """
        self.progress = max(0.0, min(1.0, progress))
        if label:
            self.progress_label = label

    def add_tokens(self, total: int, prompt: int = 0, completion: int = 0) -> None:
        """累加 token 消耗。"""
        self.total_tokens += total
        self.prompt_tokens += prompt
        self.completion_tokens += completion

    def complete(self) -> None:
        """标记任务成功完成。"""
        self.status = TaskStatus.completed
        self.completed_at = datetime.utcnow()
        self.progress = 1.0

    def fail(self, error: str) -> None:
        """标记任务失败。"""
        self.status = TaskStatus.failed
        self.completed_at = datetime.utcnow()
        self.error_message = error

    def request_cancel(self) -> None:
        """请求取消任务（由外部 API 触发）。"""
        self.cancel_requested = True
        self._cancel_event.set()
        logger.info(f"Cancel requested for task {self.task_id}")

    def is_cancelled(self) -> bool:
        """检查是否有取消请求。"""
        return self._cancel_event.is_set()

    def wait_for_cancel(self, timeout: float = 0.1) -> bool:
        """
        阻塞等待取消信号，供任务内部轮询使用。

        Args:
            timeout: 等待超时时间（秒）

        Returns:
            True 如果收到取消信号
        """
        return self._cancel_event.wait(timeout=timeout)

    @property
    def duration_seconds(self) -> Optional[float]:
        """任务执行时长（秒）。"""
        if self.started_at:
            end = self.completed_at or datetime.utcnow()
            return (end - self.started_at).total_seconds()
        return None

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典（用于 API 响应）。"""
        return {
            "task_id": self.task_id,
            "task_type": self.task_type.value,
            "name": self.name,
            "user_id": self.user_id,
            "parent_task_id": self.parent_task_id,
            "status": self.status.value,
            "progress": self.progress,
            "progress_label": self.progress_label,
            "total_tokens": self.total_tokens,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds,
            "error_message": self.error_message,
            "cancel_requested": self.cancel_requested,
            "db_run_id": self.db_run_id,
            "metadata": self.metadata,
        }


# ---------------------------------------------------------------------------
# RuntimeMonitor
# ---------------------------------------------------------------------------

class RuntimeMonitor:
    """
    运行时监控服务。

    单例模式，全局追踪所有 AI 任务。提供：
    - 任务注册、状态更新、进度追踪
    - token 使用量统计
    - 取消信号传递
    - 运行时统计信息
    - 与数据库 WorkflowRun 同步
    """

    def __init__(self) -> None:
        self._tasks: Dict[str, TaskRecord] = {}
        self._lock = threading.RLock()
        self._token_history: List[Dict[str, Any]] = []
        self._max_history = 1000

    # ── 任务管理 ────────────────────────────────────────────────

    def register(
        self,
        task_type: TaskType,
        name: str,
        user_id: Optional[int] = None,
        parent_task_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        db: Optional[Session] = None,
    ) -> TaskRecord:
        """
        注册一个新任务。

        Args:
            task_type: 任务类型
            name: 任务名称
            user_id: 发起用户 ID
            parent_task_id: 父任务 ID（子任务场景）
            metadata: 附加元数据
            db: 可选的数据库会话，用于同步到 WorkflowRun

        Returns:
            新创建的 TaskRecord
        """
        task_id = str(uuid.uuid4())
        record = TaskRecord(
            task_id=task_id,
            task_type=task_type,
            name=name,
            user_id=user_id,
            parent_task_id=parent_task_id,
            metadata=metadata,
        )

        with self._lock:
            self._tasks[task_id] = record

        logger.info(f"Task registered: {task_id} ({task_type.value} - {name})")
        return record

    def get(self, task_id: str) -> Optional[TaskRecord]:
        """获取任务记录。"""
        return self._tasks.get(task_id)

    def list_tasks(
        self,
        status: Optional[TaskStatus] = None,
        task_type: Optional[TaskType] = None,
        user_id: Optional[int] = None,
        limit: int = 100,
    ) -> List[TaskRecord]:
        """
        列出任务。

        Args:
            status: 按状态过滤
            task_type: 按类型过滤
            user_id: 按用户过滤
            limit: 最大返回数量
        """
        with self._lock:
            tasks = list(self._tasks.values())

        if status:
            tasks = [t for t in tasks if t.status == status]
        if task_type:
            tasks = [t for t in tasks if t.task_type == task_type]
        if user_id is not None:
            tasks = [t for t in tasks if t.user_id == user_id]

        tasks.sort(key=lambda t: t.started_at or datetime.min, reverse=True)
        return tasks[:limit]

    def list_running(self) -> List[TaskRecord]:
        """获取所有正在运行的任务。"""
        return self.list_tasks(status=TaskStatus.running)

    def cancel(self, task_id: str) -> bool:
        """
        请求终止指定任务。

        Returns:
            True 如果任务存在且成功发送取消信号
        """
        task = self._tasks.get(task_id)
        if not task:
            return False

        if task.status not in (TaskStatus.running, TaskStatus.pending):
            logger.warning(f"Cannot cancel task {task_id}: status={task.status.value}")
            return False

        task.request_cancel()

        # 同步数据库状态
        if task.db_run_id:
            try:
                db_gen = get_db()
                db = next(db_gen)
                run = db.query(WorkflowRun).filter(
                    WorkflowRun.id == task.db_run_id
                ).first()
                if run:
                    run.status = RunStatus.cancelled
                    db.commit()
            except Exception as e:
                logger.error(f"Failed to sync cancel to DB: {e}")
            finally:
                try:
                    db_gen.close()  # type: ignore
                except Exception:
                    pass

        return True

    def cancel_all(self, task_type: Optional[TaskType] = None) -> int:
        """
        批量终止任务。

        Returns:
            成功取消的任务数量
        """
        tasks = self.list_tasks(status=TaskStatus.running, task_type=task_type)
        count = 0
        for task in tasks:
            if self.cancel(task.task_id):
                count += 1
        return count

    # ── 进度与 Token ────────────────────────────────────────────

    def update_progress(
        self, task_id: str, progress: float, label: str = ""
    ) -> bool:
        """更新任务进度。"""
        task = self._tasks.get(task_id)
        if not task:
            return False
        task.update_progress(progress, label)
        return True

    def record_tokens(
        self,
        task_id: str,
        total: int,
        prompt: int = 0,
        completion: int = 0,
    ) -> bool:
        """记录 token 消耗。"""
        task = self._tasks.get(task_id)
        if not task:
            return False
        task.add_tokens(total, prompt, completion)

        self._token_history.append({
            "task_id": task_id,
            "total": total,
            "prompt": prompt,
            "completion": completion,
            "timestamp": datetime.utcnow().isoformat(),
        })

        # 控制历史记录大小
        if len(self._token_history) > self._max_history:
            self._token_history = self._token_history[-self._max_history:]

        return True

    # ── 生命周期 ────────────────────────────────────────────────

    def mark_completed(self, task_id: str) -> None:
        """标记任务成功完成。"""
        task = self._tasks.get(task_id)
        if task:
            task.complete()
            logger.info(f"Task completed: {task_id} ({task.duration_seconds:.1f}s)")
            self._sync_to_db(task)

    def mark_failed(self, task_id: str, error: str) -> None:
        """标记任务失败。"""
        task = self._tasks.get(task_id)
        if task:
            task.fail(error)
            logger.error(f"Task failed: {task_id} - {error}")
            self._sync_to_db(task)

    def cleanup_finished(
        self, older_than_seconds: float = 3600, max_keep: int = 500
    ) -> int:
        """
        清理已完成的任务记录。

        Args:
            older_than_seconds: 清理超过此时长的已完成任务
            max_keep: 最多保留的已完成任务数量

        Returns:
            清理的任务数量
        """
        with self._lock:
            now = datetime.utcnow()
            to_remove = []

            finished_tasks = [
                t for t in self._tasks.values()
                if t.status in (TaskStatus.completed, TaskStatus.failed, TaskStatus.cancelled)
            ]

            finished_tasks.sort(
                key=lambda t: t.completed_at or datetime.min, reverse=True
            )

            for task in finished_tasks[max_keep:]:
                if task.completed_at:
                    age = (now - task.completed_at).total_seconds()
                    if age > older_than_seconds:
                        to_remove.append(task.task_id)

            for tid in to_remove:
                del self._tasks[tid]

        if to_remove:
            logger.info(f"Cleaned up {len(to_remove)} finished tasks")

        return len(to_remove)

    # ── 统计信息 ────────────────────────────────────────────────

    def get_stats(self) -> Dict[str, Any]:
        """
        获取运行时统计信息。

        包括：
        - 各状态任务数量
        - token 使用统计
        - 最耗时的任务
        - 最消耗 token 的任务
        """
        with self._lock:
            tasks = list(self._tasks.values())

        status_counts: Dict[str, int] = {}
        type_counts: Dict[str, int] = {}
        total_tokens = 0
        running_count = 0

        for task in tasks:
            status_counts.setdefault(task.status.value, 0)
            status_counts[task.status.value] += 1

            type_counts.setdefault(task.task_type.value, 0)
            type_counts[task.task_type.value] += 1

            total_tokens += task.total_tokens

            if task.status == TaskStatus.running:
                running_count += 1

        # Top 5 longest running (completed) tasks
        completed = [
            t for t in tasks
            if t.status == TaskStatus.completed and t.duration_seconds is not None
        ]
        completed.sort(key=lambda t: t.duration_seconds or 0, reverse=True)
        top_longest = [
            {
                "task_id": t.task_id,
                "name": t.name,
                "duration_seconds": t.duration_seconds,
            }
            for t in completed[:5]
        ]

        # Top 5 most token-consuming tasks
        token_tasks = [t for t in tasks if t.total_tokens > 0]
        token_tasks.sort(key=lambda t: t.total_tokens, reverse=True)
        top_tokens = [
            {
                "task_id": t.task_id,
                "name": t.name,
                "total_tokens": t.total_tokens,
            }
            for t in token_tasks[:5]
        ]

        # Recent token history (last 20 entries)
        recent_tokens = self._token_history[-20:]

        return {
            "total_tasks": len(tasks),
            "running_tasks": running_count,
            "status_counts": status_counts,
            "type_counts": type_counts,
            "total_tokens_consumed": total_tokens,
            "total_prompt_tokens": sum(t.prompt_tokens for t in tasks),
            "total_completion_tokens": sum(t.completion_tokens for t in tasks),
            "top_longest_tasks": top_longest,
            "top_token_tasks": top_tokens,
            "recent_token_history": recent_tokens,
            "task_memory_count": len(tasks),
        }

    # ── 上下文管理器装饰器 ──────────────────────────────────────

    def run_with_tracking(
        self,
        task_type: TaskType,
        name: str,
        user_id: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Callable:
        """
        装饰器 / 上下文管理器：自动追踪函数执行。

        用法：
            @monitor.run_with_tracking(TaskType.workflow_run, "My Workflow")
            def my_workflow():
                ...
        """
        def decorator(fn: Callable) -> Callable:
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                task = self.register(
                    task_type=task_type,
                    name=name,
                    user_id=user_id,
                    metadata=metadata,
                )
                task.start()
                try:
                    result = fn(*args, **kwargs)
                    self.mark_completed(task.task_id)
                    return result
                except Exception as e:
                    self.mark_failed(task.task_id, str(e))
                    raise
            return wrapper
        return decorator

    # ── 内部方法 ────────────────────────────────────────────────

    def _sync_to_db(self, task: TaskRecord) -> None:
        """将任务状态同步到 WorkflowRun 数据库表。"""
        if not task.db_run_id:
            return

        try:
            db_gen = get_db()
            db = next(db_gen)
            run = db.query(WorkflowRun).filter(
                WorkflowRun.id == task.db_run_id
            ).first()
            if run:
                status_map = {
                    TaskStatus.completed: RunStatus.completed,
                    TaskStatus.failed: RunStatus.failed,
                    TaskStatus.cancelled: RunStatus.cancelled,
                }
                db_status = status_map.get(task.status)
                if db_status:
                    run.status = db_status
                if task.error_message:
                    run.error_message = task.error_message
                if task.completed_at:
                    run.completed_at = task.completed_at
                db.commit()
        except Exception as e:
            logger.error(f"Failed to sync task to DB: {e}")
        finally:
            try:
                db_gen.close()  # type: ignore
            except Exception:
                pass


runtime_monitor = RuntimeMonitor()
