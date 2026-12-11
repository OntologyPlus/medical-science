"""
Agent Graph 状态管理模块

提供类型安全的状态键常量和状态访问器，

状态使用 TypedDict 管理，所有状态读写都通过 AgentStateAccessor 进行，
禁止直接操作底层 dict。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, NotRequired, TypedDict


class FinishReason(str, Enum):
    """图执行结束原因"""
    MAX_ITERATIONS = "max_iterations"
    FINAL_ANSWER = "final_answer"
    ERROR = "error"
    CANCELLED = "cancelled"
    GOAL_ACHIEVED = "goal_achieved"
    MANUAL_STOP = "manual_stop"


class NodeType(str, Enum):
    """节点类型"""
    REASONING = "reasoning"
    ACTION = "action"
    OBSERVATION = "observation"
    FINAL_ANSWER = "final_answer"
    PLAN_GENERATION = "plan_generation"
    STEP_EXECUTION = "step_execution"
    GOAL_EVALUATION = "goal_evaluation"
    SUMMARY = "summary"
    DIRECT_ANSWER = "direct_answer"
    LIMIT_EXCEEDED = "limit_exceeded"


class GraphMode(str, Enum):
    """图执行模式"""
    REACT = "react"
    PLAN_AND_EXECUTE = "plan_and_execute"


@dataclass
class ToolCall:
    """工具调用描述"""
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    result: str | None = None
    error: str | None = None
    call_id: str = ""

    def __post_init__(self) -> None:
        if not self.call_id:
            self.call_id = f"tc_{int(time.time() * 1000)}"


@dataclass
class ObservationEntry:
    """单次观察记录"""
    tool_call: ToolCall
    result: str = ""
    timestamp: float = field(default_factory=time.time)


@dataclass
class Message:
    """对话消息"""
    role: str  # "user" | "assistant" | "system" | "tool"
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None
    timestamp: float = field(default_factory=time.time)


class AgentStateKeys:
    """
    共享状态键常量

    所有图节点通过此常量集读写共享状态，避免硬编码字符串。
    """

    USER_MESSAGE = "user_message"
    MESSAGES = "messages"
    OBSERVATION_HISTORY = "observation_history"
    CURRENT_ITERATION = "current_iteration"
    MAX_ITERATIONS = "max_iterations"
    TOOL_CALLS = "tool_calls"
    AWAITING_APPROVAL = "awaiting_approval"
    FINAL_ANSWER = "final_answer"
    FINISH_REASON = "finish_reason"
    SYSTEM_PROMPT = "system_prompt"
    GRAPH_MODE = "graph_mode"
    THOUGHT = "thought"
    NEXT_ACTION = "next_action"
    PLAN = "plan"
    CURRENT_STEP_INDEX = "current_step_index"
    GOAL_SCORE = "goal_score"
    METADATA = "metadata"
    CANCELLED = "cancelled"
    CONTEXT_WINDOW = "context_window"
    NODE_EVENTS = "node_events"


class AgentState(TypedDict):
    """
    Agent 图共享状态定义

    所有状态字段都是可选的，节点按需读写。
    """
    user_message: NotRequired[str]
    messages: NotRequired[list[Message]]
    observation_history: NotRequired[list[ObservationEntry]]
    current_iteration: NotRequired[int]
    max_iterations: NotRequired[int]
    tool_calls: NotRequired[list[ToolCall]]
    awaiting_approval: NotRequired[bool]
    final_answer: NotRequired[str]
    finish_reason: NotRequired[FinishReason]
    system_prompt: NotRequired[str]
    graph_mode: NotRequired[GraphMode]
    thought: NotRequired[str]
    next_action: NotRequired[str]
    plan: NotRequired[list[dict[str, Any]]]
    current_step_index: NotRequired[int]
    goal_score: NotRequired[float]
    metadata: NotRequired[dict[str, Any]]
    cancelled: NotRequired[bool]
    context_window: NotRequired[int]
    node_events: NotRequired[list[dict[str, Any]]]


class AgentStateAccessor:
    """
    类型化状态访问器

    提供对 AgentState 的类型安全读写操作，
    禁止直接操作底层 dict，所有状态变更都经过此访问器。


    使用示例:
        state: AgentState = {}
        accessor = AgentStateAccessor(state)
        accessor.set_user_message("你好")
        msg = accessor.get_user_message()
    """

    def __init__(self, state: AgentState) -> None:
        self._state = state

    @property
    def state(self) -> AgentState:
        return self._state

    def get(self, key: str, default: Any = None) -> Any:
        return self._state.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._state[key] = value

    def get_user_message(self) -> str | None:
        return self._state.get(AgentStateKeys.USER_MESSAGE)

    def set_user_message(self, message: str) -> None:
        self._state[AgentStateKeys.USER_MESSAGE] = message

    def get_messages(self) -> list[Message]:
        return self._state.get(AgentStateKeys.MESSAGES, [])

    def set_messages(self, messages: list[Message]) -> None:
        self._state[AgentStateKeys.MESSAGES] = messages

    def append_message(self, message: Message) -> None:
        messages = self.get_messages()
        messages.append(message)
        self._state[AgentStateKeys.MESSAGES] = messages

    def get_observation_history(self) -> list[ObservationEntry]:
        return self._state.get(AgentStateKeys.OBSERVATION_HISTORY, [])

    def set_observation_history(self, entries: list[ObservationEntry]) -> None:
        self._state[AgentStateKeys.OBSERVATION_HISTORY] = entries

    def append_observation(self, entry: ObservationEntry) -> None:
        history = self.get_observation_history()
        history.append(entry)
        self._state[AgentStateKeys.OBSERVATION_HISTORY] = history

    def get_current_iteration(self) -> int:
        return self._state.get(AgentStateKeys.CURRENT_ITERATION, 0)

    def set_current_iteration(self, iteration: int) -> None:
        self._state[AgentStateKeys.CURRENT_ITERATION] = iteration

    def increment_iteration(self) -> int:
        current = self.get_current_iteration()
        new_val = current + 1
        self.set_current_iteration(new_val)
        return new_val

    def get_max_iterations(self) -> int:
        return self._state.get(AgentStateKeys.MAX_ITERATIONS, 10)

    def set_max_iterations(self, max_iter: int) -> None:
        self._state[AgentStateKeys.MAX_ITERATIONS] = max_iter

    def get_tool_calls(self) -> list[ToolCall]:
        return self._state.get(AgentStateKeys.TOOL_CALLS, [])

    def set_tool_calls(self, calls: list[ToolCall]) -> None:
        self._state[AgentStateKeys.TOOL_CALLS] = calls

    def is_awaiting_approval(self) -> bool:
        return self._state.get(AgentStateKeys.AWAITING_APPROVAL, False)

    def set_awaiting_approval(self, value: bool) -> None:
        self._state[AgentStateKeys.AWAITING_APPROVAL] = value

    def get_final_answer(self) -> str | None:
        return self._state.get(AgentStateKeys.FINAL_ANSWER)

    def set_final_answer(self, answer: str) -> None:
        self._state[AgentStateKeys.FINAL_ANSWER] = answer

    def get_finish_reason(self) -> FinishReason | None:
        return self._state.get(AgentStateKeys.FINISH_REASON)

    def set_finish_reason(self, reason: FinishReason) -> None:
        self._state[AgentStateKeys.FINISH_REASON] = reason

    def get_system_prompt(self) -> str | None:
        return self._state.get(AgentStateKeys.SYSTEM_PROMPT)

    def set_system_prompt(self, prompt: str) -> None:
        self._state[AgentStateKeys.SYSTEM_PROMPT] = prompt

    def get_graph_mode(self) -> GraphMode:
        return self._state.get(AgentStateKeys.GRAPH_MODE, GraphMode.REACT)

    def set_graph_mode(self, mode: GraphMode) -> None:
        self._state[AgentStateKeys.GRAPH_MODE] = mode

    def get_thought(self) -> str | None:
        return self._state.get(AgentStateKeys.THOUGHT)

    def set_thought(self, thought: str) -> None:
        self._state[AgentStateKeys.THOUGHT] = thought

    def get_next_action(self) -> str | None:
        return self._state.get(AgentStateKeys.NEXT_ACTION)

    def set_next_action(self, action: str) -> None:
        self._state[AgentStateKeys.NEXT_ACTION] = action

    def get_plan(self) -> list[dict[str, Any]]:
        return self._state.get(AgentStateKeys.PLAN, [])

    def set_plan(self, plan: list[dict[str, Any]]) -> None:
        self._state[AgentStateKeys.PLAN] = plan

    def get_current_step_index(self) -> int:
        return self._state.get(AgentStateKeys.CURRENT_STEP_INDEX, 0)

    def set_current_step_index(self, index: int) -> None:
        self._state[AgentStateKeys.CURRENT_STEP_INDEX] = index

    def get_goal_score(self) -> float | None:
        return self._state.get(AgentStateKeys.GOAL_SCORE)

    def set_goal_score(self, score: float) -> None:
        self._state[AgentStateKeys.GOAL_SCORE] = score

    def get_metadata(self) -> dict[str, Any]:
        return self._state.get(AgentStateKeys.METADATA, {})

    def set_metadata(self, metadata: dict[str, Any]) -> None:
        self._state[AgentStateKeys.METADATA] = metadata

    def update_metadata(self, **kwargs: Any) -> None:
        meta = self.get_metadata()
        meta.update(kwargs)
        self._state[AgentStateKeys.METADATA] = meta

    def is_cancelled(self) -> bool:
        return self._state.get(AgentStateKeys.CANCELLED, False)

    def set_cancelled(self, value: bool) -> None:
        self._state[AgentStateKeys.CANCELLED] = value

    def get_context_window(self) -> int:
        return self._state.get(AgentStateKeys.CONTEXT_WINDOW, 4000)

    def set_context_window(self, size: int) -> None:
        self._state[AgentStateKeys.CONTEXT_WINDOW] = size

    def get_node_events(self) -> list[dict[str, Any]]:
        return self._state.get(AgentStateKeys.NODE_EVENTS, [])

    def append_node_event(self, event: dict[str, Any]) -> None:
        events = self.get_node_events()
        events.append(event)
        self._state[AgentStateKeys.NODE_EVENTS] = events
