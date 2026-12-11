"""
Skill Loader - Skill加载器。

负责从文件系统加载SKILL.md文件，解析YAML Frontmatter，计算Token预算，
并扫描目录中的所有Skills。

核心组件：
- SkillFrontmatter: SKILL.md的Frontmatter元数据（name, description, type等）
- FrontmatterParser: 解析YAML Frontmatter（---包围的YAML块）
- SkillManifest: 完整的Skill清单（frontmatter + skill_content + token_count）
- SkillDirectoryScanner: 扫描skills/目录，自动解析所有SKILL.md
- TokenBudget: 计算和管理token预算

Token预算规划（参考《Skill怎么写.md》）：
- Frontmatter: ~100 tokens
- 主文件（SKILL.md正文）: 2K-5K tokens
- 参考文档（单个）: 1K-3K tokens
- 总上下文占用: <10K tokens
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import tiktoken
import yaml

logger = logging.getLogger(__name__)

# tiktoken编码器（cl100k_base是gpt-4/gpt-3.5-turbo使用的编码）
_encoders: Dict[str, tiktoken.Encoding] = {}


def _get_encoder(model_name: str = "cl100k_base") -> tiktoken.Encoding:
    """
    获取或创建tiktoken编码器（单例模式）。

    Args:
        model_name: 模型名称，默认使用cl100k_base（GPT-4/GPT-3.5-turbo）

    Returns:
        tiktoken编码器实例
    """
    if model_name not in _encoders:
        _encoders[model_name] = tiktoken.get_encoding(model_name)
    return _encoders[model_name]


# ──────────────────────────────────────────────
# SkillFrontmatter: Frontmatter元数据
# ──────────────────────────────────────────────

@dataclass(frozen=True)
class SkillFrontmatter:
    """
    SKILL.md的Frontmatter元数据。

    Frontmatter位于SKILL.md文件顶部，由---包围的YAML块，
    决定Skill是否被加载的"门面"信息。

    必填字段：
        name: 唯一标识符，小写连字符格式（如test-driven-development）
        description: 核心描述，LLM通过它决定是否加载此Skill
            - 应包含触发短语（用户可能说的话）
            - 定义时序位置（在什么之前/之后使用）
            - 包含产品关键词

    可选字段：
        type: Skill类型（如workflow, component等）
        best_for: 最适合的场景列表
        allowed_tools: 声明需要的工具权限列表
        estimated_time: 预估执行时间（如"5-10 minutes"）
        references: 声明最重要的参考文档路径列表
    """

    name: str
    description: str
    type: Optional[str] = None
    best_for: Optional[List[str]] = field(default_factory=list)
    allowed_tools: Optional[List[str]] = field(default_factory=list)
    estimated_time: Optional[str] = None
    references: Optional[List[str]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SkillFrontmatter:
        """
        从字典创建SkillFrontmatter实例。

        Args:
            data: 包含Frontmatter字段的字典

        Returns:
            SkillFrontmatter实例

        Raises:
            ValueError: 如果缺少必填字段（name或description）
        """
        if "name" not in data:
            raise ValueError("Frontmatter missing required field: 'name'")
        if "description" not in data:
            raise ValueError("Frontmatter missing required field: 'description'")

        return cls(
            name=data["name"],
            description=data["description"],
            type=data.get("type"),
            best_for=data.get("best_for", []),
            allowed_tools=data.get("allowed-tools", data.get("allowed_tools", [])),
            estimated_time=data.get("estimated_time"),
            references=data.get("references", []),
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        将Frontmatter转换为字典。

        Returns:
            包含所有非None字段的字典
        """
        result = {
            "name": self.name,
            "description": self.description,
        }
        if self.type is not None:
            result["type"] = self.type
        if self.best_for:
            result["best_for"] = self.best_for
        if self.allowed_tools:
            result["allowed_tools"] = self.allowed_tools
        if self.estimated_time is not None:
            result["estimated_time"] = self.estimated_time
        if self.references:
            result["references"] = self.references
        return result

    def estimate_token_count(self, encoder: Optional[tiktoken.Encoding] = None) -> int:
        """
        估算Frontmatter的token数量（参考值：~100 tokens）。

        Args:
            encoder: tiktoken编码器，默认使用cl100k_base

        Returns:
            估算的token数量
        """
        if encoder is None:
            encoder = _get_encoder()

        yaml_str = yaml.dump(self.to_dict(), default_flow_style=False, allow_unicode=True)
        return len(encoder.encode(yaml_str))


# ──────────────────────────────────────────────
# FrontmatterParser: YAML Frontmatter解析器
# ──────────────────────────────────────────────

class FrontmatterParser:
    """
    YAML Frontmatter解析器。

    解析SKILL.md文件顶部的YAML Frontmatter块（由---包围），
    提取元数据并返回SkillFrontmatter实例。

    SKILL.md格式示例：
        ---
        name: vercel-deploy
        description: Deploy applications to Vercel...
        type: workflow
        allowed-tools: [bash, read, edit]
        ---

        # Skill名称
        ## 正文内容...

    使用示例：
        parser = FrontmatterParser()
        frontmatter, content = parser.parse_file("path/to/SKILL.md")
        print(frontmatter.name)  # vercel-deploy
        print(content)  # "# Skill名称\n## 正文内容..."
    """

    FRONTMATTER_DELIMITER = "---"

    def parse(self, content: str) -> tuple[SkillFrontmatter, str]:
        """
        解析包含Frontmatter的文本内容。

        Args:
            content: SKILL.md的完整文本内容

        Returns:
            (SkillFrontmatter实例, 正文内容) 元组

        Raises:
            ValueError: 如果Frontmatter格式不正确或缺少必填字段
            yaml.YAMLError: 如果YAML解析失败
        """
        if not content.startswith(self.FRONTMATTER_DELIMITER):
            raise ValueError(
                "SKILL.md must start with YAML Frontmatter delimiter '---'. "
                "Ensure the file begins with '---' on the first line."
            )

        parts = content.split(self.FRONTMATTER_DELIMITER, 2)

        if len(parts) < 3:
            raise ValueError(
                "Invalid Frontmatter format. Expected format:\n"
                "---\n<YAML content>\n---\n<Markdown content>"
            )

        yaml_content = parts[1].strip()
        markdown_content = parts[2].strip()

        if not yaml_content:
            raise ValueError("Frontmatter YAML block is empty")

        try:
            frontmatter_data = yaml.safe_load(yaml_content)
        except yaml.YAMLError as e:
            logger.error(f"Failed to parse Frontmatter YAML: {e}")
            raise ValueError(f"Invalid YAML in Frontmatter: {e}") from e

        if not isinstance(frontmatter_data, dict):
            raise ValueError("Frontmatter YAML must be a mapping (key-value pairs)")

        frontmatter = SkillFrontmatter.from_dict(frontmatter_data)

        return frontmatter, markdown_content

    def parse_file(self, file_path: str | Path) -> tuple[SkillFrontmatter, str]:
        """
        从文件解析SKILL.md。

        Args:
            file_path: SKILL.md文件路径

        Returns:
            (SkillFrontmatter实例, 正文内容) 元组

        Raises:
            FileNotFoundError: 如果文件不存在
            ValueError: 如果文件格式不正确
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"SKILL.md not found: {file_path}")

        content = file_path.read_text(encoding="utf-8")
        return self.parse(content)


# ──────────────────────────────────────────────
# SkillManifest: 完整的Skill清单
# ──────────────────────────────────────────────

@dataclass
class SkillManifest:
    """
    完整的Skill清单。

    包含SKILL.md的完整信息：Frontmatter元数据、正文内容、Token计数，
    以及References引用列表。

    属性：
        frontmatter: Frontmatter元数据
        skill_content: SKILL.md正文内容（不含Frontmatter）
        token_count: 总Token数量（frontmatter + content）
        file_path: SKILL.md文件的绝对路径
        references: References列表（从正文中解析的## References部分）
    """

    frontmatter: SkillFrontmatter
    skill_content: str
    token_count: int
    file_path: Path
    references: List[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        """Skill名称（来自Frontmatter）。"""
        return self.frontmatter.name

    @property
    def description(self) -> str:
        """Skill描述（来自Frontmatter）。"""
        return self.frontmatter.description

    @property
    def directory(self) -> Path:
        """Skill所在目录。"""
        return self.file_path.parent

    @property
    def has_references(self) -> bool:
        """是否有References部分。"""
        return bool(self.references)

    def get_references_section(self) -> str:
        """
        获取SKILL.md中的## References部分文本。

        Returns:
            References部分的文本内容，如果没有则返回空字符串
        """
        if not self.references:
            return ""
        return "\n".join(self.references)

    def estimate_context_size(self) -> Dict[str, int]:
        """
        估算此Skill的上下文大小分布。

        Returns:
            字典，包含：
                - frontmatter_tokens: Frontmatter的token数
                - content_tokens: 正文的token数
                - total_tokens: 总token数
        """
        encoder = _get_encoder()
        frontmatter_tokens = self.frontmatter.estimate_token_count(encoder)
        content_tokens = len(encoder.encode(self.skill_content))
        return {
            "frontmatter_tokens": frontmatter_tokens,
            "content_tokens": content_tokens,
            "total_tokens": self.token_count,
        }

    def is_within_budget(self, max_tokens: int = 5000) -> bool:
        """
        检查Skill是否在Token预算内（参考：主文件2K-5K tokens）。

        Args:
            max_tokens: 最大允许token数，默认5000

        Returns:
            是否在预算内
        """
        return self.token_count <= max_tokens


# ──────────────────────────────────────────────
# TokenBudget: Token预算管理
# ──────────────────────────────────────────────

@dataclass
class TokenBudget:
    """
    Token预算计算器和管理器。

    参考《Skill怎么写.md》的Token预算规划：
    - Frontmatter: ~100 tokens
    - 主文件（SKILL.md正文）: 2K-5K tokens
    - 参考文档（单个）: 1K-3K tokens
    - 总上下文占用: <10K tokens（主文件 + 1-2个参考文档）

    提供Token预算的分配、检查和裁剪功能。

    使用示例：
        budget = TokenBudget(max_total=10000)
        budget.allocate_frontmatter(100)
        budget.allocate_content(3000)
        budget.allocate_reference(2000)
        print(budget.remaining)  # 4900
        print(budget.is_over_budget())  # False
    """

    max_total: int = 10000
    max_frontmatter: int = 200
    max_content: int = 5000
    max_reference: int = 3000

    allocated_frontmatter: int = 0
    allocated_content: int = 0
    allocated_references: int = 0

    @property
    def allocated(self) -> int:
        """已分配的总Token数。"""
        return self.allocated_frontmatter + self.allocated_content + self.allocated_references

    @property
    def remaining(self) -> int:
        """剩余可用Token数。"""
        return self.max_total - self.allocated

    def allocate_frontmatter(self, token_count: int) -> None:
        """
        分配Frontmatter的Token预算。

        Args:
            token_count: Frontmatter的Token数量
        """
        self.allocated_frontmatter = token_count

    def allocate_content(self, token_count: int) -> None:
        """
        分配SKILL.md正文的Token预算。

        Args:
            token_count: 正文的Token数量
        """
        self.allocated_content = token_count

    def allocate_reference(self, token_count: int) -> None:
        """
        分配Reference的Token预算。

        Args:
            token_count: Reference的Token数量
        """
        self.allocated_references = token_count

    def is_over_budget(self) -> bool:
        """
        检查是否超过总预算。

        Returns:
            是否超过总预算
        """
        return self.allocated > self.max_total

    def is_frontmatter_over_budget(self) -> bool:
        """
        检查Frontmatter是否超过预算。

        Returns:
            是否超过Frontmatter预算
        """
        return self.allocated_frontmatter > self.max_frontmatter

    def is_content_over_budget(self) -> bool:
        """
        检查正文是否超过预算。

        Returns:
            是否超过正文预算
        """
        return self.allocated_content > self.max_content

    def can_allocate_reference(self, token_count: int) -> bool:
        """
        检查是否可以分配指定大小的Reference。

        Args:
            token_count: Reference的Token数量

        Returns:
            是否可以分配
        """
        return (self.allocated + token_count) <= self.max_total

    def get_budget_summary(self) -> Dict[str, Any]:
        """
        获取Token预算摘要。

        Returns:
            包含预算分配详情的字典
        """
        return {
            "max_total": self.max_total,
            "allocated_total": self.allocated,
            "remaining": self.remaining,
            "frontmatter": {
                "allocated": self.allocated_frontmatter,
                "max": self.max_frontmatter,
                "over_budget": self.is_frontmatter_over_budget(),
            },
            "content": {
                "allocated": self.allocated_content,
                "max": self.max_content,
                "over_budget": self.is_content_over_budget(),
            },
            "references": {
                "allocated": self.allocated_references,
                "max": self.max_reference,
            },
        }

    @staticmethod
    def count_tokens(text: str, model: str = "cl100k_base") -> int:
        """
        计算文本的Token数量。

        Args:
            text: 要计算的文本
            model: 模型编码器名称

        Returns:
            Token数量
        """
        encoder = _get_encoder(model)
        return len(encoder.encode(text))

    @staticmethod
    def truncate_to_budget(text: str, max_tokens: int, model: str = "cl100k_base") -> str:
        """
        将文本裁剪到指定Token预算内。

        如果文本超过max_tokens，从末尾截断。

        Args:
            text: 原始文本
            max_tokens: 最大Token数
            model: 模型编码器名称

        Returns:
            裁剪后的文本
        """
        encoder = _get_encoder(model)
        tokens = encoder.encode(text)

        if len(tokens) <= max_tokens:
            return text

        truncated_tokens = tokens[:max_tokens]
        return encoder.decode(truncated_tokens)


# ──────────────────────────────────────────────
# SkillDirectoryScanner: 目录扫描器
# ──────────────────────────────────────────────

class SkillDirectoryScanner:
    """
    Skill目录扫描器。

    扫描指定目录下的所有Skill文件夹，自动解析其中的SKILL.md文件，
    生成SkillManifest列表。

    目录结构预期：
        skills/
        ├── vercel-deploy/
        │   ├── SKILL.md
        │   └── references/
        │       └── workers.md
        ├── cloudflare/
        │   ├── SKILL.md
        │   └── references/
        │       ├── workers.md
        │       └── pages.md
        └── test-driven-development/
            └── SKILL.md

    使用示例：
        scanner = SkillDirectoryScanner("/path/to/skills")
        manifests = scanner.scan()
        for manifest in manifests:
            print(f"Loaded skill: {manifest.name}")
    """

    SKILL_FILENAME = "SKILL.md"
    REFERENCES_DIR = "references"

    def __init__(self, skills_dir: str | Path):
        """
        初始化Skill目录扫描器。

        Args:
            skills_dir: Skills根目录路径
        """
        self.skills_dir = Path(skills_dir)
        self._parser = FrontmatterParser()

    def scan(self) -> List[SkillManifest]:
        """
        扫描目录下的所有Skills。

        Returns:
            SkillManifest列表，按目录名排序
        """
        if not self.skills_dir.exists():
            logger.warning(f"Skills directory does not exist: {self.skills_dir}")
            return []

        if not self.skills_dir.is_dir():
            logger.warning(f"Skills path is not a directory: {self.skills_dir}")
            return []

        manifests = []
        skill_dirs = sorted([
            d for d in self.skills_dir.iterdir()
            if d.is_dir() and not d.name.startswith(".")
        ])

        for skill_dir in skill_dirs:
            manifest = self._load_skill(skill_dir)
            if manifest is not None:
                manifests.append(manifest)

        logger.info(f"Scanned {len(manifests)} skills from {self.skills_dir}")
        return manifests

    def scan_single(self, skill_dir: str | Path) -> Optional[SkillManifest]:
        """
        加载单个Skill。

        Args:
            skill_dir: Skill目录路径

        Returns:
            SkillManifest实例，如果加载失败则返回None
        """
        return self._load_skill(Path(skill_dir))

    def _load_skill(self, skill_dir: Path) -> Optional[SkillManifest]:
        """
        加载单个Skill目录。

        Args:
            skill_dir: Skill目录路径

        Returns:
            SkillManifest实例，如果加载失败则返回None
        """
        skill_file = skill_dir / self.SKILL_FILENAME

        if not skill_file.exists():
            logger.warning(f"SKILL.md not found in {skill_dir}, skipping")
            return None

        try:
            frontmatter, content = self._parser.parse_file(skill_file)
        except (ValueError, FileNotFoundError) as e:
            logger.error(f"Failed to parse SKILL.md in {skill_dir}: {e}")
            return None

        token_count = TokenBudget.count_tokens(content)

        references = self._parse_references_section(content)

        manifest = SkillManifest(
            frontmatter=frontmatter,
            skill_content=content,
            token_count=token_count,
            file_path=skill_file,
            references=references,
        )

        logger.debug(
            f"Loaded skill: {manifest.name}, "
            f"tokens={manifest.token_count}, "
            f"has_references={manifest.has_references}"
        )

        return manifest

    def _parse_references_section(self, content: str) -> List[str]:
        """
        从SKILL.md正文中解析## References部分。

        Args:
            content: SKILL.md正文内容

        Returns:
            References部分的路径/名称列表
        """
        references = []
        lines = content.split("\n")
        in_references_section = False

        for line in lines:
            if line.strip().startswith("## References"):
                in_references_section = True
                continue
            elif line.strip().startswith("## ") and in_references_section:
                break

            if in_references_section and line.strip():
                references.append(line.strip())

        return references

    def get_available_skills_info(self) -> List[Dict[str, Any]]:
        """
        获取所有可用Skills的基本信息（不加载完整内容）。

        适用于快速预览所有Skills的Frontmatter信息。

        Returns:
            包含每个Skill基本信息的字典列表
        """
        if not self.skills_dir.exists():
            return []

        skills_info = []
        skill_dirs = sorted([
            d for d in self.skills_dir.iterdir()
            if d.is_dir() and not d.name.startswith(".")
        ])

        for skill_dir in skill_dirs:
            skill_file = skill_dir / self.SKILL_FILENAME
            if not skill_file.exists():
                continue

            try:
                content = skill_file.read_text(encoding="utf-8")
                frontmatter, _ = self._parser.parse(content)
                skills_info.append({
                    "name": frontmatter.name,
                    "description": frontmatter.description,
                    "directory": str(skill_dir),
                    "type": frontmatter.type,
                })
            except Exception as e:
                logger.warning(f"Failed to read skill info from {skill_dir}: {e}")

        return skills_info
