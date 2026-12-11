from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.schemas.wiki import (
    WikiPageCreate,
    WikiPageUpdate,
    WikiPageResponse,
    WikiSearchResult,
    WikiLintResult,
)
from app.services.wiki_service import wiki_service
from app.services.notebook_service import notebook_service

router = APIRouter(prefix="/api/notebooks/{notebook_id}/wiki", tags=["wiki"])


class DistillRequest(BaseModel):
    document_id: Optional[int] = None


@router.post("/distill", summary="触发Wiki蒸馏")
def distill_wiki(
    notebook_id: int,
    req: Optional[DistillRequest] = None,
    db: Session = Depends(get_db),
):
    """触发蒸馏：指定document_id则只蒸馏该文档，否则蒸馏整个笔记本"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    if req and req.document_id:
        pages = wiki_service.distill_document(db, notebook_id, req.document_id)
        return {
            "source": "document",
            "document_id": req.document_id,
            "pages_created": len(pages),
            "pages": [WikiPageResponse.model_validate(p) for p in pages],
        }
    else:
        result = wiki_service.distill_notebook(db, notebook_id)
        return result


@router.get("", response_model=list[WikiPageResponse], summary="Wiki页面列表")
def list_wiki_pages(
    notebook_id: int,
    page_type: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """获取笔记本下的Wiki页面列表，支持类型筛选和搜索"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    items, _ = wiki_service.list_pages(
        db,
        notebook_id=notebook_id,
        page_type=page_type,
        search=search,
        page=page,
        page_size=page_size,
    )
    return items


@router.get("/search", summary="Wiki智能检索（双轨）")
def search_wiki(
    notebook_id: int,
    query: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
):
    """智能知识检索：先查Wiki层，不足则降级到RAG"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    result = wiki_service.search_knowledge(db, notebook_id, query)

    # 序列化wiki结果中的page对象
    if "results" in result:
        serialized = []
        for item in result["results"]:
            serialized.append({
                "page": WikiPageResponse.model_validate(item["page"]),
                "relevance_score": item["relevance_score"],
                "matched_section": item.get("matched_section"),
            })
        result["results"] = serialized

    if "wiki_results" in result:
        serialized = []
        for item in result["wiki_results"]:
            serialized.append({
                "page": WikiPageResponse.model_validate(item["page"]),
                "relevance_score": item["relevance_score"],
                "matched_section": item.get("matched_section"),
            })
        result["wiki_results"] = serialized

    return result


@router.get("/{page_id}", response_model=WikiPageResponse, summary="Wiki页面详情")
def get_wiki_page(
    notebook_id: int,
    page_id: int,
    db: Session = Depends(get_db),
):
    """获取Wiki页面详情"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    page = wiki_service.get_page(db, page_id)
    if not page or page.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Wiki page not found")
    return page


@router.put("/{page_id}", response_model=WikiPageResponse, summary="更新Wiki页面")
def update_wiki_page(
    notebook_id: int,
    page_id: int,
    data: WikiPageUpdate,
    db: Session = Depends(get_db),
):
    """更新Wiki页面（版本自动+1）"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    page = wiki_service.get_page(db, page_id)
    if not page or page.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Wiki page not found")

    updated = wiki_service.update_page(db, page_id, data.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=500, detail="Update failed")
    return updated


@router.delete("/{page_id}", status_code=204, summary="删除Wiki页面")
def delete_wiki_page(
    notebook_id: int,
    page_id: int,
    db: Session = Depends(get_db),
):
    """删除Wiki页面"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    page = wiki_service.get_page(db, page_id)
    if not page or page.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Wiki page not found")

    wiki_service.delete_page(db, page_id)


@router.post("/lint", response_model=WikiLintResult, summary="Wiki质量检查")
def lint_wiki(
    notebook_id: int,
    db: Session = Depends(get_db),
):
    """Wiki质量检查：孤儿页面、过时页面、空内容页面"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    return wiki_service.lint_wiki(db, notebook_id)
