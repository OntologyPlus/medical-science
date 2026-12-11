"""
Wiki 加工器服务 —— 知识加工流水线。

提供 map-reduce 模式对原始材料（文献/文档）进行加工、跨原料聚合、
reverse-citation 绑定、JSON Schema 验证，以及基于 networkx 的文献关联分析。

注意：networkx 是可选依赖，若需使用关联分析功能，请手动安装：
    pip install networkx
"""
from __future__ import annotations

import enum
import hashlib
import json
import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session

from app.models.wiki import WikiPage
from app.models.document import Document
from app.models.literature import Literature

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class ProcessingMode(str, enum.Enum):
    """知识加工模式。"""
    map = "map"          # 单原料独立加工
    reduce = "reduce"    # 多原料聚合加工
    map_reduce = "map_reduce"  # 先 map 后 reduce


class KnowledgeType(str, enum.Enum):
    """知识条目类型。"""
    entity = "entity"
    concept = "concept"
    topic = "topic"
    comparison = "comparison"
    finding = "finding"
    hypothesis = "hypothesis"


class CitationDirection(str, enum.Enum):
    """引用方向。"""
    forward = "forward"      # 知识 → 源 chunk
    reverse = "reverse"      # 源 chunk → 知识


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class SourceChunk:
    """源数据块 —— 来自一份文献/文档的一个片段。"""
    chunk_id: str
    source_id: int           # document_id 或 literature_id
    source_type: str         # "document" | "literature"
    source_title: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def fingerprint(self) -> str:
        """生成内容指纹，用于去重。"""
        return hashlib.sha256(self.content.encode("utf-8")).hexdigest()[:16]


@dataclass
class KnowledgeItem:
    """加工产出的知识条目。"""
    title: str
    knowledge_type: KnowledgeType
    content: str
    source_chunks: List[str] = field(default_factory=list)   # chunk_id 列表
    confidence: float = 1.0
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_wiki_page_type(self) -> str:
        """映射到 WikiPage.page_type。"""
        mapping = {
            KnowledgeType.entity: "entity",
            KnowledgeType.concept: "concept",
            KnowledgeType.topic: "topic",
            KnowledgeType.comparison: "comparison",
            KnowledgeType.finding: "topic",
            KnowledgeType.hypothesis: "concept",
        }
        return mapping.get(self.knowledge_type, "topic")


@dataclass
class CitationLink:
    """引用链接 —— 知识条目与源 chunk 之间的关联。"""
    knowledge_title: str
    chunk_id: str
    source_id: int
    source_type: str
    direction: CitationDirection = CitationDirection.reverse
    quote: str = ""  # 被引用的原文片段


@dataclass
class ProcessingResult:
    """加工流水线最终产出。"""
    items: List[KnowledgeItem] = field(default_factory=list)
    citations: List[CitationLink] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# JSON Schema 模板（可选验证）
# ---------------------------------------------------------------------------

DEFAULT_KNOWLEDGE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["title", "knowledge_type", "content"],
                "properties": {
                    "title": {"type": "string"},
                    "knowledge_type": {
                        "type": "string",
                        "enum": ["entity", "concept", "topic", "comparison", "finding", "hypothesis"],
                    },
                    "content": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
            },
        },
    },
}


# ---------------------------------------------------------------------------
# WikiProcessor
# ---------------------------------------------------------------------------

class WikiProcessor:
    """
    Wiki 知识加工流水线服务。

    核心流程：
    1. map 阶段 —— 对每份原料独立提取知识条目
    2. reduce 阶段 —— 跨原料聚合、去重、合并引用
    3. 绑定 reverse-citation 到源 chunk
    4. 输出 JSON + 可选 JSON Schema 验证
    5. 文献关联分析（networkx）
    """

    def __init__(self, schema: Optional[Dict[str, Any]] = None) -> None:
        """
        初始化加工器。

        Args:
            schema: 可选的 JSON Schema 用于验证输出格式。
                    若未提供，将使用 DEFAULT_KNOWLEDGE_SCHEMA。
        """
        self.schema = schema or DEFAULT_KNOWLEDGE_SCHEMA

    # ── 公开 API ────────────────────────────────────────────────

    def process(
        self,
        db: Session,
        notebook_id: int,
        mode: ProcessingMode = ProcessingMode.map_reduce,
        source_ids: Optional[List[int]] = None,
        source_type: str = "all",
        json_schema: Optional[Dict[str, Any]] = None,
    ) -> ProcessingResult:
        """
        执行完整的知识加工流水线。

        Args:
            db: 数据库会话
            notebook_id: 笔记本 ID
            mode: 加工模式（map / reduce / map_reduce）
            source_ids: 指定要加工的原料 ID 列表，None 表示全部
            source_type: 原料类型过滤 —— "document" / "literature" / "all"
            json_schema: 可选的 JSON Schema，用于覆盖默认 schema

        Returns:
            ProcessingResult —— 包含知识条目、引用链接和统计信息
        """
        chunks = self._collect_chunks(db, notebook_id, source_ids, source_type)
        logger.info(f"Collected {len(chunks)} source chunks for notebook {notebook_id}")

        if mode == ProcessingMode.map:
            return self._map_stage(chunks, json_schema)
        elif mode == ProcessingMode.reduce:
            return self._reduce_stage(chunks, json_schema)
        else:
            return self._map_reduce_stage(chunks, json_schema)

    def process_and_persist(
        self,
        db: Session,
        notebook_id: int,
        mode: ProcessingMode = ProcessingMode.map_reduce,
        source_ids: Optional[List[int]] = None,
        source_type: str = "all",
    ) -> ProcessingResult:
        """
        执行加工流水线并将结果持久化到 WikiPage 表。

        参数与 process() 相同。
        """
        result = self.process(db, notebook_id, mode, source_ids, source_type)

        for item in result.items:
            self._persist_item(db, notebook_id, item, result.citations)

        db.commit()
        logger.info(
            f"Persisted {len(result.items)} knowledge items for notebook {notebook_id}"
        )
        return result

    def analyze_literature_graph(
        self,
        db: Session,
        notebook_id: int,
    ) -> Dict[str, Any]:
        """
        基于 networkx 构建文献/页面间的关联图并计算图指标。

        分析包括：
        - 最短路径分析
        - 社区检测（Louvain / label propagation）
        - 中心性计算（degree, betweenness, closeness）

        Returns:
            包含图统计指标和关键发现的字典。

        Note:
            需要安装 networkx: pip install networkx
        """
        try:
            import networkx as nx
        except ImportError:
            logger.error(
                "networkx is not installed. Please run: pip install networkx"
            )
            return {"error": "networkx not installed"}

        pages = (
            db.query(WikiPage)
            .filter(WikiPage.notebook_id == notebook_id)
            .all()
        )

        if len(pages) < 2:
            return {
                "node_count": len(pages),
                "edge_count": 0,
                "message": "Not enough pages for graph analysis",
            }

        g = nx.Graph()

        for page in pages:
            g.add_node(
                page.id,
                title=page.title,
                page_type=page.page_type,
                tags=page.tags or [],
                source_ids=page.source_document_ids or [],
            )

        # 基于共现的标签建立边
        tag_to_pages: Dict[str, List[int]] = {}
        for page in pages:
            for tag in (page.tags or []):
                tag_to_pages.setdefault(tag, []).append(page.id)

        edge_set: Set[Tuple[int, int]] = set()
        for tag, page_ids in tag_to_pages.items():
            for i in range(len(page_ids)):
                for j in range(i + 1, len(page_ids)):
                    edge_set.add((page_ids[i], page_ids[j]))

        for n1, n2 in edge_set:
            if g.has_node(n1) and g.has_node(n2):
                existing = g[n1][n2].get("weight", 0)
                g.add_edge(n1, n2, weight=existing + 1)

        # 基于共享源文档建立边
        for page in pages:
            for src_id in (page.source_document_ids or []):
                src_key = f"src:{src_id}"
                if not g.has_node(src_key):
                    g.add_node(src_key, type="source", source_id=src_id)
                g.add_edge(page.id, src_key, weight=0.5)

        # ── 图指标计算 ──
        analysis: Dict[str, Any] = {
            "node_count": g.number_of_nodes(),
            "edge_count": g.number_of_edges(),
            "density": nx.density(g),
            "connected_components": nx.number_connected_components(g),
        }

        # 最短路径（仅计算页面节点之间）
        page_nodes = [n for n in g.nodes() if isinstance(n, int)]
        if len(page_nodes) >= 2:
            try:
                lengths = dict(nx.all_pairs_shortest_path_length(g, cutoff=5))
                max_path = 0
                longest_pair = None
                for n1 in page_nodes:
                    for n2 in page_nodes:
                        if n1 != n2 and n1 in lengths and n2 in lengths[n1]:
                            d = lengths[n1][n2]
                            if d > max_path:
                                max_path = d
                                longest_pair = (n1, n2)
                analysis["diameter"] = max_path
                analysis["longest_shortest_path"] = longest_pair
            except nx.NetworkXError:
                analysis["diameter"] = None

        # 中心性
        try:
            degree_centrality = nx.degree_centrality(g)
            betweenness = nx.betweenness_centrality(g)
            closeness = nx.closeness_centrality(g)

            # 取 page 节点中中心性最高的 Top 5
            page_degree = sorted(
                [(n, v) for n, v in degree_centrality.items() if isinstance(n, int)],
                key=lambda x: x[1],
                reverse=True,
            )[:5]
            page_betweenness = sorted(
                [(n, v) for n, v in betweenness.items() if isinstance(n, int)],
                key=lambda x: x[1],
                reverse=True,
            )[:5]

            analysis["top_degree_nodes"] = [
                {"id": n, "title": g.nodes[n].get("title", ""), "centrality": v}
                for n, v in page_degree
            ]
            analysis["top_betweenness_nodes"] = [
                {"id": n, "title": g.nodes[n].get("title", ""), "centrality": v}
                for n, v in page_betweenness
            ]
        except Exception as e:
            logger.warning(f"Centrality calculation failed: {e}")
            analysis["top_degree_nodes"] = []
            analysis["top_betweenness_nodes"] = []

        # 社区检测 —— 优先尝试 Louvain（需要 python-louvain），
        # 降级到 label propagation
        try:
            import community as community_louvain  # type: ignore

            partition = community_louvain.best_partition(g)
            communities: Dict[int, List[int]] = {}
            for node, comm_id in partition.items():
                communities.setdefault(comm_id, []).append(node)
            analysis["communities"] = {
                str(k): {
                    "size": len(v),
                    "page_nodes": [n for n in v if isinstance(n, int)],
                }
                for k, v in sorted(communities.items(), key=lambda x: -len(x[1]))
            }
        except ImportError:
            try:
                communities_nx = nx.community.label_propagation_communities(g)
                analysis["communities_label_propagation"] = [
                    {"size": len(c), "page_nodes": [n for n in c if isinstance(n, int)]}
                    for c in communities_nx
                ]
            except Exception as e:
                logger.warning(f"Community detection failed: {e}")
                analysis["communities"] = {}

        try:
            from app.services.graph_store import graph_store
            persist_nodes = []
            persist_edges = []
            for nid, data in g.nodes(data=True):
                persist_nodes.append({
                    "key": str(nid),
                    "type": data.get("type") or data.get("page_type") or "wiki_page",
                    "title": data.get("title") or str(nid),
                    "properties": {
                        "tags": data.get("tags") or [],
                        "source_ids": data.get("source_ids") or [],
                    },
                })
            for n1, n2, data in g.edges(data=True):
                persist_edges.append({
                    "source": str(n1),
                    "target": str(n2),
                    "relation": "related",
                    "weight": data.get("weight") or 1.0,
                })
            persisted = graph_store.replace_snapshot(db, notebook_id, persist_nodes, persist_edges)
            analysis["persisted"] = persisted
        except Exception as e:
            logger.warning(f"Graph persist skipped: {e}")

        return analysis

    # ── Map 阶段 ────────────────────────────────────────────────

    def _map_stage(
        self,
        chunks: List[SourceChunk],
        json_schema: Optional[Dict[str, Any]] = None,
    ) -> ProcessingResult:
        """
        Map 阶段：对每个源数据块独立提取知识条目。

        每个 chunk 调用 LLM 独立加工，产出原始知识条目和引用链接。
        """
        from app.services.llm_service import llm_service

        all_items: List[KnowledgeItem] = []
        all_citations: List[CitationLink] = []

        for chunk in chunks:
            prompt = self._build_map_prompt(chunk)
            raw_json = llm_service.extract_json(prompt, temperature=0.1)
            if not raw_json:
                logger.warning(f"LLM extraction failed for chunk {chunk.chunk_id}")
                continue

            items = self._parse_map_output(chunk, raw_json)
            all_items.extend(items)

            # 绑定 reverse-citation
            for item in items:
                all_citations.append(
                    CitationLink(
                        knowledge_title=item.title,
                        chunk_id=chunk.chunk_id,
                        source_id=chunk.source_id,
                        source_type=chunk.source_type,
                        direction=CitationDirection.reverse,
                        quote=chunk.content[:200],
                    )
                )

        return ProcessingResult(
            items=all_items,
            citations=all_citations,
            stats={
                "mode": "map",
                "input_chunks": len(chunks),
                "output_items": len(all_items),
            },
        )

    # ── Reduce 阶段 ─────────────────────────────────────────────

    def _reduce_stage(
        self,
        chunks: List[SourceChunk],
        json_schema: Optional[Dict[str, Any]] = None,
    ) -> ProcessingResult:
        """
        Reduce 阶段：将所有源数据块聚合后进行整体知识加工。

        适合原料数量较少或需要全局上下文的场景。
        """
        from app.services.llm_service import llm_service

        combined_content = self._combine_chunks(chunks, max_chars=80000)

        prompt = self._build_reduce_prompt(combined_content, len(chunks))
        raw_json = llm_service.extract_json(prompt, temperature=0.1)
        if not raw_json:
            logger.error("LLM reduce extraction failed")
            return ProcessingResult(
                stats={"mode": "reduce", "input_chunks": len(chunks), "output_items": 0}
            )

        # 为每个条目关联所有源 chunks
        all_chunk_ids = [c.chunk_id for c in chunks]
        items = self._parse_map_output(
            SourceChunk(
                chunk_id="combined",
                source_id=0,
                source_type="combined",
                source_title="聚合原料",
                content="",
            ),
            raw_json,
        )
        for item in items:
            item.source_chunks = all_chunk_ids

        citations = [
            CitationLink(
                knowledge_title=item.title,
                chunk_id=c.chunk_id,
                source_id=c.source_id,
                source_type=c.source_type,
                direction=CitationDirection.reverse,
            )
            for item in items
            for c in chunks
        ]

        result = ProcessingResult(
            items=items,
            citations=citations,
            stats={
                "mode": "reduce",
                "input_chunks": len(chunks),
                "output_items": len(items),
            },
        )

        # JSON Schema 验证
        self._validate_output(result, json_schema)

        return result

    # ── Map-Reduce 阶段 ─────────────────────────────────────────

    def _map_reduce_stage(
        self,
        chunks: List[SourceChunk],
        json_schema: Optional[Dict[str, Any]] = None,
    ) -> ProcessingResult:
        """
        Map-Reduce 阶段：先对每个 chunk 独立加工，再聚合去重合并。
        """
        from app.services.llm_service import llm_service

        # --- Map ---
        map_results: List[ProcessingResult] = []
        for chunk in chunks:
            prompt = self._build_map_prompt(chunk)
            raw_json = llm_service.extract_json(prompt, temperature=0.1)
            if raw_json:
                items = self._parse_map_output(chunk, raw_json)
                citations = [
                    CitationLink(
                        knowledge_title=item.title,
                        chunk_id=chunk.chunk_id,
                        source_id=chunk.source_id,
                        source_type=chunk.source_type,
                        direction=CitationDirection.reverse,
                    )
                    for item in items
                ]
                map_results.append(
                    ProcessingResult(items=items, citations=citations)
                )

        # 收集所有 map 阶段的条目
        raw_items: List[KnowledgeItem] = []
        for r in map_results:
            raw_items.extend(r.items)

        if not raw_items:
            return ProcessingResult(
                stats={"mode": "map_reduce", "input_chunks": len(chunks), "output_items": 0}
            )

        # --- Reduce：聚合去重 ---
        merged = self._merge_items(raw_items)
        merged_titles = {item.title for item in merged}

        # 重建 citations
        all_citations: List[CitationLink] = []
        for r in map_results:
            for c in r.citations:
                if c.knowledge_title in merged_titles:
                    all_citations.append(c)

        result = ProcessingResult(
            items=merged,
            citations=all_citations,
            stats={
                "mode": "map_reduce",
                "input_chunks": len(chunks),
                "map_items": len(raw_items),
                "output_items": len(merged),
                "dedup_ratio": round(
                    1 - len(merged) / len(raw_items), 2
                ) if raw_items else 0,
            },
        )

        self._validate_output(result, json_schema)

        return result

    # ── 数据收集 ────────────────────────────────────────────────

    def _collect_chunks(
        self,
        db: Session,
        notebook_id: int,
        source_ids: Optional[List[int]],
        source_type: str,
    ) -> List[SourceChunk]:
        """从数据库收集源数据块。"""
        chunks: List[SourceChunk] = []

        if source_type in ("document", "all"):
            doc_query = db.query(Document).filter(
                Document.notebook_id == notebook_id
            )
            if source_ids:
                doc_query = doc_query.filter(Document.id.in_(source_ids))
            for doc in doc_query.all():
                content = self._extract_document_text(db, doc)
                if content:
                    sub_chunks = self._split_into_chunks(content, doc.id, doc.title)
                    chunks.extend(sub_chunks)

        if source_type in ("literature", "all"):
            lit_query = db.query(Literature).filter(
                Literature.notebook_id == notebook_id
            )
            if source_ids:
                lit_query = lit_query.filter(Literature.id.in_(source_ids))
            for lit in lit_query.all():
                content = lit.abstract or ""
                if lit.file_path:
                    file_text = self._extract_file_text(lit.file_path)
                    content = content + "\n" + file_text if content else file_text
                if content.strip():
                    sub_chunks = self._split_into_chunks(
                        content, lit.id, lit.title or lit.authors or "Unknown"
                    )
                    chunks.extend(sub_chunks)

        return chunks

    def _split_into_chunks(
        self, text: str, source_id: int, source_title: str, chunk_size: int = 4000
    ) -> List[SourceChunk]:
        """将长文本切分为多个 chunk。"""
        chunks: List[SourceChunk] = []
        paragraphs = text.split("\n\n")

        current_text = ""
        for para in paragraphs:
            if len(current_text) + len(para) > chunk_size and current_text:
                chunks.append(
                    SourceChunk(
                        chunk_id=f"{source_id}_{len(chunks)}",
                        source_id=source_id,
                        source_type="document",
                        source_title=source_title,
                        content=current_text.strip(),
                    )
                )
                current_text = ""
            current_text += para + "\n\n"

        if current_text.strip():
            chunks.append(
                SourceChunk(
                    chunk_id=f"{source_id}_{len(chunks)}",
                    source_id=source_id,
                    source_type="document",
                    source_title=source_title,
                    content=current_text.strip(),
                )
            )

        return chunks

    def _extract_document_text(self, db: Session, doc: Document) -> str:
        """提取 Document 的文本内容。"""
        from app.utils.pdf_parser import parse_pdf

        if doc.file_path:
            try:
                parsed = parse_pdf(doc.file_path)
                return parsed.get("text", "")
            except Exception as e:
                logger.error(f"Failed to parse document {doc.id}: {e}")
        return ""

    def _extract_file_text(self, file_path: str) -> str:
        """从文件路径提取文本。"""
        from app.utils.pdf_parser import parse_pdf

        try:
            parsed = parse_pdf(file_path)
            return parsed.get("text", "")
        except Exception as e:
            logger.error(f"Failed to parse file {file_path}: {e}")
            return ""

    def _combine_chunks(
        self, chunks: List[SourceChunk], max_chars: int = 80000
    ) -> str:
        """将多个 chunk 合并为一段文本，截断到最大长度。"""
        parts = []
        total = 0
        for c in chunks:
            header = f"--- [{c.source_type}:{c.source_id}] {c.source_title} ---\n"
            content = header + c.content + "\n\n"
            if total + len(content) > max_chars:
                remaining = max_chars - total
                if remaining > 100:
                    parts.append(content[:remaining])
                break
            parts.append(content)
            total += len(content)
        return "\n".join(parts)

    # ── LLM Prompt 构建 ─────────────────────────────────────────

    def _build_map_prompt(self, chunk: SourceChunk) -> str:
        """构建 map 阶段的 LLM prompt。"""
        return f"""你是一个专业的医学知识提取助手。请从以下文献/文档片段中提取结构化知识。

来源: [{chunk.source_type}:{chunk.source_id}] {chunk.source_title}

请严格返回以下 JSON 格式，不要包含任何其他文本：
{{
  "items": [
    {{
      "title": "条目名称",
      "knowledge_type": "entity|concept|topic|comparison|finding|hypothesis",
      "content": "详细描述（Markdown 格式）",
      "tags": ["标签1", "标签2"],
      "confidence": 0.9
    }}
  ]
}}

文本内容：
{chunk.content}
"""

    def _build_reduce_prompt(self, combined_text: str, chunk_count: int) -> str:
        """构建 reduce 阶段的 LLM prompt。"""
        return f"""你是一个专业的医学知识整合助手。以下文本整合了 {chunk_count} 个来源的内容。

请综合分析所有内容，提取关键知识并去除重复信息。返回以下 JSON 格式：
{{
  "items": [
    {{
      "title": "条目名称",
      "knowledge_type": "entity|concept|topic|comparison|finding|hypothesis",
      "content": "详细描述（Markdown 格式）",
      "tags": ["标签1", "标签2"],
      "confidence": 0.9
    }}
  ]
}}

文本内容：
{combined_text}
"""

    # ── 解析与合并 ──────────────────────────────────────────────

    def _parse_map_output(
        self, chunk: SourceChunk, raw: Dict[str, Any]
    ) -> List[KnowledgeItem]:
        """解析 LLM 输出的 JSON 为 KnowledgeItem 列表。"""
        items: List[KnowledgeItem] = []
        raw_items = raw.get("items", raw.get("entities", []))

        for raw_item in raw_items:
            try:
                kt = KnowledgeType(raw_item.get("knowledge_type", "topic"))
            except ValueError:
                kt = KnowledgeType.topic

            items.append(
                KnowledgeItem(
                    title=raw_item.get("title", "Untitled"),
                    knowledge_type=kt,
                    content=raw_item.get("content", ""),
                    source_chunks=[chunk.chunk_id],
                    confidence=raw_item.get("confidence", 0.8),
                    tags=raw_item.get("tags", []),
                    metadata={
                        "source_id": chunk.source_id,
                        "source_type": chunk.source_type,
                        "source_title": chunk.source_title,
                    },
                )
            )
        return items

    def _merge_items(self, items: List[KnowledgeItem]) -> List[KnowledgeItem]:
        """
        合并同名/相似标题的知识条目。

        规则：
        - 相同 title 的条目合并内容
        - 合并 source_chunks 和 tags
        - 取最高 confidence
        """
        merged: Dict[str, KnowledgeItem] = {}

        for item in items:
            key = item.title.strip().lower()
            if key in merged:
                existing = merged[key]
                if item.content and item.content not in existing.content:
                    existing.content += "\n\n--- 补充 ---\n\n" + item.content
                existing.source_chunks.extend(
                    cid for cid in item.source_chunks
                    if cid not in existing.source_chunks
                )
                existing.confidence = max(existing.confidence, item.confidence)
                existing.tags = list(set(existing.tags + item.tags))
                existing.metadata.update(item.metadata)
            else:
                merged[key] = KnowledgeItem(
                    title=item.title,
                    knowledge_type=item.knowledge_type,
                    content=item.content,
                    source_chunks=list(item.source_chunks),
                    confidence=item.confidence,
                    tags=list(item.tags),
                    metadata=dict(item.metadata),
                )

        return list(merged.values())

    # ── 验证 ────────────────────────────────────────────────────

    def _validate_output(
        self, result: ProcessingResult, json_schema: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        对加工结果进行 JSON Schema 验证。

        Returns:
            验证是否通过。如果 jsonschema 库未安装，返回 True（跳过验证）。
        """
        schema = json_schema or self.schema
        if not schema:
            return True

        try:
            import jsonschema  # type: ignore
        except ImportError:
            logger.warning(
                "jsonschema not installed, skipping validation. "
                "Install with: pip install jsonschema"
            )
            return True

        payload = {
            "items": [
                {
                    "title": item.title,
                    "knowledge_type": item.knowledge_type.value,
                    "content": item.content,
                    "tags": item.tags,
                    "confidence": item.confidence,
                }
                for item in result.items
            ]
        }

        try:
            jsonschema.validate(instance=payload, schema=schema)
            logger.info("JSON Schema validation passed")
            return True
        except jsonschema.ValidationError as e:
            logger.warning(f"JSON Schema validation failed: {e.message}")
            result.stats["validation_error"] = e.message
            return False

    # ── 持久化 ──────────────────────────────────────────────────

    def _persist_item(
        self,
        db: Session,
        notebook_id: int,
        item: KnowledgeItem,
        citations: List[CitationLink],
    ) -> WikiPage:
        """将知识条目持久化为 WikiPage。"""
        import re

        slug = re.sub(r"[^\w\s-]", "", item.title.lower().strip())
        slug = re.sub(r"[\s_]+", "-", slug).strip("-")[:200]

        existing = (
            db.query(WikiPage)
            .filter(
                WikiPage.notebook_id == notebook_id,
                WikiPage.slug == slug,
                WikiPage.page_type == item.to_wiki_page_type(),
            )
            .first()
        )

        source_ids = list(
            set(
                c.source_id
                for c in citations
                if c.knowledge_title == item.title
            )
        )

        all_tags = list(set(item.tags + [item.knowledge_type.value]))

        content = item.content
        if item.source_chunks:
            content += "\n\n--- 来源追溯 ---\n"
            for cid in item.source_chunks:
                content += f"- chunk_id: {cid}\n"

        if existing:
            existing.content = content
            existing.tags = all_tags
            existing.source_document_ids = source_ids
            existing.version += 1
            return existing
        else:
            page = WikiPage(
                notebook_id=notebook_id,
                title=item.title,
                slug=slug or item.title.lower()[:50],
                content=content,
                page_type=item.to_wiki_page_type(),
                source_document_ids=source_ids,
                tags=all_tags,
            )
            db.add(page)
            db.flush()
            return page


wiki_processor = WikiProcessor()
