"""
运行时控制台 Router —— 提供前端运行时控制台的 API 端点。

端点列表：
- GET    /api/runtime/tasks           获取所有运行中任务列表
- GET    /api/runtime/tasks/{id}      获取单个任务详情
- POST   /api/runtime/tasks/{id}/cancel  终止任务
- GET    /api/runtime/stats           获取运行时统计信息
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.services.runtime_monitor import (
    runtime_monitor,
    TaskStatus,
    TaskType,
)

router = APIRouter(prefix="/api/runtime", tags=["runtime"])


@router.get("/tasks", summary="获取运行中任务列表")
def list_tasks(
    status: Optional[str] = Query(
        None, description="任务状态过滤: pending/running/completed/failed/cancelled/paused"
    ),
    task_type: Optional[str] = Query(
        None, description="任务类型过滤: workflow_run/agent_run/skill_execute/wiki_process/rag_search/llm_call/document_distill/custom"
    ),
    limit: int = Query(100, ge=1, le=500, description="最大返回数量"),
):
    """
    获取任务列表。

    默认返回所有状态的任务，可通过 status 和 task_type 参数过滤。
    """
    status_enum = None
    if status:
        try:
            status_enum = TaskStatus(status)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid status: {status}. Valid values: {[s.value for s in TaskStatus]}",
            )

    type_enum = None
    if task_type:
        try:
            type_enum = TaskType(task_type)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid task_type: {task_type}. Valid values: {[t.value for t in TaskType]}",
            )

    tasks = runtime_monitor.list_tasks(
        status=status_enum,
        task_type=type_enum,
        limit=limit,
    )

    return {
        "total": len(tasks),
        "tasks": [t.to_dict() for t in tasks],
    }


@router.get("/tasks/{task_id}", summary="获取单个任务详情")
def get_task(task_id: str):
    """
    获取指定任务的详细信息。

    包括状态、进度、token 消耗、执行时长等。
    """
    task = runtime_monitor.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")

    return task.to_dict()


@router.post("/tasks/{task_id}/cancel", summary="终止任务")
def cancel_task(task_id: str):
    """
    请求终止指定任务。

    任务会在下次检查取消信号时优雅退出。
    """
    success = runtime_monitor.cancel(task_id)
    if not success:
        task = runtime_monitor.get(task_id)
        if task:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot cancel task: current status is {task.status.value}",
            )
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")

    return {
        "message": "Cancel signal sent successfully",
        "task_id": task_id,
    }


@router.post("/tasks/cancel-all", summary="批量终止任务")
def cancel_all_tasks(
    task_type: Optional[str] = Query(
        None, description="可选，仅终止指定类型的任务"
    ),
):
    """
    批量终止所有运行中的任务。

    可通过 task_type 参数限定只终止特定类型的任务。
    """
    type_enum = None
    if task_type:
        try:
            type_enum = TaskType(task_type)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid task_type: {task_type}",
            )

    count = runtime_monitor.cancel_all(task_type=type_enum)

    return {
        "message": f"Cancel signal sent to {count} tasks",
        "cancelled_count": count,
    }


@router.get("/stats", summary="获取运行时统计信息")
def get_runtime_stats():
    """
    获取运行时统计信息。

    包括：
    - 各状态任务数量
    - token 使用统计
    - 最耗时任务 Top 5
    - 最消耗 token 任务 Top 5
    - 近期 token 消耗历史
    """
    return runtime_monitor.get_stats()


@router.post("/cleanup", summary="清理已完成任务记录")
def cleanup_finished_tasks(
    older_than_seconds: int = Query(3600, ge=60, description="清理超过此时长（秒）的已完成任务"),
    max_keep: int = Query(500, ge=10, description="最多保留的已完成任务数量"),
):
    """
    清理已完成的任务记录以释放内存。

    不会影响仍在运行的任务。
    """
    count = runtime_monitor.cleanup_finished(
        older_than_seconds=older_than_seconds,
        max_keep=max_keep,
    )
    return {
        "message": f"Cleaned up {count} finished tasks",
        "cleaned_count": count,
    }
