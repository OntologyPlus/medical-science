"""
Skill Package Service Implementation.

Provides skill package lifecycle management aligned with the official SKILL.md specification:
- SkillService: 安装/卸载/启用/禁用状态管理（仅管理数据库状态）
- SkillRegistry: 热加载注册表（文件系统 SKILL.md + 数据库状态缓存）
- ToolDisclosure: 渐进式工具披露（core/extension 两档，按需激活）

官方规范对齐：
- SKILL.md 是 Skills 的唯一真相源（backend/skills/{category}/{name}/SKILL.md）
- 数据库仅跟踪安装/启用状态，不存储 prompt_template 或 tools 定义
- 无 LESSONS.md 自我学习系统（Skills 由开发者手动维护，通过 git 版本控制）
- 工具定义在 SKILL.md frontmatter 的 allowed-tools 中
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import and_, desc, or_
from sqlalchemy.orm import Session

from app.models.skill import (
    Skill,
    SkillStatus,
    ToolTier,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# SkillService: 安装/卸载/启用/禁用状态管理
# ──────────────────────────────────────────────

class SkillService:
    """
    技能包状态管理服务。

    仅提供安装状态管理，SKILL.md 内容存储在文件系统：
    - 创建/读取/更新/删除安装状态记录
    - 安装/卸载/启用/禁用
    - 技能包查询（按状态/关键词过滤）

    使用示例：
        svc = SkillService(db)

        # 从文件系统安装技能包（记录到数据库）
        skill = svc.install("csr_writer", "1.0.0", "Clinical Study Report Writer")

        # 启用
        svc.enable(skill.id)

        # 查询
        skills, total = svc.list_skills(status=SkillStatus.enabled)
    """

    def __init__(self, db: Session):
        self.db = db

    def install(
        self,
        name: str,
        version: str,
        description: Optional[str] = None,
    ) -> Skill:
        """
        安装技能包（在数据库中创建状态记录）。

        SKILL.md 内容应从文件系统 backend/skills/{category}/{name}/SKILL.md 加载。

        Args:
            name: 技能包名称
            version: 版本号
            description: 描述

        Returns:
            安装的技能包记录

        Raises:
            ValueError: 如果名称+版本已存在
        """
        existing = self.db.query(Skill).filter(
            and_(Skill.name == name, Skill.version == version)
        ).first()

        if existing:
            raise ValueError(f"Skill '{name}' version '{version}' already installed")

        skill = Skill(
            name=name,
            version=version,
            description=description,
            status=SkillStatus.installed,
        )

        self.db.add(skill)
        self.db.flush()

        logger.info(f"Installed skill: name={name}, version={version}")
        return skill

    def get_by_id(self, skill_id: int) -> Optional[Skill]:
        """根据 ID 获取技能包。"""
        return self.db.query(Skill).filter(Skill.id == skill_id).first()

    def get_by_name_version(
        self, name: str, version: Optional[str] = None
    ) -> Optional[Skill]:
        """根据名称（和可选版本）获取技能包。"""
        query = self.db.query(Skill).filter(Skill.name == name)
        if version:
            return query.filter(Skill.version == version).first()
        else:
            return query.order_by(desc(Skill.version)).first()

    def list_skills(
        self,
        status: Optional[SkillStatus] = None,
        keyword: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[Skill], int]:
        """列出技能包（支持分页和过滤）。"""
        query = self.db.query(Skill)

        if status:
            query = query.filter(Skill.status == status)

        if keyword:
            query = query.filter(
                or_(
                    Skill.name.contains(keyword),
                    Skill.description.contains(keyword),
                )
            )

        total = query.count()
        skills = query.order_by(desc(Skill.created_at)).offset(offset).limit(limit).all()

        return skills, total

    def enable(self, skill_id: int) -> Optional[Skill]:
        """启用技能包。"""
        skill = self.get_by_id(skill_id)
        if not skill:
            return None

        if skill.status not in (SkillStatus.installed, SkillStatus.disabled):
            logger.warning(f"Cannot enable skill {skill_id} with status {skill.status}")
            return None

        skill.status = SkillStatus.enabled

        self.db.flush()
        logger.info(f"Enabled skill: id={skill_id}, name={skill.name}")
        return skill

    def disable(self, skill_id: int) -> Optional[Skill]:
        """禁用技能包。"""
        skill = self.get_by_id(skill_id)
        if not skill:
            return None

        if skill.status != SkillStatus.enabled:
            logger.warning(f"Cannot disable skill {skill_id} with status {skill.status}")
            return None

        skill.status = SkillStatus.disabled

        self.db.flush()
        logger.info(f"Disabled skill: id={skill_id}, name={skill.name}")
        return skill

    def uninstall(self, skill_id: int) -> Optional[Skill]:
        """卸载技能包（标记为 uninstalled）。"""
        skill = self.get_by_id(skill_id)
        if not skill:
            return None

        skill.status = SkillStatus.uninstalled
        self.db.flush()

        logger.info(f"Uninstalled skill: id={skill_id}, name={skill.name}")
        return skill

    def delete(self, skill_id: int) -> bool:
        """删除技能包记录。"""
        skill = self.get_by_id(skill_id)
        if not skill:
            return False

        self.db.delete(skill)
        self.db.flush()

        logger.info(f"Deleted skill: id={skill_id}, name={skill.name}")
        return True


# ──────────────────────────────────────────────
# SkillRegistry: 热加载注册表
# ──────────────────────────────────────────────

class SkillRegistry:
    """
    技能注册表 - 热加载技能包状态。

    维护内存中的技能包状态缓存，支持：
    - 热加载：无需重启服务即可安装/卸载技能包
    - 自动刷新：从数据库同步最新状态
    - 快速查找：按名称/版本快速定位

    注意：SKILL.md 内容应从文件系统通过 SkillDirectoryScanner 加载。

    使用示例：
        registry = SkillRegistry(db)
        registry.load_all()

        skill = registry.get("csr_writer")
        skill = registry.get("csr_writer", "1.0.0")

        active_skills = registry.list_active()
    """

    def __init__(self, db: Session):
        self.db = db
        self._cache: Dict[str, Skill] = {}

    def load_all(self) -> int:
        """从数据库加载所有已启用和已安装的技能包。"""
        skills = self.db.query(Skill).filter(
            Skill.status.in_([SkillStatus.installed, SkillStatus.enabled])
        ).all()

        self._cache.clear()
        for skill in skills:
            key = self._make_key(skill.name, skill.version)
            self._cache[key] = skill

        logger.info(f"Loaded {len(self._cache)} skills into registry cache")
        return len(self._cache)

    def refresh(self, skill_id: Optional[int] = None) -> None:
        """刷新缓存。"""
        if skill_id:
            skill = self.db.query(Skill).filter(Skill.id == skill_id).first()
            if skill:
                if skill.status in (SkillStatus.installed, SkillStatus.enabled):
                    key = self._make_key(skill.name, skill.version)
                    self._cache[key] = skill
                else:
                    key = self._make_key(skill.name, skill.version)
                    self._cache.pop(key, None)
        else:
            self.load_all()

    def get(self, name: str, version: Optional[str] = None) -> Optional[Skill]:
        """从缓存获取技能包。"""
        if version:
            key = self._make_key(name, version)
            return self._cache.get(key)
        else:
            matching = [s for s in self._cache.values() if s.name == name]
            if not matching:
                return None
            return max(matching, key=lambda s: s.version)

    def list_active(self) -> List[Skill]:
        """获取所有活跃技能包。"""
        return list(self._cache.values())

    def is_registered(self, name: str, version: Optional[str] = None) -> bool:
        """检查技能包是否已注册。"""
        return self.get(name, version) is not None

    @staticmethod
    def _make_key(name: str, version: str) -> str:
        return f"{name}:{version}"


# ──────────────────────────────────────────────
# ToolDisclosure: 渐进式工具披露
# ──────────────────────────────────────────────

class ToolDisclosure:
    """
    渐进式工具披露服务。

    工具分两档披露，减少每次注入的 prompt 大小：
    - core: 核心工具，首次执行时始终注入
    - extension: 扩展工具，根据执行场景按需激活

    注意：工具定义现在在 SKILL.md frontmatter 的 allowed-tools 中，
    不在数据库中。ToolDisclosure 从 SKILL.md 解析工具列表。

    使用示例：
        disclosure = ToolDisclosure()

        # 从 SKILL.md 解析的工具列表
        core_tools = disclosure.filter_tier(tools, ToolTier.core)
        ext_tools = disclosure.filter_tier(tools, ToolTier.extension)

        needs_ext = disclosure.needs_extension(user_input)
    """

    EXTENSION_TRIGGER_KEYWORDS = [
        "高级", "复杂", "详细", "全面", "深入", "扩展",
        "advanced", "complex", "detailed", "comprehensive", "deep",
    ]

    def __init__(self, max_core_tools: int = 5):
        self.max_core_tools = max_core_tools

    @staticmethod
    def filter_tier(tools: List[Dict[str, Any]], tier: ToolTier) -> List[Dict[str, Any]]:
        """按 tier 过滤工具列表。"""
        return [t for t in tools if t.get("tier") == tier.value]

    def needs_extension(self, user_input: str) -> bool:
        """判断是否需要激活扩展工具。"""
        if not user_input:
            return False

        lower_input = user_input.lower()
        for keyword in self.EXTENSION_TRIGGER_KEYWORDS:
            if keyword.lower() in lower_input:
                return True

        return False

    def build_tool_context(
        self,
        tools: List[Dict[str, Any]],
        user_input: str,
        force_all: bool = False,
    ) -> Tuple[List[Dict[str, Any]], ToolTier]:
        """构建工具上下文。"""
        if force_all or self.needs_extension(user_input):
            return tools, ToolTier.extension

        core_tools = self.filter_tier(tools, ToolTier.core)
        return core_tools, ToolTier.core

    @staticmethod
    def format_tools_for_prompt(tools: List[Dict[str, Any]]) -> str:
        """将工具列表格式化为 prompt 文本。"""
        if not tools:
            return "No tools available."

        lines = ["Available Tools:"]
        for i, tool in enumerate(tools, 1):
            name = tool.get("name", "unknown")
            desc = tool.get("description", "")
            tier = tool.get("tier", "core")
            lines.append(f"  {i}. {name} [{tier}]: {desc}")

        return "\n".join(lines)
