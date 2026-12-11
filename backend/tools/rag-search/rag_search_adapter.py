import os
import sys
import json
import logging
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)


def rag_search(
    query: str,
    num_results: int = 5,
    score_threshold: float = 0.7,
    filters: Optional[dict] = None,
    notebook_id: Optional[int] = None,
) -> dict:
    """
    Perform Retrieval-Augmented Generation (RAG) search over knowledge bases.

    Args:
        query: Search query string or question
        num_results: Number of results to return (default: 5)
        score_threshold: Minimum relevance score threshold (default: 0.7)
        filters: Optional filters (date_from, date_to, doc_type, source)
        notebook_id: Notebook ID to search within (required for backend RAG service)

    Returns:
        Dictionary with results, synthesized answer, and search report
    """
    if not query.strip():
        raise ValueError("Query string is required")

    if notebook_id is None:
        raise ValueError("notebook_id is required for RAG search")

    start_time = datetime.now()

    try:
        rag_result = rag_service.query(
            query=query,
            notebook_id=notebook_id,
            top_k=num_results,
        )
    except Exception as e:
        logger.error(f"RAG search failed for query='{query}': {e}")
        raise RuntimeError(f"RAG search failed: {e}") from e

    answer = rag_result.get("answer", "")
    sources = rag_result.get("sources", [])

    filtered_results = []
    for source in sources:
        score = source.get("score", 1.0)
        if score >= score_threshold:
            entry = {
                "score": score,
                "title": source.get("document_name", "Unknown"),
                "type": _infer_doc_type(source.get("document_name", "")),
                "date": source.get("page_number", ""),
                "excerpt": source.get("content", "")[:300],
                "source": source.get("document_name", ""),
                "chunk_id": source.get("chunk_id"),
            }
            if filters:
                if filters.get("doc_type") and entry["type"] != filters["doc_type"]:
                    continue
            filtered_results.append(entry)

    search_time = (datetime.now() - start_time).total_seconds()

    results_output = filtered_results[:num_results]

    report = {
        "query": query,
        "search_date": datetime.now().isoformat(),
        "total_results_returned": len(results_output),
        "score_threshold": score_threshold,
        "filters_applied": filters or {},
        "search_time": f"{search_time:.2f}s",
        "top_results": [
            {
                "rank": i + 1,
                "score": r.get("score", 0),
                "document": r.get("title", ""),
                "type": r.get("type", ""),
            }
            for i, r in enumerate(results_output[:10])
        ],
    }

    return {
        "results": results_output,
        "synthesis": answer,
        "search_report": json.dumps(report, indent=2, ensure_ascii=False, default=str),
    }


def _infer_doc_type(doc_name: str) -> str:
    doc_lower = doc_name.lower()
    if any(kw in doc_lower for kw in ["protocol", "方案"]):
        return "protocol"
    if any(kw in doc_lower for kw in ["csr", "clinical study report", "报告"]):
        return "csr"
    if any(kw in doc_lower for kw in ["guidance", "指南", "指导原则"]):
        return "guidance"
    if any(kw in doc_lower for kw in ["literature", "文献", "paper"]):
        return "literature"
    return "other"


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="RAG search over knowledge base")
    parser.add_argument("query", help="Search query string")
    parser.add_argument("--num-results", type=int, default=5, help="Number of results")
    parser.add_argument("--score-threshold", type=float, default=0.7, help="Score threshold")
    parser.add_argument("--notebook-id", type=int, required=True, help="Notebook ID")
    parser.add_argument("--doc-type", help="Document type filter")
    args = parser.parse_args()

    filters = {}
    if args.doc_type:
        filters["doc_type"] = args.doc_type

    result = rag_search(
        query=args.query,
        num_results=args.num_results,
        score_threshold=args.score_threshold,
        filters=filters if filters else None,
        notebook_id=args.notebook_id,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
