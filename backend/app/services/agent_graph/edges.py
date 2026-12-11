"""
Agent Graph 边/条件调度器

边定义了节点之间的流转逻辑，是条件函数，根据当前状态决定下一个执行节点。

- 边是基于状态的条件路由
- 返回下一个节点名称或 END
- 支持 ReAct 循环调度和 Plan-and-Execute 调度
"""

from __future__ import annotations

import logging
from typing import Callable

from .state import (
    AgentState,
    AgentStateAccessor,
    FinishReason,
    GraphMode,
)

logger = logging.getLogger(__name__)


END = "__END__"
START = "__START__"


class EdgeDispatcher:
    """
    边调度器基类

    子类实现 dispatch 方法，根据状态决定下一个节点。
    """

    def __init__(self, name: str) -> None:
        self.name = name

    def dispatch(self, state: AgentState) -> str:
        """
        根据当前状态决定下一个节点名称

        Args:
            state: 当前图状态

        Returns:
            下一个节点的名称，或 END 表示图执行结束
        """
        ...


class ReActEdgeDispatcher(EdgeDispatcher):
    """
    ReAct 循环边调度器

    实现经典的 ReAct 循环：
    Reasoning -> Action -> Observation -> Reasoning -> ... -> FinalAnswer -> END

    调度逻辑:
        1. reasoning 节点后，检查 next_action
           - 如果是 FINAL_ANSWER -> final_answer
           - 如果有具体工具 -> action
           - 否则 -> limit_exceeded（检查迭代次数）
        2. action 节点后 -> observation
        3. observation 节点后 -> 检查迭代次数
           - 未超限 -> reasoning（继续循环）
           - 已超限 -> limit_exceeded
        4. final_answer 节点后 -> END
        5. limit_exceeded 节点后 -> END

    """

    def __init__(
        self,
        reasoning_node: str = "reasoning",
        action_node: str = "action",
        observation_node: str = "observation",
        final_answer_node: str = "final_answer",
        limit_exceeded_node: str = "limit_exceeded",
    ) -> None:
        super().__init__("react_dispatcher")
        self.reasoning_node = reasoning_node
        self.action_node = action_node
        self.observation_node = observation_node
        self.final_answer_node = final_answer_node
        self.limit_exceeded_node = limit_exceeded_node

    def dispatch(self, state: AgentState) -> str:
        accessor = AgentStateAccessor(state)
        current_node = accessor.get_metadata().get("current_node")

        if accessor.is_cancelled():
            return END

        finish_reason = accessor.get_finish_reason()
        if finish_reason in (FinishReason.FINAL_ANSWER, FinishReason.ERROR, FinishReason.MAX_ITERATIONS):
            return END

        if current_node == self.reasoning_node:
            return self._after_reasoning(accessor)
        elif current_node == self.action_node:
            return self._after_action()
        elif current_node == self.observation_node:
            return self._after_observation(accessor)
        elif current_node == self.final_answer_node:
            return END
        elif current_node == self.limit_exceeded_node:
            return END
        else:
            return self._default_dispatch(accessor)

    def _after_reasoning(self, accessor: AgentStateAccessor) -> str:
        next_action = accessor.get_next_action() or ""

        if not next_action or next_action == "FINAL_ANSWER":
            max_iter = accessor.get_max_iterations()
            current_iter = accessor.get_current_iteration()
            if current_iter >= max_iter:
                return self.limit_exceeded_node
            return self.final_answer_node

        return self.action_node

    def _after_action(self) -> str:
        return self.observation_node

    def _after_observation(self, accessor: AgentStateAccessor) -> str:
        current_iter = accessor.get_current_iteration()
        max_iter = accessor.get_max_iterations()

        if current_iter >= max_iter:
            return self.limit_exceeded_node

        return self.reasoning_node

    def _default_dispatch(self, accessor: AgentStateAccessor) -> str:
        next_action = accessor.get_next_action() or ""
        if next_action == "FINAL_ANSWER":
            return self.final_answer_node
        return self.reasoning_node


class PlanExecuteEdgeDispatcher(EdgeDispatcher):
    """
    Plan-and-Execute 边调度器

    实现 Plan-and-Execute 模式：
    DirectAnswer -> (PlanGeneration | FinalAnswer) -> StepExecution -> ... -> FinalAnswer -> END

    调度逻辑:
        1. direct_answer 节点后，检查是否已直接回答
           - 已回答 -> END
           - 需要工具 -> plan_generation
        2. plan_generation 节点后，检查 plan 是否为空
           - plan 为空 -> final_answer
           - plan 有步骤 -> step_execution
        3. step_execution 节点后，检查是否所有步骤完成
           - 全部完成 -> final_answer
           - 还有步骤 -> step_execution
        4. final_answer 节点后 -> END

    """

    def __init__(
        self,
        direct_answer_node: str = "direct_answer",
        plan_generation_node: str = "plan_generation",
        step_execution_node: str = "step_execution",
        final_answer_node: str = "final_answer",
        goal_evaluation_node: str = "goal_evaluation",
    ) -> None:
        super().__init__("plan_execute_dispatcher")
        self.direct_answer_node = direct_answer_node
        self.plan_generation_node = plan_generation_node
        self.step_execution_node = step_execution_node
        self.final_answer_node = final_answer_node
        self.goal_evaluation_node = goal_evaluation_node

    def dispatch(self, state: AgentState) -> str:
        accessor = AgentStateAccessor(state)
        current_node = accessor.get_metadata().get("current_node")

        if accessor.is_cancelled():
            return END

        finish_reason = accessor.get_finish_reason()
        if finish_reason in (FinishReason.FINAL_ANSWER, FinishReason.ERROR, FinishReason.MAX_ITERATIONS):
            return END

        if current_node == self.direct_answer_node:
            return self._after_direct_answer(accessor)
        elif current_node == self.plan_generation_node:
            return self._after_plan_generation(accessor)
        elif current_node == self.step_execution_node:
            return self._after_step_execution(accessor)
        elif current_node == self.goal_evaluation_node:
            return self._after_goal_evaluation(accessor)
        elif current_node == self.final_answer_node:
            return END
        else:
            return self._default_dispatch(accessor)

    def _after_direct_answer(self, accessor: AgentStateAccessor) -> str:
        final_answer = accessor.get_final_answer()
        if final_answer:
            return END
        return self.plan_generation_node

    def _after_plan_generation(self, accessor: AgentStateAccessor) -> str:
        plan = accessor.get_plan()
        if not plan:
            return self.final_answer_node
        return self.step_execution_node

    def _after_step_execution(self, accessor: AgentStateAccessor) -> str:
        plan = accessor.get_plan()
        step_index = accessor.get_current_step_index()

        if step_index >= len(plan):
            return self.goal_evaluation_node

        return self.step_execution_node

    def _after_goal_evaluation(self, accessor: AgentStateAccessor) -> str:
        goal_score = accessor.get_goal_score()
        if goal_score is not None and goal_score >= 0.8:
            return self.final_answer_node

        step_index = accessor.get_current_step_index()
        plan = accessor.get_plan()
        if step_index < len(plan):
            return self.step_execution_node

        return self.final_answer_node

    def _default_dispatch(self, accessor: AgentStateAccessor) -> str:
        final_answer = accessor.get_final_answer()
        if final_answer:
            return END
        return self.plan_generation_node


class ConditionalEdgeDispatcher(EdgeDispatcher):
    """
    通用条件边调度器

    允许用户注册自定义条件函数，实现灵活的路由逻辑。

    使用示例:
        dispatcher = ConditionalEdgeDispatcher()
        dispatcher.add_condition(
            condition=lambda s: AgentStateAccessor(s).get_thought() is not None,
            target_node="next_node"
        )
    """

    def __init__(self, default_node: str = "__END__") -> None:
        super().__init__("conditional_dispatcher")
        self.default_node = default_node
        self.conditions: list[tuple[Callable[[AgentState], bool], str]] = []

    def add_condition(
        self,
        condition: Callable[[AgentState], bool],
        target_node: str,
    ) -> None:
        """
        注册一个条件规则

        Args:
            condition: 条件函数，接收状态返回 bool
            target_node: 条件满足时的目标节点名称
        """
        self.conditions.append((condition, target_node))

    def dispatch(self, state: AgentState) -> str:
        for condition, target_node in self.conditions:
            try:
                if condition(state):
                    logger.debug(f"ConditionalEdgeDispatcher: matched condition -> {target_node}")
                    return target_node
            except Exception as e:
                logger.warning(f"ConditionalEdgeDispatcher: condition error: {e}")

        logger.debug(f"ConditionalEdgeDispatcher: no condition matched -> {self.default_node}")
        return self.default_node
