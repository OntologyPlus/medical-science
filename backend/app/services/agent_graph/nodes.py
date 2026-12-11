"""
Agent Graph 节点类型定义

节点是图中的执行单元，每个节点是一个 async callable，
接收当前状态并返回更新后的状态。

- ReasoningNode: LLM 推理，输出 thought + 下一步 action
- ActionNode: 解析工具调用请求，执行工具
- ObservationNode: 收集工具返回，写入观察历史
- FinalAnswerNode: 聚合结果，生成最终答案
- GoalEvaluationNode: 目标完成度打分
- SummarizingNode: 上下文压缩
- LimitExceededNode: 迭代超限处理
- PlanGenerationNode: 计划生成
- StepExecutionNode: 步骤执行
- DirectAnswerNode: 直接回答（跳过规划）
"""

from __future__ import annotations

import json
import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Callable, Protocol

from app.services.llm_service import llm_service

from .state import (
    AgentState,
    AgentStateAccessor,
    FinishReason,
    GraphMode,
    Message,
    NodeType,
    ObservationEntry,
    ToolCall,
)

logger = logging.getLogger(__name__)


class NodeOutput(Protocol):
    """节点执行输出协议"""
    next_node: str | None
    state: AgentState


class GraphNode(ABC):
    """
    图节点基类

    所有节点继承此类并实现 execute 方法。
    节点实例是 async callable，可直接作为图边调度的目标。

    属性:
        name: 节点唯一标识
        node_type: 节点类型
    """

    name: str
    node_type: NodeType

    def __init__(self, name: str, node_type: NodeType) -> None:
        self.name = name
        self.node_type = node_type

    async def __call__(self, state: AgentState) -> AgentState:
        """节点执行入口"""
        accessor = AgentStateAccessor(state)

        if accessor.is_cancelled():
            logger.info(f"Node {self.name} skipped: graph cancelled")
            return state

        try:
            logger.debug(f"Executing node: {self.name} (type={self.node_type.value})")
            result_state = await self.execute(state, accessor)

            event = {
                "node_name": self.name,
                "node_type": self.node_type.value,
                "event": "node_completed",
                "timestamp": time.time(),
            }
            accessor.append_node_event(event)

            return result_state
        except Exception as e:
            logger.error(f"Node {self.name} failed: {e}", exc_info=True)
            accessor.set_finish_reason(FinishReason.ERROR)
            accessor.update_metadata(error=str(e), failed_node=self.name)

            event = {
                "node_name": self.name,
                "node_type": self.node_type.value,
                "event": "node_failed",
                "error": str(e),
                "timestamp": time.time(),
            }
            accessor.append_node_event(event)

            return state

    @abstractmethod
    async def execute(self, state: AgentState, accessor: AgentStateAccessor) -> AgentState:
        """
        节点执行逻辑，子类必须实现

        Args:
            state: 当前图状态
            accessor: 类型化状态访问器

        Returns:
            更新后的状态
        """
        ...


class ReasoningNode(GraphNode):
    """
    推理节点

    调用 LLM 进行推理，分析当前上下文并决定下一步行动。
    输出 thought（思考过程）和 next_action（下一步动作名称）。

    """

    def __init__(
        self,
        name: str = "reasoning",
        system_prompt: str | None = None,
        tools_description: str | None = None,
    ) -> None:
        super().__init__(name, NodeType.REASONING)
        self.system_prompt = system_prompt
        self.tools_description = tools_description

    async def execute(
        self, state: AgentState, accessor: AgentStateAccessor
    ) -> AgentState:
        user_message = accessor.get_user_message() or ""
        current_messages = accessor.get_messages()
        observation_history = accessor.get_observation_history()

        system_prompt = (
            self.system_prompt
            or self._build_default_system(accessor)
        )

        conversation = self._build_conversation(
            user_message, current_messages, observation_history
        )

        response = await self._call_llm(system_prompt, conversation)

        thought, next_action = self._parse_llm_response(response)

        accessor.set_thought(thought)
        accessor.set_next_action(next_action)

        if thought:
            accessor.append_message(Message(role="assistant", content=thought))

        logger.info(
            f"ReasoningNode: thought={thought[:100]}..., next_action={next_action}"
        )

        return state

    def _build_default_system(self, accessor: AgentStateAccessor) -> str:
        tools_desc = self.tools_description or "无可用工具"
        base = (
            "你是一个智能助手，使用 ReAct 模式进行推理和行动。\n"
            "每一步你需要：\n"
            "1. Thought: 分析当前情况\n"
            "2. Action: 选择要执行的工具\n"
            "3. 等待 Observation: 工具返回结果\n\n"
            f"可用工具:\n{tools_desc}\n\n"
            "请按以下格式回复:\n"
            "Thought: <你的思考>\n"
            "Action: <工具名称>\n\n"
            "如果已经获得足够信息，回复:\n"
            "Thought: <你的思考>\n"
            "Action: FINAL_ANSWER"
        )
        custom_prompt = accessor.get_system_prompt()
        return custom_prompt or base

    def _build_conversation(
        self,
        user_message: str,
        messages: list[Message],
        observations: list[ObservationEntry],
    ) -> list[dict[str, str]]:
        conversation = []

        for msg in messages:
            conversation.append({"role": msg.role, "content": msg.content})

        if observations:
            obs_text = "\n".join(
                f"工具 {o.tool_call.name} 返回: {o.result}"
                for o in observations[-5:]
            )
            conversation.append({
                "role": "system",
                "content": f"最近的工具执行结果:\n{obs_text}",
            })

        if not conversation:
            conversation.append({"role": "user", "content": user_message})

        return conversation

    async def _call_llm(self, system_prompt: str, messages: list[dict]) -> str:
        def _sync_call() -> str:
            return llm_service.chat(
                messages=messages,
                system_prompt=system_prompt,
                temperature=0.7,
            )

        import asyncio
        return await asyncio.get_event_loop().run_in_executor(None, _sync_call)

    def _parse_llm_response(self, response: str) -> tuple[str, str]:
        lines = response.strip().split("\n")
        thought = ""
        action = ""

        for line in lines:
            line_stripped = line.strip()
            if line_stripped.lower().startswith("thought:"):
                thought = line_stripped[len("Thought:"):].strip()
            elif line_stripped.lower().startswith("action:"):
                action = line_stripped[len("Action:"):].strip()

        if not action:
            action = "FINAL_ANSWER"
            if not thought:
                thought = response.strip()

        return thought, action


class ActionNode(GraphNode):
    """
    行动节点

    解析推理节点的 next_action，匹配并执行对应工具。
    将工具调用结果写入状态。

    """

    def __init__(
        self,
        name: str = "action",
        tool_registry: dict[str, Callable[..., Any]] | None = None,
    ) -> None:
        super().__init__(name, NodeType.ACTION)
        self.tool_registry = tool_registry or {}

    def register_tool(self, tool_name: str, func: Callable[..., Any]) -> None:
        self.tool_registry[tool_name] = func

    async def execute(
        self, state: AgentState, accessor: AgentStateAccessor
    ) -> AgentState:
        next_action = accessor.get_next_action() or ""

        if not next_action or next_action == "FINAL_ANSWER":
            logger.debug("ActionNode: no action needed, skipping")
            return state

        tool_call = ToolCall(name=next_action, arguments=state.get("metadata", {}).get("tool_arguments", {}))

        if next_action in self.tool_registry:
            try:
                tool_func = self.tool_registry[next_action]
                result = await self._execute_tool(tool_func, tool_call)
                tool_call.result = str(result)
            except Exception as e:
                logger.error(f"Tool {next_action} failed: {e}")
                tool_call.error = str(e)
                tool_call.result = f"Error: {e}"
        else:
            tool_call.error = f"Tool '{next_action}' not found in registry"
            tool_call.result = tool_call.error

        accessor.set_tool_calls([tool_call])
        accessor.set_awaiting_approval(False)

        logger.info("ActionNode: executed %s", next_action)
        return state

    async def _execute_tool(
        self, func: Callable, tool_call: ToolCall
    ) -> Any:
        import asyncio

        if not getattr(func, "controlled_executor_adapter", False):
            raise PermissionError("Agent graphs require a controlled ToolExecutor adapter")

        if asyncio.iscoroutinefunction(func):
            return await func(**tool_call.arguments)
        else:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, lambda: func(**tool_call.arguments))


class ObservationNode(GraphNode):
    """
    观察节点

    收集 ActionNode 的工具执行结果，写入 OBSERVATION_HISTORY。
    为下一次推理提供上下文。

    """

    def __init__(self, name: str = "observation") -> None:
        super().__init__(name, NodeType.OBSERVATION)

    async def execute(
        self, state: AgentState, accessor: AgentStateAccessor
    ) -> AgentState:
        tool_calls = accessor.get_tool_calls()

        if not tool_calls:
            logger.debug("ObservationNode: no tool calls to observe")
            return state

        for tc in tool_calls:
            entry = ObservationEntry(
                tool_call=tc,
                result=tc.result or tc.error or "",
            )
            accessor.append_observation(entry)

        accessor.append_message(Message(
            role="tool",
            content=tool_calls[-1].result or tool_calls[-1].error or "",
            tool_call_id=tool_calls[-1].call_id,
        ))

        logger.info(f"ObservationNode: recorded {len(tool_calls)} observation(s)")
        return state


class FinalAnswerNode(GraphNode):
    """
    最终答案节点

    聚合所有推理和观察结果，生成最终回复。
    设置 FINISH_REASON 为 FINAL_ANSWER。

    """

    def __init__(
        self,
        name: str = "final_answer",
        system_prompt: str | None = None,
    ) -> None:
        super().__init__(name, NodeType.FINAL_ANSWER)
        self.system_prompt = system_prompt

    async def execute(
        self, state: AgentState, accessor: AgentStateAccessor
    ) -> AgentState:
        thought = accessor.get_thought() or ""
        user_message = accessor.get_user_message() or ""
        observations = accessor.get_observation_history()

        answer = self._synthesize_answer(
            user_message, thought, observations, accessor
        )

        accessor.set_final_answer(answer)
        accessor.set_finish_reason(FinishReason.FINAL_ANSWER)

        accessor.append_message(Message(role="assistant", content=answer))

        logger.info(f"FinalAnswerNode: generated answer ({len(answer)} chars)")
        return state

    def _synthesize_answer(
        self,
        user_message: str,
        thought: str,
        observations: list[ObservationEntry],
        accessor: AgentStateAccessor,
    ) -> str:
        if observations:
            obs_context = "\n".join(
                f"- {o.tool_call.name}: {o.result}"
                for o in observations
            )
            prompt = (
                f"用户问题: {user_message}\n\n"
                f"工具执行结果:\n{obs_context}\n\n"
                f"请基于以上工具执行结果，给出最终回答。"
            )

            system_prompt = (
                self.system_prompt
                or "你是一个专业助手。请基于工具执行结果给出准确、简洁的回答。"
            )

            try:
                import asyncio
                loop = asyncio.get_event_loop()
                answer = loop.run_in_executor(
                    None,
                    lambda: llm_service.chat(
                        messages=[{"role": "user", "content": prompt}],
                        system_prompt=system_prompt,
                        temperature=0.5,
                    ),
                )
                return str(answer)
            except Exception as e:
                logger.error(f"Failed to synthesize answer: {e}")
                return f"基于工具执行结果:\n{obs_context}"

        return thought or "已完成处理。"


class GoalEvaluationNode(GraphNode):
    """
    目标评估节点

    评估当前状态是否已达到用户目标，给出完成度分数（0.0-1.0）。
    用于判断是否需要继续迭代。

    """

    def __init__(
        self,
        name: str = "goal_evaluation",
        threshold: float = 0.8,
    ) -> None:
        super().__init__(name, NodeType.GOAL_EVALUATION)
        self.threshold = threshold

    async def execute(
        self, state: AgentState, accessor: AgentStateAccessor
    ) -> AgentState:
        user_message = accessor.get_user_message() or ""
        observations = accessor.get_observation_history()
        thought = accessor.get_thought() or ""

        score = await self._evaluate_goal(user_message, observations, thought)

        accessor.set_goal_score(score)

        if score >= self.threshold:
            logger.info(f"GoalEvaluationNode: goal achieved (score={score})")
        else:
            logger.info(f"GoalEvaluationNode: goal not achieved (score={score})")

        return state

    async def _evaluate_goal(
        self,
        user_message: str,
        observations: list[ObservationEntry],
        thought: str,
    ) -> float:
        if not observations:
            return 0.0

        obs_text = "\n".join(
            f"工具 {o.tool_call.name}: {o.result}"
            for o in observations
        )

        prompt = (
            f"用户目标: {user_message}\n\n"
            f"已执行操作:\n{obs_text}\n\n"
            f"思考: {thought}\n\n"
            "请评估目标完成度，返回一个 0.0 到 1.0 之间的数字。"
            "只返回数字，不要返回其他内容。"
        )

        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: llm_service.chat(
                    messages=[{"role": "user", "content": prompt}],
                    system_prompt="你是目标评估助手，只返回 0.0 到 1.0 的数字。",
                    temperature=0.1,
                ),
            )
            return float(response.strip())
        except Exception as e:
            logger.error(f"Goal evaluation failed: {e}")
            return 0.5


class SummarizingNode(GraphNode):
    """
    上下文压缩节点

    当对话历史过长时，压缩历史消息以节省上下文窗口。
    保留关键信息和最近的消息。

    """

    def __init__(
        self,
        name: str = "summarizing",
        max_context_length: int = 4000,
    ) -> None:
        super().__init__(name, NodeType.SUMMARY)
        self.max_context_length = max_context_length

    async def execute(
        self, state: AgentState, accessor: AgentStateAccessor
    ) -> AgentState:
        messages = accessor.get_messages()
        total_length = sum(len(m.content) for m in messages)

        if total_length <= self.max_context_length:
            logger.debug("SummarizingNode: context within limit, no summarization needed")
            return state

        compressed = await self._compress_messages(messages)

        accessor.set_messages(compressed)
        accessor.set_context_window(sum(len(m.content) for m in compressed))

        logger.info(
            f"SummarizingNode: compressed {len(messages)} messages to {len(compressed)}"
        )
        return state

    async def _compress_messages(self, messages: list[Message]) -> list[Message]:
        if len(messages) <= 2:
            return messages

        all_content = "\n".join(
            f"[{m.role}] {m.content}" for m in messages[:-2]
        )

        prompt = (
            f"请对以下对话历史进行摘要，保留关键信息，摘要尽量简洁:\n\n{all_content}"
        )

        try:
            import asyncio
            loop = asyncio.get_event_loop()
            summary = await loop.run_in_executor(
                None,
                lambda: llm_service.chat(
                    messages=[{"role": "user", "content": prompt}],
                    system_prompt="你是对话摘要助手，请简洁地总结对话历史。",
                    temperature=0.3,
                ),
            )
        except Exception as e:
            logger.error(f"Summarization failed: {e}")
            summary = "[上下文已压缩]"

        return [
            Message(role="system", content=f"历史对话摘要:\n{summary}"),
            *messages[-2:],
        ]


class LimitExceededNode(GraphNode):
    """
    迭代超限处理节点

    当迭代次数超过 MAX_ITERATIONS 时触发，
    基于已有结果生成回复并终止图执行。

    """

    def __init__(self, name: str = "limit_exceeded") -> None:
        super().__init__(name, NodeType.LIMIT_EXCEEDED)

    async def execute(
        self, state: AgentState, accessor: AgentStateAccessor
    ) -> AgentState:
        max_iter = accessor.get_max_iterations()
        current_iter = accessor.get_current_iteration()
        observations = accessor.get_observation_history()

        answer = (
            f"已达到最大迭代次数限制 ({current_iter}/{max_iter})。\n"
            f"基于已有结果，以下是目前的结论:\n\n"
        )

        if observations:
            for obs in observations:
                answer += f"- {obs.tool_call.name}: {obs.result}\n"
        else:
            answer += "未能获取有效结果。"

        accessor.set_final_answer(answer)
        accessor.set_finish_reason(FinishReason.MAX_ITERATIONS)

        logger.warning(
            f"LimitExceededNode: max iterations exceeded ({current_iter}/{max_iter})"
        )
        return state


class PlanGenerationNode(GraphNode):
    """
    计划生成节点

    调用 LLM 生成多步执行计划，用于 Plan-and-Execute 模式。
    输出包含多个 sub-plan，每个 sub-plan 有独立的目标和工具。

    """

    def __init__(
        self,
        name: str = "plan_generation",
        system_prompt: str | None = None,
    ) -> None:
        super().__init__(name, NodeType.PLAN_GENERATION)
        self.system_prompt = system_prompt

    async def execute(
        self, state: AgentState, accessor: AgentStateAccessor
    ) -> AgentState:
        user_message = accessor.get_user_message() or ""

        prompt = (
            f"用户请求: {user_message}\n\n"
            "请将此请求分解为多个可执行的步骤。"
            "每一步指定要使用的工具和目标。\n\n"
            "返回 JSON 格式:\n"
            '[{"step": 1, "tool": "工具名", "goal": "本步目标"}, ...]'
        )

        response = await self._call_llm(prompt)

        try:
            plan = json.loads(response)
            if isinstance(plan, list):
                accessor.set_plan(plan)
                accessor.set_current_step_index(0)
                logger.info(f"PlanGenerationNode: generated {len(plan)} steps")
            else:
                logger.error(f"PlanGenerationNode: invalid plan format")
                accessor.set_plan([])
        except json.JSONDecodeError:
            logger.error(f"PlanGenerationNode: failed to parse plan: {response[:200]}")
            accessor.set_plan([])

        return state

    async def _call_llm(self, prompt: str) -> str:
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: llm_service.chat(
                messages=[{"role": "user", "content": prompt}],
                system_prompt=(
                    self.system_prompt
                    or "你是一个计划生成助手，返回 JSON 格式的多步计划。"
                ),
                temperature=0.5,
            ),
        )


class StepExecutionNode(GraphNode):
    """
    步骤执行节点

    按顺序执行 Plan 中的每个 sub-plan，
    为每一步独立创建推理-行动-观察子循环。

    """

    def __init__(
        self,
        name: str = "step_execution",
        tool_registry: dict[str, Callable[..., Any]] | None = None,
    ) -> None:
        super().__init__(name, NodeType.STEP_EXECUTION)
        self.tool_registry = tool_registry or {}

    async def execute(
        self, state: AgentState, accessor: AgentStateAccessor
    ) -> AgentState:
        plan = accessor.get_plan()
        step_index = accessor.get_current_step_index()

        if step_index >= len(plan):
            logger.debug("StepExecutionNode: all steps completed")
            return state

        current_step = plan[step_index]
        tool_name = current_step.get("tool", "")
        goal = current_step.get("goal", "")

        logger.info(f"StepExecutionNode: executing step {step_index + 1}/{len(plan)} - {tool_name}")

        if tool_name in self.tool_registry:
            try:
                tool_func = self.tool_registry[tool_name]
                result = await self._execute_tool(tool_func, {"goal": goal})
                entry = ObservationEntry(
                    tool_call=ToolCall(name=tool_name, arguments={"goal": goal}),
                    result=str(result),
                )
                accessor.append_observation(entry)
            except Exception as e:
                logger.error(f"StepExecutionNode: step {step_index} failed: {e}")
                entry = ObservationEntry(
                    tool_call=ToolCall(name=tool_name, arguments={"goal": goal}),
                    result=f"Error: {e}",
                )
                accessor.append_observation(entry)
        else:
            logger.warning(f"StepExecutionNode: tool '{tool_name}' not found")

        accessor.set_current_step_index(step_index + 1)
        return state

    async def _execute_tool(
        self, func: Callable, arguments: dict[str, Any]
    ) -> Any:
        import asyncio

        if not getattr(func, "controlled_executor_adapter", False):
            raise PermissionError("Agent graphs require a controlled ToolExecutor adapter")

        if asyncio.iscoroutinefunction(func):
            return await func(**arguments)
        else:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, lambda: func(**arguments))


class DirectAnswerNode(GraphNode):
    """
    直接回答节点

    对于简单问题，跳过规划和工具调用，直接由 LLM 回答。
    通常在图入口处作为第一个节点使用。

    """

    def __init__(
        self,
        name: str = "direct_answer",
        system_prompt: str | None = None,
    ) -> None:
        super().__init__(name, NodeType.DIRECT_ANSWER)
        self.system_prompt = system_prompt

    async def execute(
        self, state: AgentState, accessor: AgentStateAccessor
    ) -> AgentState:
        user_message = accessor.get_user_message() or ""

        prompt = (
            f"用户问题: {user_message}\n\n"
            "请判断是否需要使用工具才能回答此问题。\n"
            "如果不需要工具，请直接回答。\n"
            "如果需要工具，请返回 NEED_TOOLS。"
        )

        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: llm_service.chat(
                    messages=[{"role": "user", "content": prompt}],
                    system_prompt=self.system_prompt or "你是直接回答助手。",
                    temperature=0.3,
                ),
            )

            if "NEED_TOOLS" not in response.upper():
                accessor.set_final_answer(response.strip())
                accessor.set_finish_reason(FinishReason.FINAL_ANSWER)
                accessor.append_message(Message(role="assistant", content=response.strip()))
                logger.info("DirectAnswerNode: answered directly without tools")
            else:
                logger.info("DirectAnswerNode: tools required, proceeding to normal flow")
        except Exception as e:
            logger.error(f"DirectAnswerNode failed: {e}")

        return state
