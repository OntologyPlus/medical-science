"""
StateGraph 核心执行器

StateGraph 是 Agent 运行的核心引擎，负责：
- 管理节点和边的注册
- 按边调度逻辑依次执行节点
- 发布 SSE 流式事件
- 处理取消和错误

"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import defaultdict
from enum import Enum, auto
from typing import Any, AsyncGenerator

from .edges import END, START, EdgeDispatcher
from .nodes import GraphNode
from .state import (
    AgentState,
    AgentStateAccessor,
    FinishReason,
    GraphMode,
)

logger = logging.getLogger(__name__)


class GraphState(str, Enum):
    """图执行状态"""
    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class EventType(str, Enum):
    """事件类型，用于 SSE 流"""
    NODE_START = "node_start"
    NODE_END = "node_end"
    NODE_ERROR = "node_error"
    THOUGHT = "thought"
    ACTION = "action"
    OBSERVATION = "observation"
    FINAL_ANSWER = "final_answer"
    STATE_UPDATE = "state_update"
    GRAPH_START = "graph_start"
    GRAPH_END = "graph_end"
    ERROR = "error"


class SSEEvent:
    """
    SSE 事件封装

    用于向客户端推送流式事件。
    """

    def __init__(
        self,
        event_type: EventType,
        data: dict[str, Any],
        event_id: int | None = None,
    ) -> None:
        self.event_type = event_type
        self.data = data
        self.event_id = event_id
        self.timestamp = time.time()

    def to_sse_string(self) -> str:
        """
        序列化为 SSE 格式字符串

        格式:
            id: <event_id>
            event: <event_type>
            data: <json_data>
        """
        parts = []
        if self.event_id is not None:
            parts.append(f"id: {self.event_id}")
        parts.append(f"event: {self.event_type.value}")
        parts.append(f"data: {json.dumps(self.data, ensure_ascii=False, default=str)}")
        parts.append("")
        return "\n".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_type": self.event_type.value,
            "data": self.data,
            "event_id": self.event_id,
            "timestamp": self.timestamp,
        }


class EventPublisher:
    """
    事件发布器

    负责收集图执行过程中产生的事件，支持同步回调和异步队列两种模式。
    """

    def __init__(self) -> None:
        self._callbacks: list[Any] = []
        self._queue: asyncio.Queue[SSEEvent] | None = None
        self._event_counter = 0

    def set_async_queue(self, queue: asyncio.Queue[SSEEvent]) -> None:
        self._queue = queue

    def on_event(self, callback: Any) -> None:
        self._callbacks.append(callback)

    def publish(self, event: SSEEvent) -> None:
        self._event_counter += 1
        if event.event_id is None:
            event.event_id = self._event_counter

        for cb in self._callbacks:
            try:
                if asyncio.iscoroutinefunction(cb):
                    asyncio.create_task(cb(event))
                else:
                    cb(event)
            except Exception as e:
                logger.warning(f"Event callback error: {e}")

        if self._queue:
            try:
                self._queue.put_nowait(event)
            except asyncio.QueueFull:
                logger.warning("Event queue is full, dropping event")


class StateGraph:
    """
    StateGraph 核心执行器

    一张由节点（Node）和条件边（Edge）组成的有向图，
    在运行时按边调度逻辑依次执行节点。


    使用示例:
        graph = StateGraph(name="react-agent", mode=GraphMode.REACT)
        graph.add_node(ReasoningNode("reasoning"))
        graph.add_node(ActionNode("action"))
        graph.add_node(ObservationNode("observation"))
        graph.add_node(FinalAnswerNode("final_answer"))
        graph.set_dispatcher(ReActEdgeDispatcher())
        graph.set_entry_node("reasoning")

        result = await graph.invoke(initial_state)
    """

    def __init__(
        self,
        name: str = "agent_graph",
        mode: GraphMode = GraphMode.REACT,
    ) -> None:
        self.name = name
        self.mode = mode
        self._nodes: dict[str, GraphNode] = {}
        self._dispatcher: EdgeDispatcher | None = None
        self._entry_node: str | None = None
        self._event_publisher = EventPublisher()
        self._state = GraphState.CREATED
        self._max_execution_time: float = 300.0

    def add_node(self, node: GraphNode) -> None:
        """
        注册一个节点到图中

        Args:
            node: 图节点实例
        """
        if node.name in self._nodes:
            logger.warning(f"Node '{node.name}' already exists, replacing")
        self._nodes[node.name] = node
        logger.debug(f"Registered node: {node.name}")

    def add_nodes(self, nodes: list[GraphNode]) -> None:
        for node in nodes:
            self.add_node(node)

    def set_dispatcher(self, dispatcher: EdgeDispatcher) -> None:
        """设置边调度器"""
        self._dispatcher = dispatcher

    def set_entry_node(self, node_name: str) -> None:
        """设置图入口节点"""
        if node_name not in self._nodes:
            raise ValueError(f"Entry node '{node_name}' is not registered")
        self._entry_node = node_name

    def set_max_execution_time(self, seconds: float) -> None:
        """设置图最大执行时间（秒）"""
        self._max_execution_time = seconds

    def get_event_publisher(self) -> EventPublisher:
        return self._event_publisher

    def on_event(self, callback: Any) -> None:
        self._event_publisher.on_event(callback)

    def get_node(self, name: str) -> GraphNode | None:
        return self._nodes.get(name)

    def get_all_nodes(self) -> dict[str, GraphNode]:
        return dict(self._nodes)

    @property
    def state(self) -> GraphState:
        return self._state

    async def invoke(self, initial_state: AgentState | None = None) -> AgentState:
        """
        同步执行图，返回最终状态

        Args:
            initial_state: 初始状态，为空时创建新状态

        Returns:
            最终状态

        Raises:
            RuntimeError: 图未正确配置或执行失败
        """
        final_state: AgentState = {}

        async for event in self.invoke_stream(initial_state):
            if event.event_type == EventType.GRAPH_END:
                final_state = event.data.get("state", {})

        return final_state

    async def invoke_stream(
        self, initial_state: AgentState | None = None
    ) -> AsyncGenerator[SSEEvent, None]:
        """
        流式执行图，通过异步生成器返回 SSE 事件

        Args:
            initial_state: 初始状态

        Yields:
            SSEEvent 实例
        """
        self._validate()

        state = initial_state or {}
        accessor = AgentStateAccessor(state)
        accessor.set_graph_mode(self.mode)

        start_time = time.time()
        self._state = GraphState.RUNNING

        graph_start_event = SSEEvent(
            EventType.GRAPH_START,
            {
                "graph_name": self.name,
                "graph_mode": self.mode.value,
                "entry_node": self._entry_node,
                "timestamp": time.time(),
            },
        )
        self._event_publisher.publish(graph_start_event)
        yield graph_start_event

        current_node_name = self._entry_node
        iteration = 0

        try:
            while current_node_name and current_node_name != END:
                if current_node_name not in self._nodes:
                    raise RuntimeError(f"Unknown node: {current_node_name}")

                elapsed = time.time() - start_time
                if elapsed > self._max_execution_time:
                    raise RuntimeError(
                        f"Graph execution timeout after {elapsed:.1f}s"
                    )

                if accessor.is_cancelled():
                    accessor.set_finish_reason(FinishReason.CANCELLED)
                    self._state = GraphState.CANCELLED
                    break

                accessor.increment_iteration()
                accessor.update_metadata(current_node=current_node_name)
                iteration = accessor.get_current_iteration()

                node = self._nodes[current_node_name]

                node_start_event = SSEEvent(
                    EventType.NODE_START,
                    {
                        "node_name": current_node_name,
                        "node_type": node.node_type.value,
                        "iteration": iteration,
                        "timestamp": time.time(),
                    },
                )
                self._event_publisher.publish(node_start_event)
                yield node_start_event

                state = await node(state)
                accessor = AgentStateAccessor(state)

                node_end_event = SSEEvent(
                    EventType.NODE_END,
                    {
                        "node_name": current_node_name,
                        "node_type": node.node_type.value,
                        "iteration": iteration,
                        "timestamp": time.time(),
                    },
                )
                self._event_publisher.publish(node_end_event)
                yield node_end_event

                if accessor.get_thought():
                    thought_event = SSEEvent(
                        EventType.THOUGHT,
                        {"thought": accessor.get_thought(), "timestamp": time.time()},
                    )
                    self._event_publisher.publish(thought_event)
                    yield thought_event

                if accessor.get_final_answer():
                    answer_event = SSEEvent(
                        EventType.FINAL_ANSWER,
                        {
                            "final_answer": accessor.get_final_answer(),
                            "finish_reason": accessor.get_finish_reason(),
                            "timestamp": time.time(),
                        },
                    )
                    self._event_publisher.publish(answer_event)
                    yield answer_event

                if self._dispatcher:
                    current_node_name = self._dispatcher.dispatch(state)
                else:
                    current_node_name = END

        except Exception as e:
            logger.error(f"Graph execution failed: {e}", exc_info=True)
            self._state = GraphState.FAILED
            accessor.set_finish_reason(FinishReason.ERROR)
            accessor.update_metadata(error=str(e))

            error_event = SSEEvent(
                EventType.ERROR,
                {"error": str(e), "timestamp": time.time()},
            )
            self._event_publisher.publish(error_event)
            yield error_event

        self._state = GraphState.COMPLETED

        graph_end_event = SSEEvent(
            EventType.GRAPH_END,
            {
                "graph_name": self.name,
                "state": state,
                "finish_reason": accessor.get_finish_reason(),
                "total_iterations": accessor.get_current_iteration(),
                "elapsed_time": time.time() - start_time,
                "timestamp": time.time(),
            },
        )
        self._event_publisher.publish(graph_end_event)
        yield graph_end_event

    def cancel(self, state: AgentState) -> None:
        """取消图执行"""
        accessor = AgentStateAccessor(state)
        accessor.set_cancelled(True)
        self._state = GraphState.CANCELLED
        logger.info(f"Graph '{self.name}' cancelled")

    def reset(self) -> None:
        """重置图状态"""
        self._state = GraphState.CREATED
        logger.debug(f"Graph '{self.name}' reset")

    def _validate(self) -> None:
        if not self._nodes:
            raise RuntimeError("Graph has no nodes")
        if not self._entry_node:
            raise RuntimeError("No entry node set")
        if self._entry_node not in self._nodes:
            raise RuntimeError(f"Entry node '{self._entry_node}' not registered")
        if not self._dispatcher:
            raise RuntimeError("No edge dispatcher set")

    def get_graph_info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "mode": self.mode.value,
            "state": self._state.value,
            "entry_node": self._entry_node,
            "nodes": list(self._nodes.keys()),
            "dispatcher": self._dispatcher.name if self._dispatcher else None,
            "max_execution_time": self._max_execution_time,
        }
