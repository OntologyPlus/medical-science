"""
Skill Package Services.

Provides skill package management aligned with the official SKILL.md specification:
- SkillService: 技能包安装/卸载/启用/禁用状态管理
- SkillRegistry: 技能注册表（文件系统热加载 + 内存缓存）
- SkillDirectoryScanner: SKILL.md 目录扫描器（文件系统扫描）
- SkillLoader: SKILL.md 加载器（YAML Frontmatter 解析 + Token 预算）
- ProgressiveDisclosure: 渐进式工具披露（core/extension/context 三级）
- ReferenceLoader: References 按需加载器
- ToolTier: 工具披露层级枚举

官方规范：
- SKILL.md 是 Skills 的唯一真相源（backend/skills/{category}/{name}/SKILL.md）
- 数据库仅跟踪安装/启用状态，不存储 prompt_template 或 tools 定义
- 无 LESSONS.md 自我学习系统（Skills 由开发者手动维护，通过 git 版本控制）
"""
from app.services.skills.skill_service import (
    SkillService,
    SkillRegistry,
    ToolDisclosure,
)
from app.services.skills.skill_loader import (
    SkillFrontmatter,
    FrontmatterParser,
    SkillManifest,
    SkillDirectoryScanner,
    TokenBudget,
)
from app.services.skills.progressive_disclosure import (
    ToolTier,
    ProgressiveDisclosure,
    ToolDefinition,
    SkillAwareDisclosure,
)
from app.services.skills.reference_loader import (
    ReferenceLoader,
    ReferenceInfo,
)

__all__ = [
    "SkillService",
    "SkillRegistry",
    "ToolDisclosure",
    "SkillFrontmatter",
    "FrontmatterParser",
    "SkillManifest",
    "SkillDirectoryScanner",
    "TokenBudget",
    "ToolTier",
    "ProgressiveDisclosure",
    "ToolDefinition",
    "SkillAwareDisclosure",
    "ReferenceLoader",
    "ReferenceInfo",
]
