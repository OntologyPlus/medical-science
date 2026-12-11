"""
GraphBuilder 图装配器

提供高层 API 用于快速装配不同模式的 StateGraph。
封装节点创建、边调度器配置和入口节点设置等样板代码。


使用示例:
    builder = GraphBuilder()
    graph = builder.build_react(
        agent_name="my-agent",
        system_prompt="你是一个助手",
        tools={"search": search_func},
        max_iterations=5,
    )

    result = await graph.invoke({"user_message": "你好"})
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from .edges import ConditionalEdgeDispatcher, PlanExecuteEdgeDispatcher, ReActEdgeDispatcher
from .graph import StateGraph
from .nodes import (
    ActionNode,
    DirectAnswerNode,
    FinalAnswerNode,
    GoalEvaluationNode,
    LimitExceededNode,
    ObservationNode,
    PlanGenerationNode,
    ReasoningNode,
    StepExecutionNode,
    SummarizingNode,
)
from .state import AgentState, AgentStateAccessor, GraphMode

logger = logging.getLogger(__name__)


class GraphBuilder:
    """
    StateGraph 装配器

    提供便捷方法构建 ReAct 和 Plan-and-Execute 两种模式的图，
    同时支持完全自定义配置。

    """

    def __init__(self) -> None:
        self._custom_nodes: list[Any] = []
        self._custom_dispatcher: Any | None = None
        self._custom_entry: str | None = None

    def build_react(
        self,
        agent_name: str = "react-agent",
        system_prompt: str | None = None,
        tools: dict[str, Callable[..., Any]] | None = None,
        tools_description: str | None = None,
        max_iterations: int = 10,
        max_execution_time: float = 300.0,
        enable_goal_evaluation: bool = False,
        goal_threshold: float = 0.8,
        enable_summarizing: bool = False,
        max_context_length: int = 4000,
    ) -> StateGraph:
        """
        构建 ReAct 模式的 StateGraph

        节点链:
            reasoning -> action -> observation -> (循环) -> final_answer

        Args:
            agent_name: 图名称
            system_prompt: 系统提示词
            tools: 工具注册表 {工具名: 函数}
            tools_description: 工具描述文本，用于注入 LLM prompt
            max_iterations: 最大迭代次数
            max_execution_time: 最大执行时间（秒）
            enable_goal_evaluation: 是否启用目标评估
            goal_threshold: 目标完成度阈值
            enable_summarizing: 是否启用上下文压缩
            max_context_length: 上下文最大长度

        Returns:
            配置好的 StateGraph 实例
        """
        graph = StateGraph(name=agent_name, mode=GraphMode.REACT)

        reasoning = ReasoningNode(
            name="reasoning",
            system_prompt=system_prompt,
            tools_description=tools_description,
        )
        action = ActionNode(name="action", tool_registry=tools or {})
        observation = ObservationNode(name="observation")
        final_answer = FinalAnswerNode(name="final_answer", system_prompt=system_prompt)
        limit_exceeded = LimitExceededNode(name="limit_exceeded")

        graph.add_nodes([reasoning, action, observation, final_answer, limit_exceeded])

        if enable_goal_evaluation:
            goal_eval = GoalEvaluationNode(
                name="goal_evaluation",
                threshold=goal_threshold,
            )
            graph.add_node(goal_eval)

        if enable_summarizing:
            summarizer = SummarizingNode(
                name="summarizing",
                max_context_length=max_context_length,
            )
            graph.add_node(summarizer)

        for node in self._custom_nodes:
            graph.add_node(node)

        dispatcher = ReActEdgeDispatcher()
        if self._custom_dispatcher:
            dispatcher = self._custom_dispatcher

        graph.set_dispatcher(dispatcher)
        graph.set_entry_node("reasoning")
        graph.set_max_execution_time(max_execution_time)

        self._reset_customs()

        logger.info(f"Built ReAct graph '{agent_name}' with {len(graph.get_all_nodes())} nodes")
        return graph

    def build_plan_and_execute(
        self,
        agent_name: str = "plan-execute-agent",
        system_prompt: str | None = None,
        tools: dict[str, Callable[..., Any]] | None = None,
        max_iterations: int = 10,
        max_execution_time: float = 300.0,
        goal_threshold: float = 0.8,
        enable_direct_answer: bool = True,
    ) -> StateGraph:
        """
        构建 Plan-and-Execute 模式的 StateGraph

        节点链:
            direct_answer -> plan_generation -> step_execution -> goal_evaluation -> final_answer

        Args:
            agent_name: 图名称
            system_prompt: 系统提示词
            tools: 工具注册表
            max_iterations: 最大迭代次数
            max_execution_time: 最大执行时间（秒）
            goal_threshold: 目标完成度阈值
            enable_direct_answer: 是否启用直接回答节点

        Returns:
            配置好的 StateGraph 实例
        """
        graph = StateGraph(name=agent_name, mode=GraphMode.PLAN_AND_EXECUTE)

        plan_generation = PlanGenerationNode(
            name="plan_generation",
            system_prompt=system_prompt,
        )
        step_execution = StepExecutionNode(
            name="step_execution",
            tool_registry=tools or {},
        )
        goal_eval = GoalEvaluationNode(
            name="goal_evaluation",
            threshold=goal_threshold,
        )
        final_answer = FinalAnswerNode(name="final_answer", system_prompt=system_prompt)

        nodes = [plan_generation, step_execution, goal_eval, final_answer]

        if enable_direct_answer:
            direct_answer = DirectAnswerNode(
                name="direct_answer",
                system_prompt=system_prompt,
            )
            nodes.insert(0, direct_answer)

        graph.add_nodes(nodes)

        for node in self._custom_nodes:
            graph.add_node(node)

        dispatcher = PlanExecuteEdgeDispatcher()
        if self._custom_dispatcher:
            dispatcher = self._custom_dispatcher

        graph.set_dispatcher(dispatcher)

        entry = "direct_answer" if enable_direct_answer else "plan_generation"
        if self._custom_entry:
            entry = self._custom_entry
        graph.set_entry_node(entry)

        graph.set_max_execution_time(max_execution_time)

        self._reset_customs()

        logger.info(
            f"Built Plan-and-Execute graph '{agent_name}' with {len(graph.get_all_nodes())} nodes"
        )
        return graph

    def build_custom(
        self,
        agent_name: str = "custom-agent",
        mode: GraphMode = GraphMode.REACT,
        entry_node: str | None = None,
    ) -> StateGraph:
        """
        构建完全自定义的 StateGraph

        使用 add_custom_node 和 add_custom_dispatcher 预配置组件，
        然后调用此方法生成图。

        Args:
            agent_name: 图名称
            mode: 图执行模式
            entry_node: 入口节点名称

        Returns:
            配置好的 StateGraph 实例
        """
        graph = StateGraph(name=agent_name, mode=mode)

        for node in self._custom_nodes:
            graph.add_node(node)

        if self._custom_dispatcher:
            graph.set_dispatcher(self._custom_dispatcher)

        entry = entry_node or self._custom_entry
        if entry:
            graph.set_entry_node(entry)

        self._reset_customs()

        logger.info(f"Built custom graph '{agent_name}' with {len(graph.get_all_nodes())} nodes")
        return graph

    def add_custom_node(self, node: Any) -> "GraphBuilder":
        """
        添加自定义节点

        Args:
            node: 图节点实例

        Returns:
            self（支持链式调用）
        """
        self._custom_nodes.append(node)
        return self

    def add_custom_dispatcher(self, dispatcher: Any) -> "GraphBuilder":
        """
        设置自定义边调度器

        Args:
            dispatcher: 边调度器实例

        Returns:
            self（支持链式调用）
        """
        self._custom_dispatcher = dispatcher
        return self

    def set_custom_entry(self, node_name: str) -> "GraphBuilder":
        """
        设置自定义入口节点

        Args:
            node_name: 节点名称

        Returns:
            self（支持链式调用）
        """
        self._custom_entry = node_name
        return self

    def create_conditional_graph(
        self,
        agent_name: str = "conditional-agent",
        default_node: str | None = None,
    ) -> tuple[StateGraph, ConditionalEdgeDispatcher]:
        """
        创建支持条件路由的图

        返回 (graph, dispatcher) 元组，用户可通过 dispatcher.add_condition
        注册自定义条件规则。

        Args:
            agent_name: 图名称
            default_node: 默认目标节点（无条件匹配时）

        Returns:
            (StateGraph, ConditionalEdgeDispatcher) 元组
        """
        dispatcher = ConditionalEdgeDispatcher(default_node=default_node or "__END__")

        graph = StateGraph(name=agent_name, mode=GraphMode.REACT)

        for node in self._custom_nodes:
            graph.add_node(node)

        graph.set_dispatcher(dispatcher)

        if self._custom_entry:
            graph.set_entry_node(self._custom_entry)

        self._reset_customs()

        logger.info(f"Built conditional graph '{agent_name}'")
        return graph, dispatcher

    def _reset_customs(self) -> None:
        self._custom_nodes.clear()
        self._custom_dispatcher = None
        self._custom_entry = None


def create_react_agent(
    name: str = "react-agent",
    system_prompt: str | None = None,
    tools: dict[str, Callable[..., Any]] | None = None,
    tools_description: str | None = None,
    max_iterations: int = 10,
    max_execution_time: float = 300.0,
) -> StateGraph:
    """
    便捷函数：快速创建 ReAct Agent

    Args:
        name: Agent 名称
        system_prompt: 系统提示词
        tools: 工具注册表
        tools_description: 工具描述
        max_iterations: 最大迭代次数
        max_execution_time: 最大执行时间（秒）

    Returns:
        配置好的 StateGraph 实例
    """
    builder = GraphBuilder()
    return builder.build_react(
        agent_name=name,
        system_prompt=system_prompt,
        tools=tools,
        tools_description=tools_description,
        max_iterations=max_iterations,
        max_execution_time=max_execution_time,
    )


def create_plan_execute_agent(
    name: str = "plan-execute-agent",
    system_prompt: str | None = None,
    tools: dict[str, Callable[..., Any]] | None = None,
    max_iterations: int = 10,
    max_execution_time: float = 300.0,
) -> StateGraph:
    """
    便捷函数：快速创建 Plan-and-Execute Agent

    Args:
        name: Agent 名称
        system_prompt: 系统提示词
        tools: 工具注册表
        max_iterations: 最大迭代次数
        max_execution_time: 最大执行时间（秒）

    Returns:
        配置好的 StateGraph 实例
    """
    builder = GraphBuilder()
    return builder.build_plan_and_execute(
        agent_name=name,
        system_prompt=system_prompt,
        tools=tools,
        max_iterations=max_iterations,
        max_execution_time=max_execution_time,
    )
