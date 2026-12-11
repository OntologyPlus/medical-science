"""
Reference Loader - References按需加载器。

实现SKILL.md中References部分的按需加载机制，
避免一次性注入所有参考文档，节省上下文窗口。

核心机制：
- ReferenceLoader类：
  - 解析SKILL.md中的## References部分
  - 按需加载references/目录下的文档
  - 计算每个reference的token大小
  - 支持最大上下文预算（<10K tokens）
  - 超过预算时智能裁剪（优先级：frontmatter > 核心指令 > references）

裁剪优先级：
1. Frontmatter（最高优先级，~100 tokens，必须保留）
2. SKILL.md核心指令（2K-5K tokens，尽量保留）
3. References（1K-3K tokens/个，可裁剪）

使用示例：
    loader = ReferenceLoader(max_context_budget=10000)

    # 加载skill的references
    references = loader.load_references(skill_manifest)

    # 按需加载特定reference
    content = loader.load_reference(skill_manifest.directory, "workers.md")

    # 获取在预算内的references
    refs_in_budget = loader.get_references_in_budget(skill_manifest, current_token_usage=3000)
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.services.skills.skill_loader import (
    SkillManifest,
    TokenBudget,
    SkillDirectoryScanner,
)

logger = logging.getLogger(__name__)

REFERENCES_DIR = "references"


# ──────────────────────────────────────────────
# ReferenceInfo: Reference元信息
# ──────────────────────────────────────────────

@dataclass
class ReferenceInfo:
    """
    Reference元信息。

    表示一个参考文档的元数据，包括路径、大小、token数等。
    """

    name: str
    file_path: Path
    content: Optional[str] = None
    token_count: int = 0
    loaded: bool = False

    @property
    def size_bytes(self) -> int:
        """文件大小（字节）。"""
        if self.file_path.exists():
            return self.file_path.stat().st_size
        return 0

    @property
    def is_loaded(self) -> bool:
        """是否已加载内容。"""
        return self.loaded and self.content is not None

    def load_content(self) -> str:
        """
        加载Reference内容。

        Returns:
            Reference文本内容
        """
        if self.content is not None:
            return self.content

        if not self.file_path.exists():
            logger.warning(f"Reference file not found: {self.file_path}")
            self.content = ""
        else:
            self.content = self.file_path.read_text(encoding="utf-8")
            self.token_count = TokenBudget.count_tokens(self.content)
            self.loaded = True

        return self.content

    def unload(self) -> None:
        """卸载Reference内容（释放内存）。"""
        self.content = None
        self.loaded = False

    def to_dict(self) -> Dict[str, Any]:
        """
        转换为字典。

        Returns:
            包含Reference元信息的字典
        """
        return {
            "name": self.name,
            "file_path": str(self.file_path),
            "token_count": self.token_count,
            "loaded": self.loaded,
            "size_bytes": self.size_bytes,
        }


# ──────────────────────────────────────────────
# ReferenceLoader: References按需加载器
# ──────────────────────────────────────────────

class ReferenceLoader:
    """
    References按需加载器。

    实现SKILL.md中References部分的按需加载机制，
    根据上下文预算智能加载和裁剪参考文档。

    Token预算规划（参考《Skill怎么写.md》）：
    - Frontmatter: ~100 tokens
    - 主文件（SKILL.md正文）: 2K-5K tokens
    - 参考文档（单个）: 1K-3K tokens
    - 总上下文占用: <10K tokens

    裁剪优先级：
    1. Frontmatter（最高优先级，必须保留）
    2. SKILL.md核心指令（尽量保留）
    3. References（可裁剪）

    使用示例：
        loader = ReferenceLoader(max_context_budget=10000)

        # 扫描并获取references元信息
        refs = loader.scan_references(skill_manifest)

        # 按需加载特定reference
        content = loader.load_reference(skill_manifest, "workers.md")

        # 获取在预算内的references
        refs_in_budget = loader.get_references_in_budget(
            skill_manifest,
            current_token_usage=3000
        )
    """

    def __init__(
        self,
        max_context_budget: int = 10000,
        max_single_reference: int = 3000,
    ):
        """
        初始化ReferenceLoader。

        Args:
            max_context_budget: 最大上下文预算（tokens），默认10000
            max_single_reference: 单个reference的最大token数，默认3000
        """
        self.max_context_budget = max_context_budget
        self.max_single_reference = max_single_reference
        self._cache: Dict[str, ReferenceInfo] = {}

    def scan_references(self, manifest: SkillManifest) -> List[ReferenceInfo]:
        """
        扫描Skill目录下的所有references。

        查找references/目录下的所有Markdown文件。

        Args:
            manifest: SkillManifest实例

        Returns:
            ReferenceInfo列表
        """
        refs_dir = manifest.directory / REFERENCES_DIR

        if not refs_dir.exists():
            logger.debug(f"No references directory found for skill '{manifest.name}'")
            return []

        if not refs_dir.is_dir():
            logger.warning(f"References path is not a directory: {refs_dir}")
            return []

        references = []
        for ref_file in sorted(refs_dir.glob("*.md")):
            if ref_file.name.startswith("."):
                continue

            ref_info = ReferenceInfo(
                name=ref_file.stem,
                file_path=ref_file,
            )

            # 计算token数（如果文件较小，直接计算；否则估算）
            if ref_info.size_bytes < 100_000:
                try:
                    content = ref_file.read_text(encoding="utf-8")
                    ref_info.token_count = TokenBudget.count_tokens(content)
                except Exception as e:
                    logger.warning(f"Failed to count tokens for {ref_file}: {e}")
                    ref_info.token_count = self._estimate_tokens_from_size(ref_info.size_bytes)
            else:
                ref_info.token_count = self._estimate_tokens_from_size(ref_info.size_bytes)

            cache_key = f"{manifest.name}:{ref_info.name}"
            self._cache[cache_key] = ref_info

            logger.debug(
                f"Scanned reference: {ref_info.name}, "
                f"tokens={ref_info.token_count}, "
                f"size={ref_info.size_bytes} bytes"
            )

            references.append(ref_info)

        return references

    def load_reference(
        self,
        manifest: SkillManifest,
        reference_name: str,
    ) -> Optional[str]:
        """
        按需加载特定reference。

        Args:
            manifest: SkillManifest实例
            reference_name: Reference名称（不含.md扩展名）

        Returns:
            Reference内容，如果加载失败则返回None
        """
        refs_dir = manifest.directory / REFERENCES_DIR

        # 尝试多种扩展名
        for ext in [".md", ".txt", ""]:
            ref_file = refs_dir / f"{reference_name}{ext}"
            if ref_file.exists():
                return self._load_file(ref_file, manifest.name, reference_name)

        logger.warning(f"Reference not found: {reference_name} in {refs_dir}")
        return None

    def load_references(
        self,
        manifest: SkillManifest,
        reference_names: Optional[List[str]] = None,
    ) -> List[ReferenceInfo]:
        """
        加载多个references。

        Args:
            manifest: SkillManifest实例
            reference_names: 要加载的reference名称列表，如果为None则加载所有

        Returns:
            已加载的ReferenceInfo列表
        """
        scanned_refs = self.scan_references(manifest)

        if reference_names is None:
            names_to_load = [ref.name for ref in scanned_refs]
        else:
            names_to_load = reference_names

        loaded_refs = []
        for ref in scanned_refs:
            if ref.name in names_to_load:
                ref.load_content()
                loaded_refs.append(ref)

        return loaded_refs

    def get_references_in_budget(
        self,
        manifest: SkillManifest,
        current_token_usage: int,
        include_content: bool = False,
    ) -> List[ReferenceInfo]:
        """
        获取在预算内的references。

        根据当前token使用情况，计算还可以加载多少references。

        Args:
            manifest: SkillManifest实例
            current_token_usage: 当前已使用的token数
            include_content: 是否加载reference内容

        Returns:
            在预算内的ReferenceInfo列表
        """
        available_budget = self.max_context_budget - current_token_usage
        if available_budget <= 0:
            logger.warning(f"No budget remaining for references (used: {current_token_usage})")
            return []

        scanned_refs = self.scan_references(manifest)
        refs_in_budget = []
        remaining_budget = available_budget

        for ref in sorted(scanned_refs, key=lambda r: r.token_count):
            if ref.token_count > self.max_single_reference:
                logger.debug(
                    f"Skipping reference '{ref.name}': "
                    f"token_count={ref.token_count} > max={self.max_single_reference}"
                )
                continue

            if ref.token_count <= remaining_budget:
                if include_content:
                    ref.load_content()
                refs_in_budget.append(ref)
                remaining_budget -= ref.token_count
            else:
                logger.debug(
                    f"Reference '{ref.name}' exceeds remaining budget: "
                    f"{ref.token_count} > {remaining_budget}"
                )

        logger.info(
            f"Found {len(refs_in_budget)} references within budget "
            f"(remaining: {remaining_budget} tokens)"
        )

        return refs_in_budget

    def build_reference_context(
        self,
        manifest: SkillManifest,
        current_token_usage: int,
    ) -> Tuple[str, List[ReferenceInfo]]:
        """
        构建reference上下文。

        根据预算加载references，并格式化为prompt文本。

        Args:
            manifest: SkillManifest实例
            current_token_usage: 当前已使用的token数

        Returns:
            (格式化的reference文本, 加载的ReferenceInfo列表)
        """
        refs = self.get_references_in_budget(
            manifest,
            current_token_usage,
            include_content=True,
        )

        if not refs:
            return "", []

        lines = ["\n\n## References (loaded on-demand)"]
        for ref in refs:
            if ref.content:
                lines.append(f"\n### {ref.name}\n")
                lines.append(ref.content)

        context = "\n".join(lines)
        return context, refs

    def should_crop_references(
        self,
        manifest: SkillManifest,
        current_token_usage: int,
    ) -> bool:
        """
        判断是否需要裁剪references。

        当总token使用接近预算上限时，需要裁剪references。

        Args:
            manifest: SkillManifest实例
            current_token_usage: 当前已使用的token数

        Returns:
            是否需要裁剪
        """
        remaining = self.max_context_budget - current_token_usage
        scanned_refs = self.scan_references(manifest)

        if not scanned_refs:
            return False

        min_ref_tokens = min(r.token_count for r in scanned_refs) if scanned_refs else 0
        return remaining < min_ref_tokens

    def crop_to_budget(
        self,
        frontmatter_text: str,
        skill_content: str,
        manifest: SkillManifest,
        current_token_usage: int = 0,
    ) -> Dict[str, Any]:
        """
        智能裁剪到预算内。

        裁剪优先级：
        1. Frontmatter（最高优先级，必须保留）
        2. SKILL.md核心指令（尽量保留）
        3. References（可裁剪）

        Args:
            frontmatter_text: Frontmatter的YAML文本
            skill_content: SKILL.md正文内容
            manifest: SkillManifest实例
            current_token_usage: 当前已使用的token数（不含本skill）

        Returns:
            包含以下键的字典：
                - frontmatter: 保留的frontmatter文本
                - content: 保留的skill内容
                - references: 保留的reference内容列表
                - total_tokens: 总token数
                - cropped: 是否进行了裁剪
        """
        encoder_token_count = TokenBudget.count_tokens

        frontmatter_tokens = encoder_token_count(frontmatter_text)
        content_tokens = encoder_token_count(skill_content)

        budget_for_skill = self.max_context_budget - current_token_usage
        budget_for_refs = budget_for_skill - frontmatter_tokens - content_tokens

        cropped = False
        loaded_refs: List[str] = []
        ref_tokens_total = 0

        if budget_for_refs > 0:
            scanned_refs = self.scan_references(manifest)
            for ref in sorted(scanned_refs, key=lambda r: r.token_count):
                if ref.token_count <= budget_for_refs - ref_tokens_total:
                    content = ref.load_content()
                    loaded_refs.append(content)
                    ref_tokens_total += ref.token_count
                else:
                    cropped = True
                    logger.debug(
                        f"Cropping reference '{ref.name}': "
                        f"would exceed budget by {ref.token_count - (budget_for_refs - ref_tokens_total)} tokens"
                    )
        else:
            cropped = True
            logger.warning(
                f"No budget for references "
                f"(frontmatter={frontmatter_tokens}, content={content_tokens})"
            )

        if budget_for_skill < frontmatter_tokens + content_tokens:
            remaining_for_content = budget_for_skill - frontmatter_tokens
            if remaining_for_content > 0:
                skill_content = TokenBudget.truncate_to_budget(
                    skill_content, remaining_for_content
                )
                cropped = True
            else:
                skill_content = ""
                cropped = True

        total_tokens = (
            frontmatter_tokens
            + encoder_token_count(skill_content)
            + ref_tokens_total
        )

        return {
            "frontmatter": frontmatter_text,
            "content": skill_content,
            "references": loaded_refs,
            "total_tokens": total_tokens,
            "cropped": cropped,
        }

    def get_cache_stats(self) -> Dict[str, Any]:
        """
        获取缓存统计。

        Returns:
            缓存统计信息
        """
        total_cached = len(self._cache)
        loaded_count = sum(1 for ref in self._cache.values() if ref.is_loaded)
        total_tokens = sum(ref.token_count for ref in self._cache.values())

        return {
            "total_cached": total_cached,
            "loaded_count": loaded_count,
            "total_tokens": total_tokens,
        }

    def clear_cache(self) -> None:
        """清空reference缓存。"""
        for ref in self._cache.values():
            ref.unload()
        self._cache.clear()
        logger.info("Reference cache cleared")

    @staticmethod
    def _load_file(
        file_path: Path,
        skill_name: str,
        ref_name: str,
    ) -> Optional[str]:
        """
        加载文件内容。

        Args:
            file_path: 文件路径
            skill_name: Skill名称
            ref_name: Reference名称

        Returns:
            文件内容，如果加载失败则返回None
        """
        try:
            content = file_path.read_text(encoding="utf-8")
            logger.debug(f"Loaded reference '{ref_name}' for skill '{skill_name}'")
            return content
        except Exception as e:
            logger.error(f"Failed to load reference {file_path}: {e}")
            return None

    @staticmethod
    def _estimate_tokens_from_size(size_bytes: int) -> int:
        """
        根据文件大小估算token数。

        粗略估算：1 token ≈ 4 bytes（英文）或 1-2 bytes（中文）
        这里使用保守估算：1 token ≈ 3 bytes

        Args:
            size_bytes: 文件大小（字节）

        Returns:
            估算的token数
        """
        return size_bytes // 3
