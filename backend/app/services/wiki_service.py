import re
import logging
from typing import Optional
from sqlalchemy.orm import Session

from app.models.wiki import WikiPage
from app.models.document import Document
from app.models.literature import Literature
from app.utils.pdf_parser import parse_pdf

logger = logging.getLogger(__name__)

DISTILL_PROMPT = """你是一个专业的医学知识提取助手。请从以下文档内容中提取结构化知识，返回JSON格式。

提取规则：
1. entities: 实体页 — 药物名、疾病名、术语定义等具体实体
2. concepts: 概念页 — 机制、方法、标准等抽象概念
3. topics: 主题摘要 — 关键发现、结论等主题性内容
4. comparisons: 对比表 — 如果文档中有对比数据（如试验组vs对照组），提取为Markdown表格

请严格返回以下JSON格式，不要包含任何其他文本：
{
  "entities": [{"name": "实体名", "type": "drug/disease/term", "description": "详细描述"}],
  "concepts": [{"name": "概念名", "description": "详细描述"}],
  "topics": [{"title": "主题标题", "summary": "详细摘要"}],
  "comparisons": [{"title": "对比标题", "content": "| 指标 | 试验组 | 对照组 |\\n|---|---|---|\\n| ... | ... | ... |"}]
}

如果某个类别没有内容，返回空数组。

文档内容：
{text}"""

CROSS_REF_PROMPT = """你是一个知识关联分析助手。以下是来自同一笔记本的多个Wiki页面摘要，请分析它们之间的关联关系。

页面列表：
{pages_summary}

请返回JSON格式，列出发现的关联：
{
  "relations": [
    {"page_id_1": 1, "page_id_2": 2, "relation": "关联描述", "shared_tags": ["标签1", "标签2"]}
  ]
}

只返回有意义的关联，不要包含无实质关联的页面对。"""


class WikiService:
    """Wiki预蒸馏服务：文档→结构化知识页面"""

    def distill_document(self, db: Session, notebook_id: int, document_id: int) -> list[WikiPage]:
        """文档→Wiki页面蒸馏"""
        # 获取文档文本
        text = self._get_document_text(db, document_id)
        if not text or not text.strip():
            logger.warning(f"Document {document_id} has no extractable text, skipping distillation")
            return []

        # 用LLM提取结构化知识
        from app.services.llm_service import llm_service

        # 截取文本避免超出token限制
        truncated_text = text[:12000]
        prompt = DISTILL_PROMPT.format(text=truncated_text)

        result = llm_service.extract_json(prompt, temperature=0.1)
        if not result:
            logger.error(f"LLM distillation failed for document {document_id}")
            return []

        # 为每个提取结果创建/更新 WikiPage
        created_pages = []

        for entity in result.get("entities", []):
            page = self._upsert_page(
                db, notebook_id=notebook_id,
                title=entity["name"],
                page_type="entity",
                content=self._build_entity_content(entity),
                source_document_ids=[document_id],
                tags=[entity.get("type", ""), entity["name"]],
            )
            if page:
                created_pages.append(page)

        for concept in result.get("concepts", []):
            page = self._upsert_page(
                db, notebook_id=notebook_id,
                title=concept["name"],
                page_type="concept",
                content=self._build_concept_content(concept),
                source_document_ids=[document_id],
                tags=[concept["name"]],
            )
            if page:
                created_pages.append(page)

        for topic in result.get("topics", []):
            page = self._upsert_page(
                db, notebook_id=notebook_id,
                title=topic["title"],
                page_type="topic",
                content=self._build_topic_content(topic),
                source_document_ids=[document_id],
                tags=[],
            )
            if page:
                created_pages.append(page)

        for comparison in result.get("comparisons", []):
            page = self._upsert_page(
                db, notebook_id=notebook_id,
                title=comparison["title"],
                page_type="comparison",
                content=comparison.get("content", ""),
                source_document_ids=[document_id],
                tags=[],
            )
            if page:
                created_pages.append(page)

        db.commit()
        logger.info(f"Distilled document {document_id}: created {len(created_pages)} wiki pages")
        return created_pages

    def distill_notebook(self, db: Session, notebook_id: int) -> dict:
        """笔记本级蒸馏：逐文档蒸馏 + 跨文档交叉引用"""
        # 获取笔记本所有文档
        documents = db.query(Document).filter(Document.notebook_id == notebook_id).all()
        literatures = db.query(Literature).filter(Literature.notebook_id == notebook_id).all()

        total_pages_created = 0
        errors = []

        # 逐个文档蒸馏
        for doc in documents:
            try:
                pages = self.distill_document(db, notebook_id, doc.id)
                total_pages_created += len(pages)
            except Exception as e:
                logger.error(f"Failed to distill document {doc.id}: {e}")
                errors.append({"document_id": doc.id, "error": str(e)})

        for lit in literatures:
            try:
                pages = self.distill_document(db, notebook_id, lit.id)
                total_pages_created += len(pages)
            except Exception as e:
                logger.error(f"Failed to distill literature {lit.id}: {e}")
                errors.append({"document_id": lit.id, "error": str(e)})

        # 跨文档交叉引用
        cross_ref_count = 0
        try:
            cross_ref_count = self._cross_reference(db, notebook_id)
        except Exception as e:
            logger.error(f"Cross-reference failed for notebook {notebook_id}: {e}")
            errors.append({"step": "cross_reference", "error": str(e)})

        return {
            "total_documents": len(documents) + len(literatures),
            "total_pages_created": total_pages_created,
            "cross_references_found": cross_ref_count,
            "errors": errors,
        }

    def search_knowledge(self, db: Session, notebook_id: Optional[int], query: str) -> dict:
        """智能知识检索（双轨：Wiki优先，不足则降级RAG）。notebook_id=None 时跨全部 notebook 检索。"""
        # 先查Wiki层
        wiki_results = self._search_wiki(db, notebook_id, query)

        if len(wiki_results) >= 3:
            return {
                "source": "wiki",
                "results": wiki_results,
                "total": len(wiki_results),
            }

        # Wiki结果不足，降级到RAG检索
        from app.services.rag_service import rag_service

        rag_results = rag_service.search(query, notebook_id, top_k=10)

        return {
            "source": "rag",
            "wiki_results": wiki_results,
            "rag_results": rag_results,
            "total": len(wiki_results) + len(rag_results),
        }

    def get_page(self, db: Session, page_id: int) -> Optional[WikiPage]:
        """获取Wiki页面"""
        return db.query(WikiPage).filter(WikiPage.id == page_id).first()

    def list_pages(
        self,
        db: Session,
        notebook_id: int,
        page_type: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[WikiPage], int]:
        """Wiki页面列表"""
        query = db.query(WikiPage).filter(WikiPage.notebook_id == notebook_id)

        if page_type:
            query = query.filter(WikiPage.page_type == page_type)

        if search:
            search_pattern = f"%{search}%"
            query = query.filter(
                (WikiPage.title.ilike(search_pattern))
                | (WikiPage.content.ilike(search_pattern))
            )

        total = query.count()
        items = (
            query.order_by(WikiPage.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return items, total

    def update_page(self, db: Session, page_id: int, data: dict) -> Optional[WikiPage]:
        """更新Wiki页面（版本+1）"""
        page = db.query(WikiPage).filter(WikiPage.id == page_id).first()
        if not page:
            return None

        if data.get("title") is not None:
            page.title = data["title"]
            page.slug = self._generate_slug(data["title"])
        if data.get("content") is not None:
            page.content = data["content"]
        if data.get("page_type") is not None:
            page.page_type = data["page_type"]
        if data.get("tags") is not None:
            page.tags = data["tags"]
        if data.get("source_document_ids") is not None:
            page.source_document_ids = data["source_document_ids"]

        page.version += 1
        db.commit()
        db.refresh(page)
        return page

    def delete_page(self, db: Session, page_id: int) -> bool:
        """删除Wiki页面"""
        page = db.query(WikiPage).filter(WikiPage.id == page_id).first()
        if not page:
            return False
        db.delete(page)
        db.commit()
        logger.info(f"Wiki page deleted: id={page_id}")
        return True

    def lint_wiki(self, db: Session, notebook_id: int) -> dict:
        """Wiki质量检查"""
        pages = db.query(WikiPage).filter(WikiPage.notebook_id == notebook_id).all()
        issues = []
        suggestions = []

        # 获取笔记本所有文档ID
        doc_ids = {
            doc.id for doc in db.query(Document).filter(Document.notebook_id == notebook_id).all()
        }
        lit_ids = {
            lit.id for lit in db.query(Literature).filter(Literature.notebook_id == notebook_id).all()
        }
        all_doc_ids = doc_ids | lit_ids

        for page in pages:
            # 孤儿页面：无来源文档引用
            if not page.source_document_ids:
                issues.append({
                    "type": "orphan",
                    "page_id": page.id,
                    "title": page.title,
                    "description": f"页面 '{page.title}' 没有关联的来源文档",
                })
            else:
                # 检查来源文档是否仍然存在
                for src_id in page.source_document_ids:
                    if src_id not in all_doc_ids:
                        issues.append({
                            "type": "outdated",
                            "page_id": page.id,
                            "title": page.title,
                            "description": f"页面 '{page.title}' 引用的来源文档 {src_id} 已不存在",
                        })

            # 空内容页面
            if not page.content or not page.content.strip():
                issues.append({
                    "type": "empty",
                    "page_id": page.id,
                    "title": page.title,
                    "description": f"页面 '{page.title}' 内容为空",
                })

        # 生成建议
        page_types = {}
        for page in pages:
            page_types.setdefault(page.page_type, 0)
            page_types[page.page_type] += 1

        if not page_types.get("entity"):
            suggestions.append("建议添加实体页（药物名/疾病名/术语定义）以增强知识结构")
        if not page_types.get("comparison"):
            suggestions.append("建议添加对比表页面以方便横向比较")
        if len(pages) < 5:
            suggestions.append("Wiki页面较少，建议对更多文档进行蒸馏以构建知识网络")

        return {
            "total_pages": len(pages),
            "issues": issues,
            "suggestions": suggestions,
        }

    # ---- 内部方法 ----

    def _get_document_text(self, db: Session, document_id: int) -> Optional[str]:
        """获取文档文本内容"""
        # 先尝试 Document 表
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc and doc.file_path:
            try:
                parsed = parse_pdf(doc.file_path)
                return parsed.get("text", "")
            except Exception as e:
                logger.error(f"Failed to parse document {document_id}: {e}")

        # 再尝试 Literature 表
        lit = db.query(Literature).filter(Literature.id == document_id).first()
        if lit:
            if lit.abstract:
                return lit.abstract
            if lit.file_path:
                try:
                    parsed = parse_pdf(lit.file_path)
                    return parsed.get("text", "")
                except Exception as e:
                    logger.error(f"Failed to parse literature {document_id}: {e}")

        return None

    def _upsert_page(
        self,
        db: Session,
        notebook_id: int,
        title: str,
        page_type: str,
        content: str,
        source_document_ids: list[int],
        tags: list[str],
    ) -> Optional[WikiPage]:
        """创建或更新Wiki页面（按标题+类型去重）"""
        slug = self._generate_slug(title)

        existing = (
            db.query(WikiPage)
            .filter(
                WikiPage.notebook_id == notebook_id,
                WikiPage.slug == slug,
                WikiPage.page_type == page_type,
            )
            .first()
        )

        if existing:
            # 更新已有页面：合并来源和标签
            existing_ids = set(existing.source_document_ids or [])
            existing_ids.update(source_document_ids)
            existing.source_document_ids = list(existing_ids)

            existing_tags = set(existing.tags or [])
            existing_tags.update(tags)
            existing.tags = list(existing_tags)

            existing.content = content
            existing.version += 1
            return existing

        page = WikiPage(
            notebook_id=notebook_id,
            title=title,
            slug=slug,
            content=content,
            page_type=page_type,
            source_document_ids=source_document_ids,
            tags=tags,
        )
        db.add(page)
        db.flush()
        return page

    def _generate_slug(self, title: str) -> str:
        """生成URL友好的slug"""
        slug = title.lower().strip()
        slug = re.sub(r"[^\w\s-]", "", slug)
        slug = re.sub(r"[\s_]+", "-", slug)
        slug = slug.strip("-")
        return slug[:200]

    def _build_entity_content(self, entity: dict) -> str:
        """构建实体页Markdown内容"""
        lines = [f"# {entity['name']}", ""]
        if entity.get("type"):
            lines.append(f"**类型**: {entity['type']}", "")
        lines.append(f"**描述**: {entity.get('description', '')}", "")
        return "\n".join(lines)

    def _build_concept_content(self, concept: dict) -> str:
        """构建概念页Markdown内容"""
        lines = [f"# {concept['name']}", ""]
        lines.append(concept.get("description", ""))
        return "\n".join(lines)

    def _build_topic_content(self, topic: dict) -> str:
        """构建主题摘要Markdown内容"""
        lines = [f"# {topic['title']}", ""]
        lines.append(topic.get("summary", ""))
        return "\n".join(lines)

    def _search_wiki(self, db: Session, notebook_id: Optional[int], query: str) -> list[dict]:
        """Wiki层搜索。notebook_id=None 时跨全部 notebook 检索。"""
        search_pattern = f"%{query}%"
        filters = [
            (WikiPage.title.ilike(search_pattern))
            | (WikiPage.content.ilike(search_pattern)),
        ]
        if notebook_id is not None:
            filters.append(WikiPage.notebook_id == notebook_id)
        pages = (
            db.query(WikiPage)
            .filter(*filters)
            .limit(20)
            .all()
        )

        results = []
        for page in pages:
            # 简单相关性评分：标题匹配权重更高
            score = 0.0
            if query.lower() in page.title.lower():
                score += 1.0
            if query.lower() in (page.content or "").lower():
                score += 0.5

            # 提取匹配的片段
            matched_section = None
            if page.content:
                idx = page.content.lower().find(query.lower())
                if idx >= 0:
                    start = max(0, idx - 50)
                    end = min(len(page.content), idx + len(query) + 50)
                    matched_section = page.content[start:end]

            results.append({
                "page": page,
                "relevance_score": score,
                "matched_section": matched_section,
            })

        # 按相关性排序
        results.sort(key=lambda x: x["relevance_score"], reverse=True)
        return results

    def _cross_reference(self, db: Session, notebook_id: int) -> int:
        """跨文档交叉引用：检查不同wiki页面之间的关联"""
        from app.services.llm_service import llm_service

        pages = db.query(WikiPage).filter(WikiPage.notebook_id == notebook_id).all()
        if len(pages) < 2:
            return 0

        # 构建页面摘要
        pages_summary = ""
        for page in pages:
            content_preview = (page.content or "")[:200]
            pages_summary += f"- [ID:{page.id}] {page.title} (类型: {page.page_type}): {content_preview}\n"

        prompt = CROSS_REF_PROMPT.format(pages_summary=pages_summary)
        result = llm_service.extract_json(prompt, temperature=0.1)

        if not result or "relations" not in result:
            return 0

        # 更新关联页面的tags
        updated_count = 0
        for relation in result.get("relations", []):
            pid1 = relation.get("page_id_1")
            pid2 = relation.get("page_id_2")
            shared_tags = relation.get("shared_tags", [])

            if not shared_tags:
                continue

            for pid in [pid1, pid2]:
                page = db.query(WikiPage).filter(WikiPage.id == pid).first()
                if page:
                    existing_tags = set(page.tags or [])
                    new_tags = existing_tags | set(shared_tags)
                    if new_tags != existing_tags:
                        page.tags = list(new_tags)
                        updated_count += 1

        if updated_count > 0:
            db.commit()

        return len(result.get("relations", []))


wiki_service = WikiService()
