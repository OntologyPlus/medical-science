"""
Progressive Tool Disclosure - 渐进式工具披露。

实现工具的分层披露机制，减少每次执行的prompt大小，
根据用户请求动态激活相关工具。

核心机制：
- ToolTier枚举：core（核心）、extension（扩展）、context（上下文）
- ProgressiveDisclosure类：
  - 首次只注入core工具
  - 根据用户请求动态激活extension工具
  - 维护工具激活历史
  - 支持按需加载references（不一次性注入所有参考文档）

披露策略：
1. 首次执行：只注入core工具（最小化prompt大小）
2. 检测到需要扩展功能时：按需激活extension工具
3. 用户明确要求时：可一次性注入所有工具

使用示例：
    disclosure = ProgressiveDisclosure()

    # 获取首次披露的工具（仅core）
    tools = disclosure.get_initial_tools(skill_manifest)

    # 判断是否需要扩展工具
    needs_extension = disclosure.needs_extension(user_input, skill_manifest)

    # 获取扩展工具
    ext_tools = disclosure.get_extension_tools(skill_manifest)

    # 构建完整工具上下文
    context = disclosure.build_tool_context(skill_manifest, user_input)
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from app.services.skills.skill_loader import SkillManifest, TokenBudget

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# ToolTier: 工具披露层级
# ──────────────────────────────────────────────

class ToolTier(str, Enum):
    """
    工具披露层级。

    定义工具在不同阶段的可见性：
    - core: 核心工具，首次执行时始终注入
    - extension: 扩展工具，根据执行场景按需激活
    - context: 上下文工具，提供额外背景信息，按需加载
    """

    core = "core"
    extension = "extension"
    context = "context"

    @property
    def priority(self) -> int:
        """
        获取层级优先级（数字越小，优先级越高）。

        Returns:
            优先级数字：core=0, extension=1, context=2
        """
        priority_map = {
            ToolTier.core: 0,
            ToolTier.extension: 1,
            ToolTier.context: 2,
        }
        return priority_map.get(self, 99)


# ──────────────────────────────────────────────
# ToolActivationRecord: 工具激活记录
# ──────────────────────────────────────────────

@dataclass
class ToolActivationRecord:
    """
    工具激活记录。

    记录工具在何时、为何被激活，用于分析工具使用模式
    和优化披露策略。
    """

    tool_name: str
    tier: ToolTier
    activated_at: float
    reason: str
    user_input_snippet: str = ""
    skill_name: str = ""

    @property
    def activated_at_iso(self) -> str:
        """获取激活时间的ISO格式字符串。"""
        from datetime import datetime
        return datetime.fromtimestamp(self.activated_at).isoformat()


# ──────────────────────────────────────────────
# ToolDefinition: 工具定义
# ──────────────────────────────────────────────

@dataclass
class ToolDefinition:
    """
    工具定义。

    表示一个可用的工具，包含名称、描述、所属层级等信息。
    """

    name: str
    description: str
    tier: ToolTier = ToolTier.core
    schema: Optional[Dict[str, Any]] = None
    keywords: List[str] = field(default_factory=list)

    def matches_intent(self, user_input: str) -> bool:
        """
        检查工具是否匹配用户意图。

        基于工具关键词与用户输入的匹配度判断。

        Args:
            user_input: 用户输入文本

        Returns:
            是否匹配
        """
        if not self.keywords:
            return False

        lower_input = user_input.lower()
        return any(keyword.lower() in lower_input for keyword in self.keywords)


# ──────────────────────────────────────────────
# ProgressiveDisclosure: 渐进式工具披露
# ──────────────────────────────────────────────

class ProgressiveDisclosure:
    """
    渐进式工具披露服务。

    实现工具的分层披露机制，根据用户请求动态激活相关工具，
    减少每次执行的prompt大小。

    披露策略：
    1. 首次执行：只注入core工具
    2. 检测到需要扩展功能时：按需激活extension工具
    3. 用户明确要求时：可一次性注入所有工具

    特性：
    - 维护工具激活历史
    - 支持按需加载references
    - 基于关键词和意图匹配智能激活工具
    - 可配置的披露策略

    使用示例：
        disclosure = ProgressiveDisclosure()

        # 注册工具
        disclosure.register_tool(ToolDefinition(
            name="search_db",
            description="搜索数据库",
            tier=ToolTier.core,
            keywords=["search", "query", "find"]
        ))

        # 获取首次披露的工具
        tools = disclosure.get_tools_for_tier(ToolTier.core)

        # 根据用户输入获取相关工具
        tools = disclosure.get_relevant_tools("search for patient data")

        # 查看激活历史
        history = disclosure.get_activation_history()
    """

    EXTENSION_TRIGGER_KEYWORDS = [
        "高级", "复杂", "详细", "全面", "深入", "扩展",
        "advanced", "complex", "detailed", "comprehensive", "deep",
        "扩展功能", "高级功能", "更多", "more", "extended",
    ]

    FORCE_ALL_TRIGGER_KEYWORDS = [
        "所有工具", "全部工具", "完整",
        "all tools", "full tools", "complete",
        "强制", "force",
    ]

    def __init__(
        self,
        max_core_tools: int = 5,
        max_extension_tools: int = 15,
        enable_history: bool = True,
    ):
        """
        初始化渐进式工具披露服务。

        Args:
            max_core_tools: 核心工具最大数量
            max_extension_tools: 扩展工具最大数量
            enable_history: 是否启用激活历史记录
        """
        self.max_core_tools = max_core_tools
        self.max_extension_tools = max_extension_tools
        self.enable_history = enable_history

        self._tools: List[ToolDefinition] = []
        self._activation_history: List[ToolActivationRecord] = []

    def register_tool(self, tool: ToolDefinition) -> None:
        """
        注册工具。

        Args:
            tool: 工具定义
        """
        self._tools.append(tool)
        logger.debug(f"Registered tool: {tool.name} (tier={tool.tier.value})")

    def register_tools(self, tools: List[ToolDefinition]) -> None:
        """
        批量注册工具。

        Args:
            tools: 工具定义列表
        """
        for tool in tools:
            self.register_tool(tool)

    def get_tools_for_tier(self, tier: ToolTier) -> List[ToolDefinition]:
        """
        获取指定层级的所有工具。

        Args:
            tier: 工具层级

        Returns:
            该层级的工具列表
        """
        return [t for t in self._tools if t.tier == tier]

    def get_tools_for_tiers(self, tiers: List[ToolTier]) -> List[ToolDefinition]:
        """
        获取指定层级列表的所有工具。

        Args:
            tiers: 工具层级列表

        Returns:
            这些层级的工具列表
        """
        return [t for t in self._tools if t.tier in tiers]

    def get_initial_tools(self) -> List[ToolDefinition]:
        """
        获取首次披露的工具（仅core层级）。

        返回不超过max_core_tools个核心工具。

        Returns:
            core工具列表
        """
        core_tools = [t for t in self._tools if t.tier == ToolTier.core]
        return core_tools[:self.max_core_tools]

    def get_extension_tools(self) -> List[ToolDefinition]:
        """
        获取扩展工具列表（extension层级）。

        Returns:
            extension工具列表
        """
        return [t for t in self._tools if t.tier == ToolTier.extension][:self.max_extension_tools]

    def get_all_tools(self) -> List[ToolDefinition]:
        """
        获取所有工具（core + extension + context）。

        Returns:
            完整工具列表
        """
        return list(self._tools)

    def needs_extension(self, user_input: str) -> bool:
        """
        判断是否需要激活扩展工具。

        基于用户输入中的关键词判断是否需要扩展功能。

        Args:
            user_input: 用户输入文本

        Returns:
            是否需要扩展工具
        """
        if not user_input:
            return False

        lower_input = user_input.lower()
        return any(keyword.lower() in lower_input for keyword in self.EXTENSION_TRIGGER_KEYWORDS)

    def needs_all_tools(self, user_input: str) -> bool:
        """
        判断是否需要所有工具（包括context）。

        基于用户输入中的关键词判断是否需要完整工具集。

        Args:
            user_input: 用户输入文本

        Returns:
            是否需要所有工具
        """
        if not user_input:
            return False

        lower_input = user_input.lower()
        return any(keyword.lower() in lower_input for keyword in self.FORCE_ALL_TRIGGER_KEYWORDS)

    def get_relevant_tools(self, user_input: str) -> List[ToolDefinition]:
        """
        根据用户输入获取相关工具。

        优先返回core工具，然后根据意图匹配返回extension工具。

        Args:
            user_input: 用户输入文本

        Returns:
            相关工具列表（core优先，然后是匹配的extension）
        """
        if not user_input:
            return self.get_initial_tools()

        relevant_tools = []
        matched_tools: Set[str] = set()

        core_tools = self.get_initial_tools()
        for tool in core_tools:
            if tool.name not in matched_tools:
                relevant_tools.append(tool)
                matched_tools.add(tool.name)

        if self.needs_extension(user_input) or self.needs_all_tools(user_input):
            extension_tools = self.get_extension_tools()
            for tool in extension_tools:
                if tool.name not in matched_tools:
                    if tool.matches_intent(user_input) or not tool.keywords:
                        relevant_tools.append(tool)
                        matched_tools.add(tool.name)

        return relevant_tools

    def build_tool_context(
        self,
        user_input: str,
        force_all: bool = False,
    ) -> Dict[str, Any]:
        """
        构建工具上下文。

        根据披露策略选择工具，并返回格式化的工具上下文信息。

        Args:
            user_input: 用户输入
            force_all: 是否强制使用所有工具

        Returns:
            包含以下键的字典：
                - tools: 工具列表
                - tier: 使用的最高工具层级
                - count: 工具数量
                - strategy: 使用的披露策略
        """
        if force_all or self.needs_all_tools(user_input):
            tools = self.get_all_tools()
            tier = ToolTier.context
            strategy = "all"
        elif self.needs_extension(user_input):
            tools = self.get_initial_tools() + self.get_extension_tools()
            tier = ToolTier.extension
            strategy = "extension"
        else:
            tools = self.get_initial_tools()
            tier = ToolTier.core
            strategy = "core"

        self._record_activations(tools, user_input, strategy)

        return {
            "tools": tools,
            "tier": tier,
            "count": len(tools),
            "strategy": strategy,
        }

    def format_tools_for_prompt(self, tools: List[ToolDefinition]) -> str:
        """
        将工具列表格式化为prompt文本。

        Args:
            tools: 工具列表

        Returns:
            格式化的工具描述文本
        """
        if not tools:
            return "无可用工具。"

        lines = ["可用工具："]
        for i, tool in enumerate(tools, 1):
            tier_label = f"[{tool.tier.value}]"
            lines.append(f"  {i}. {tool.name} {tier_label}: {tool.description}")

        return "\n".join(lines)

    def get_activation_history(
        self,
        limit: int = 50,
        tier: Optional[ToolTier] = None,
    ) -> List[ToolActivationRecord]:
        """
        获取工具激活历史。

        Args:
            limit: 返回的最大记录数
            tier: 可选的层级过滤

        Returns:
            激活记录列表（按时间倒序）
        """
        history = self._activation_history
        if tier:
            history = [r for r in history if r.tier == tier]
        return history[-limit:]

    def get_activation_stats(self) -> Dict[str, Any]:
        """
        获取工具激活统计。

        Returns:
            包含激活统计信息的字典
        """
        history = self._activation_history
        total_activations = len(history)

        tier_counts = {}
        for record in history:
            tier_name = record.tier.value
            tier_counts[tier_name] = tier_counts.get(tier_name, 0) + 1

        tool_counts = {}
        for record in history:
            tool_counts[record.tool_name] = tool_counts.get(record.tool_name, 0) + 1

        most_activated_tools = sorted(
            tool_counts.items(), key=lambda x: x[1], reverse=True
        )[:10]

        return {
            "total_activations": total_activations,
            "tier_counts": tier_counts,
            "most_activated_tools": most_activated_tools,
        }

    def clear_history(self) -> None:
        """清空工具激活历史。"""
        self._activation_history.clear()
        logger.info("Tool activation history cleared")

    def _record_activations(
        self,
        tools: List[ToolDefinition],
        user_input: str,
        strategy: str,
    ) -> None:
        """
        记录工具激活。

        Args:
            tools: 被激活的工具列表
            user_input: 用户输入
            strategy: 使用的披露策略
        """
        if not self.enable_history:
            return

        current_time = time.time()
        user_snippet = user_input[:100] if user_input else ""

        for tool in tools:
            record = ToolActivationRecord(
                tool_name=tool.name,
                tier=tool.tier,
                activated_at=current_time,
                reason=f"Activated via strategy: {strategy}",
                user_input_snippet=user_snippet,
            )
            self._activation_history.append(record)


# ──────────────────────────────────────────────
# SkillAwareDisclosure: Skill感知的渐进式披露
# ──────────────────────────────────────────────

class SkillAwareDisclosure(ProgressiveDisclosure):
    """
    Skill感知的渐进式工具披露。

    扩展ProgressiveDisclosure，支持基于SkillManifest的工具披露。
    根据Skill的Frontmatter和正文内容智能决定披露哪些工具。

    使用示例：
        disclosure = SkillAwareDisclosure()

        # 从SkillManifest加载工具
        disclosure.load_tools_from_manifest(skill_manifest)

        # 获取针对该Skill的工具上下文
        context = disclosure.build_tool_context_for_skill(
            skill_manifest,
            user_input="deploy my app to production"
        )
    """

    def load_tools_from_manifest(self, manifest: SkillManifest) -> None:
        """
        从SkillManifest加载工具。

        根据Skill的Frontmatter中的allowed_tools字段加载工具。

        Args:
            manifest: SkillManifest实例
        """
        allowed_tools = manifest.frontmatter.allowed_tools or []
        for tool_name in allowed_tools:
            self.register_tool(ToolDefinition(
                name=tool_name,
                description=f"Tool allowed by skill '{manifest.name}'",
                tier=ToolTier.core,
                keywords=[manifest.name],
            ))

    def build_tool_context_for_skill(
        self,
        manifest: SkillManifest,
        user_input: str,
        force_all: bool = False,
    ) -> Dict[str, Any]:
        """
        为指定Skill构建工具上下文。

        Args:
            manifest: SkillManifest实例
            user_input: 用户输入
            force_all: 是否强制使用所有工具

        Returns:
            工具上下文字典
        """
        return self.build_tool_context(user_input, force_all)

    def should_load_skill(self, user_input: str, manifest: SkillManifest) -> bool:
        """
        判断是否应该加载某个Skill。

        基于用户输入与Skill description的匹配度判断。

        Args:
            user_input: 用户输入
            manifest: SkillManifest实例

        Returns:
            是否应该加载
        """
        if not user_input or not manifest.description:
            return False

        lower_input = user_input.lower()
        lower_desc = manifest.description.lower()

        return any(
            word.lower() in lower_input
            for word in lower_desc.split()
            if len(word) > 3
        )

    def rank_skills_by_relevance(
        self,
        user_input: str,
        manifests: List[SkillManifest],
        top_k: int = 5,
    ) -> List[SkillManifest]:
        """
        根据用户输入对Skills进行相关性排序。

        基于description和keywords的匹配度排序。

        Args:
            user_input: 用户输入
            manifests: SkillManifest列表
            top_k: 返回的最大数量

        Returns:
            按相关性排序的SkillManifest列表
        """
        if not user_input or not manifests:
            return manifests[:top_k]

        lower_input = user_input.lower()
        input_words = set(lower_input.split())

        scored_skills = []
        for manifest in manifests:
            score = 0
            desc_words = set(manifest.description.lower().split())
            overlap = input_words & desc_words
            score += len(overlap) * 2

            if manifest.frontmatter.best_for:
                for scenario in manifest.frontmatter.best_for:
                    if any(word in scenario.lower() for word in input_words):
                        score += 1

            scored_skills.append((score, manifest))

        scored_skills.sort(key=lambda x: x[0], reverse=True)
        return [m for _, m in scored_skills[:top_k]]
