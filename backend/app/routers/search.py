import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.rag_service import rag_service
from app.services.wiki_service import wiki_service
from app.services.literature_service import literature_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("/global", summary="全局语义检索")
def global_search(
    query: str = Query(..., min_length=1, max_length=500, description="搜索关键词"),
    modules: Optional[str] = Query(None, description="限定模块，逗号分隔: knowledge,monitoring,writing,competitor,literature"),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """跨模块全局语义检索，搜索知识库、文献、Wiki 等内容"""
    module_list = [m.strip() for m in modules.split(",")] if modules else None

    results = []

    # 1. 知识库文档语义检索（通过 RAG service）
    if not module_list or "knowledge" in module_list:
        try:
            rag_results = rag_service.search(query, notebook_id=None, top_k=limit)
            for r in rag_results:
                results.append({
                    "module": "knowledge",
                    "type": "document_chunk",
                    "title": r.get("filename", ""),
                    "content": r.get("content", "")[:500],
                    "score": r.get("rrf_score", r.get("score", 0)),
                    "source": f"文档: {r.get('filename', '')}",
                    "metadata": {
                        "notebook_id": r.get("notebook_id"),
                        "category": r.get("doc_category"),
                        "document_id": r.get("document_id"),
                        "page": r.get("page_number"),
                    },
                })
        except Exception as e:
            logger.warning(f"Knowledge search failed: {e}")

    # 2. Wiki 页面搜索
    if not module_list or "wiki" in module_list:
        try:
            wiki_search = wiki_service.search_knowledge(db, None, query)
            wiki_results = wiki_search.get("results") or wiki_search.get("wiki_results") or []
            for w in wiki_results:
                page = w["page"]
                results.append({
                    "module": "wiki",
                    "type": "wiki_page",
                    "title": page.title,
                    "content": w.get("matched_section") or (page.content or "")[:500],
                    "score": w["relevance_score"],
                    "source": f"Wiki: {page.title}",
                    "metadata": {"page_id": page.id, "notebook_id": page.notebook_id},
                })
        except Exception as e:
            logger.warning(f"Wiki search failed: {e}")

    # 3. 文献搜索
    if not module_list or "literature" in module_list:
        try:
            lit_results = literature_service.search_literature(db, None, query, top_k=limit)
            for item in lit_results:
                lit = item["literature"]
                results.append({
                    "module": "literature",
                    "type": "literature",
                    "title": lit.title or "",
                    "content": item.get("matched_text", "")[:500],
                    "score": item.get("relevance_score", 0),
                    "source": f"文献: {lit.title}",
                    "metadata": {
                        "literature_id": lit.id,
                        "notebook_id": lit.notebook_id,
                        "authors": lit.authors,
                        "journal": lit.journal,
                        "year": lit.publication_year,
                    },
                })
        except Exception as e:
            logger.warning(f"Literature search failed: {e}")

    # 按分数排序
    results.sort(key=lambda x: x["score"], reverse=True)

    return {
        "query": query,
        "total": len(results),
        "results": results[:limit],
    }


@router.get("/suggest", summary="搜索建议")
def search_suggest(
    query: str = Query(..., min_length=1, max_length=100),
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    """搜索建议（基于 Wiki 和文献标题的快速匹配）"""
    suggestions = []

    # Wiki 标题匹配
    try:
        wiki_search = wiki_service.search_knowledge(db, None, query)
        wiki_results = wiki_search.get("results") or wiki_search.get("wiki_results") or []
        for w in wiki_results[:limit]:
            suggestions.append({"type": "wiki", "text": w["page"].title, "module": "wiki"})
    except Exception:
        logger.warning("search suggest: wiki lookup failed", exc_info=True)

    # 文献标题匹配
    try:
        lit_results = literature_service.search_literature(db, None, query, top_k=limit)
        for item in lit_results[:limit]:
            lit = item["literature"]
            suggestions.append({
                "type": "literature",
                "text": lit.title or "",
                "module": "literature",
            })
    except Exception:
        logger.warning("search suggest: literature lookup failed", exc_info=True)

    return {"query": query, "suggestions": suggestions[:limit]}
