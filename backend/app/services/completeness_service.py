import logging
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.document import Document
from app.models.notebook import Notebook
from app.services.document_service import DocumentService
from app.services.llm_service import llm_service
from app.elasticsearch_client import es_client
from app.config import settings

logger = logging.getLogger(__name__)

# 文档类别的完整性检查要求
CATEGORY_REQUIREMENTS = {
    "方案": {"min_docs": 1, "required_fields": ["doc_category", "summary"]},
    "IB": {"min_docs": 1, "required_fields": ["doc_category", "summary", "page_count"]},
    "CSR": {"min_docs": 1, "required_fields": ["doc_category", "summary"]},
    "文献": {"min_docs": 0, "required_fields": ["doc_category"]},
    "竞品": {"min_docs": 0, "required_fields": ["doc_category"]},
}


class CompletenessService:
    """文档完整性检查服务"""

    def __init__(self):
        self.document_service = DocumentService()

    def check_document_completeness(
        self,
        db: Session,
        document_id: int,
    ) -> dict:
        """
        检查单个文档的完整性

        Returns:
            {
                "document_id": int,
                "filename": str,
                "score": float,  # 0-100
                "checks": list[dict],
                "suggestions": list[str]
            }
        """
        document = self.document_service.get_document(db, document_id)
        if not document:
            return {"error": "Document not found"}

        checks = []
        suggestions = []
        passed = 0
        total = 0

        # 检查 1: 文件类型是否已解析
        total += 1
        if document.file_type and document.page_count > 0:
            checks.append({"name": "文件解析", "status": "passed"})
            passed += 1
        else:
            checks.append({"name": "文件解析", "status": "failed"})
            suggestions.append("文档未成功解析，请重新上传或检查文件格式")

        # 检查 2: 文档分类
        total += 1
        if document.doc_category:
            checks.append({"name": "文档分类", "status": "passed"})
            passed += 1
        else:
            checks.append({"name": "文档分类", "status": "warning"})
            suggestions.append("建议为文档指定类别（方案/IB/CSR/文献/竞品）")

        # 检查 3: 摘要
        total += 1
        if document.summary:
            checks.append({"name": "文档摘要", "status": "passed"})
            passed += 1
        else:
            checks.append({"name": "文档摘要", "status": "warning"})
            suggestions.append("建议生成文档摘要以提高可读性")

        # 检查 4: ES 索引
        total += 1
        chunk_count = self._count_chunks_in_es(document_id)
        if chunk_count > 0:
            checks.append({"name": "ES索引", "status": "passed", "detail": f"{chunk_count} chunks"})
            passed += 1
        else:
            checks.append({"name": "ES索引", "status": "failed"})
            suggestions.append("文档内容未索引到搜索引擎，RAG 功能将不可用")

        # 检查 5: 文本内容长度
        total += 1
        text = self.document_service.get_document_text(db, document_id)
        if text and len(text.strip()) > 100:
            checks.append({"name": "内容长度", "status": "passed", "detail": f"{len(text)} chars"})
            passed += 1
        else:
            checks.append({"name": "内容长度", "status": "warning"})
            suggestions.append("文档内容过短，可能影响检索效果")

        score = (passed / total) * 100 if total > 0 else 0

        return {
            "document_id": document_id,
            "filename": document.filename,
            "score": round(score, 1),
            "checks": checks,
            "suggestions": suggestions,
        }

    def check_notebook_completeness(
        self,
        db: Session,
        notebook_id: int,
    ) -> dict:
        """
        检查笔记本整体完整性

        Returns:
            {
                "notebook_id": int,
                "name": str,
                "overall_score": float,
                "document_count": int,
                "document_scores": list[dict],
                "category_coverage": dict,
                "suggestions": list[str]
            }
        """
        notebook = db.query(Notebook).filter(Notebook.id == notebook_id).first()
        if not notebook:
            return {"error": "Notebook not found"}

        documents, _ = self.document_service.list_documents(
            db, notebook_id=notebook_id, page_size=500
        )

        # 检查每个文档
        document_scores = []
        for doc in documents:
            result = self.check_document_completeness(db, doc.id)
            document_scores.append({
                "document_id": doc.id,
                "filename": doc.filename,
                "score": result.get("score", 0),
            })

        # 类别覆盖分析
        category_coverage = self._analyze_category_coverage(documents)

        # 整体评分
        if document_scores:
            overall_score = sum(d["score"] for d in document_scores) / len(document_scores)
        else:
            overall_score = 0

        # 生成建议
        suggestions = self._generate_notebook_suggestions(
            documents, category_coverage, overall_score
        )

        return {
            "notebook_id": notebook_id,
            "name": notebook.name,
            "overall_score": round(overall_score, 1),
            "document_count": len(documents),
            "document_scores": document_scores,
            "category_coverage": category_coverage,
            "suggestions": suggestions,
        }

    def check_completeness_by_category(
        self,
        db: Session,
        notebook_id: int,
        category: str,
    ) -> dict:
        """检查特定类别文档的完整性"""
        documents, _ = self.document_service.list_documents(
            db, notebook_id=notebook_id, doc_category=category, page_size=500
        )

        requirements = CATEGORY_REQUIREMENTS.get(category, {})
        min_docs = requirements.get("min_docs", 0)

        score = 100.0 if min_docs == 0 else min(len(documents), min_docs) / min_docs * 100

        return {
            "category": category,
            "document_count": len(documents),
            "min_required": min_docs,
            "score": round(score, 1),
            "meets_requirements": len(documents) >= min_docs,
            "documents": [
                {"id": d.id, "filename": d.filename, "summary": bool(d.summary)}
                for d in documents
            ],
        }

    def _count_chunks_in_es(self, document_id: int) -> int:
        """统计文档在 ES 中的 chunk 数量"""
        try:
            response = es_client.client.count(
                index=settings.es_index_name,
                body={"query": {"term": {"document_id": document_id}}},
            )
            return response.get("count", 0)
        except Exception as e:
            logger.error(f"Failed to count ES chunks for document {document_id}: {e}")
            return 0

    def _analyze_category_coverage(self, documents: list[Document]) -> dict:
        """分析笔记本的文档类别覆盖情况"""
        category_counts = {}
        for doc in documents:
            cat = doc.doc_category or "未分类"
            if cat not in category_counts:
                category_counts[cat] = {"count": 0, "with_summary": 0, "indexed": 0}
            category_counts[cat]["count"] += 1
            if doc.summary:
                category_counts[cat]["with_summary"] += 1

        # 添加缺失类别
        for cat in CATEGORY_REQUIREMENTS:
            if cat not in category_counts:
                category_counts[cat] = {"count": 0, "with_summary": 0, "indexed": 0}

        return category_counts

    def _generate_notebook_suggestions(
        self,
        documents: list[Document],
        category_coverage: dict,
        overall_score: float,
    ) -> list[str]:
        """生成笔记本级别的改进建议"""
        suggestions = []

        if not documents:
            suggestions.append("笔记本中暂无文档，请上传相关文档")
            return suggestions

        # 检查摘要覆盖率
        docs_without_summary = sum(1 for d in documents if not d.summary)
        if docs_without_summary > len(documents) * 0.5:
            suggestions.append(
                f"有 {docs_without_summary}/{len(documents)} 个文档缺少摘要，建议批量生成"
            )

        # 检查类别覆盖
        empty_categories = [
            cat for cat, info in category_coverage.items()
            if info["count"] == 0 and cat in CATEGORY_REQUIREMENTS
            and CATEGORY_REQUIREMENTS[cat].get("min_docs", 0) > 0
        ]
        if empty_categories:
            suggestions.append(f"缺少以下类别的文档: {', '.join(empty_categories)}")

        # 检查未分类文档
        uncategorized = sum(1 for d in documents if not d.doc_category)
        if uncategorized > 0:
            suggestions.append(f"有 {uncategorized} 个文档未指定类别")

        # 整体评分低
        if overall_score < 60:
            suggestions.append("文档完整性评分较低，请根据具体检查结果进行改进")

        return suggestions


completeness_service = CompletenessService()
