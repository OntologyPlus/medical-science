"""
Agent Graph 运行时框架

提供基于 StateGraph 的 Agent 运行时，支持 ReAct 和 Plan-and-Execute 两种执行模式。

模块结构:
    state.py    - 状态管理（TypedDict + 类型化访问器）
    nodes.py    - 节点类型定义（推理、行动、观察、最终答案等）
    edges.py    - 边/条件调度器（ReAct 循环调度、Plan-and-Execute 调度）
    graph.py    - StateGraph 核心执行器（异步执行 + SSE 事件流）
    builder.py  - GraphBuilder 装配器（快速构建不同模式的图）

使用示例:
    from app.services.agent_graph import create_react_agent, AgentState

    tools = {"search": my_search_function}
    agent = create_react_agent(
        name="my-agent",
        tools=tools,
        max_iterations=5,
    )

    initial_state: AgentState = {"user_message": "帮我搜索最新的研究进展"}
    result = await agent.invoke(initial_state)
"""

from .state import (
    AgentState,
    AgentStateAccessor,
    AgentStateKeys,
    FinishReason,
    GraphMode,
    Message,
    NodeType,
    ObservationEntry,
    ToolCall,
)

from .nodes import (
    GraphNode,
    ReasoningNode,
    ActionNode,
    ObservationNode,
    FinalAnswerNode,
    GoalEvaluationNode,
    SummarizingNode,
    LimitExceededNode,
    PlanGenerationNode,
    StepExecutionNode,
    DirectAnswerNode,
)

from .edges import (
    EdgeDispatcher,
    ReActEdgeDispatcher,
    PlanExecuteEdgeDispatcher,
    ConditionalEdgeDispatcher,
    END,
    START,
)

from .graph import (
    StateGraph,
    GraphState,
    EventType,
    SSEEvent,
    EventPublisher,
)

from .builder import (
    GraphBuilder,
    create_react_agent,
    create_plan_execute_agent,
)

__all__ = [
    "StateGraph",
    "GraphBuilder",
    "create_react_agent",
    "create_plan_execute_agent",
    "AgentState",
    "AgentStateAccessor",
    "AgentStateKeys",
    "FinishReason",
    "GraphMode",
    "Message",
    "NodeType",
    "ObservationEntry",
    "ToolCall",
    "GraphNode",
    "ReasoningNode",
    "ActionNode",
    "ObservationNode",
    "FinalAnswerNode",
    "GoalEvaluationNode",
    "SummarizingNode",
    "LimitExceededNode",
    "PlanGenerationNode",
    "StepExecutionNode",
    "DirectAnswerNode",
    "EdgeDispatcher",
    "ReActEdgeDispatcher",
    "PlanExecuteEdgeDispatcher",
    "ConditionalEdgeDispatcher",
    "GraphState",
    "EventType",
    "SSEEvent",
    "EventPublisher",
    "END",
    "START",
]
