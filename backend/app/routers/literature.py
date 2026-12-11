from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.literature import (
    LiteratureResponse,
    LiteratureAnnotationCreate,
    LiteratureAnnotationResponse,
    LiteratureSearchResult,
)
from app.services.literature_service import literature_service
from app.services.notebook_service import notebook_service

router = APIRouter(prefix="/api/notebooks/{notebook_id}/literature", tags=["literature"])


@router.post("", response_model=LiteratureResponse, status_code=201, summary="上传文献")
def upload_literature(
    notebook_id: int,
    file: UploadFile = File(...),
    disease_area: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """上传文献PDF，自动解析提取元数据并生成PICO摘要"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    file_content = file.file.read()
    try:
        literature = literature_service.upload_literature(
            db,
            notebook_id=notebook_id,
            filename=file.filename or "unknown.pdf",
            file_content=file_content,
            disease_area=disease_area,
        )
        return literature
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.get("", response_model=list[LiteratureResponse], summary="文献列表")
def list_literature(
    notebook_id: int,
    disease_area: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """获取笔记本下的文献列表，支持病种筛选和搜索"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    items, _ = literature_service.list_literature(
        db,
        notebook_id=notebook_id,
        disease_area=disease_area,
        search=search,
        page=page,
        page_size=page_size,
    )
    return items


@router.get("/search", response_model=list[LiteratureSearchResult], summary="跨文献检索")
def search_literature(
    notebook_id: int,
    query: str = Query(..., min_length=1),
    top_k: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """跨文献语义检索（全文+语义混合搜索）"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    results = literature_service.search_literature(
        db, notebook_id=notebook_id, query=query, top_k=top_k
    )
    return results


@router.get(
    "/{literature_id}", response_model=LiteratureResponse, summary="文献详情"
)
def get_literature(
    notebook_id: int,
    literature_id: int,
    db: Session = Depends(get_db),
):
    """获取文献详情"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    literature = literature_service.get_literature(db, literature_id)
    if not literature or literature.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Literature not found")
    return literature


@router.get("/{literature_id}/file", summary="文献原文")
def get_literature_file(notebook_id: int, literature_id: int, db: Session = Depends(get_db)):
    literature = get_literature(notebook_id, literature_id, db)
    if not literature.file_path or not Path(literature.file_path).is_file():
        raise HTTPException(status_code=404, detail="Literature file not found")
    return FileResponse(literature.file_path, media_type="application/pdf")


@router.delete(
    "/{literature_id}", status_code=204, summary="删除文献"
)
def delete_literature(
    notebook_id: int,
    literature_id: int,
    db: Session = Depends(get_db),
):
    """删除文献，同时清理ES索引和物理文件"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    literature = literature_service.get_literature(db, literature_id)
    if not literature or literature.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Literature not found")

    literature_service.delete_literature(db, literature_id)


@router.post(
    "/{literature_id}/pico",
    response_model=LiteratureResponse,
    summary="生成PICO摘要",
)
def generate_pico(
    notebook_id: int,
    literature_id: int,
    db: Session = Depends(get_db),
):
    """(重新)生成文献的PICO结构化摘要"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    literature = literature_service.get_literature(db, literature_id)
    if not literature or literature.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Literature not found")

    result = literature_service.generate_pico(db, literature_id)
    if not result:
        raise HTTPException(status_code=500, detail="PICO generation failed")
    return result


@router.post(
    "/{literature_id}/annotations",
    response_model=LiteratureAnnotationResponse,
    status_code=201,
    summary="添加标注",
)
def add_annotation(
    notebook_id: int,
    literature_id: int,
    data: LiteratureAnnotationCreate,
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """在PDF中添加划线标注或笔记"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    literature = literature_service.get_literature(db, literature_id)
    if not literature or literature.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Literature not found")

    annotation = literature_service.add_annotation(
        db, literature_id=literature_id, user_id=user_id, data=data.model_dump()
    )
    return annotation


@router.get(
    "/{literature_id}/annotations",
    response_model=list[LiteratureAnnotationResponse],
    summary="标注列表",
)
def list_annotations(
    notebook_id: int,
    literature_id: int,
    db: Session = Depends(get_db),
):
    """获取文献的所有标注"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    literature = literature_service.get_literature(db, literature_id)
    if not literature or literature.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Literature not found")

    return literature_service.list_annotations(db, literature_id)


@router.delete(
    "/{literature_id}/annotations/{annotation_id}",
    status_code=204,
    summary="删除标注",
)
def delete_annotation(
    notebook_id: int,
    literature_id: int,
    annotation_id: int,
    db: Session = Depends(get_db),
):
    """删除指定标注"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    literature = literature_service.get_literature(db, literature_id)
    if not literature or literature.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Literature not found")

    success = literature_service.delete_annotation(db, annotation_id)
    if not success:
        raise HTTPException(status_code=404, detail="Annotation not found")
