"""
PDF 标注引擎
实现需求文档 2.4: 医学文献库精读功能
- PDF 标注存储（highlight/underline/note + 坐标 + 页码）
- 用户标注列表
- 标注笔记检索
"""

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from app.models.literature import LiteratureAnnotation


def create_annotation(
    db: Session,
    user_id: int,
    literature_id: int,
    annotation_type: str,
    page_number: int,
    x: float = 0.0,
    y: float = 0.0,
    width: float = 0.0,
    height: float = 0.0,
    content: Optional[str] = None,
    note: Optional[str] = None,
    color: Optional[str] = None,
) -> dict:
    annotation = LiteratureAnnotation(
        literature_id=literature_id,
        user_id=user_id,
        page_number=page_number,
        highlighted_text=content,
        note=note,
        color=color or _default_color(annotation_type),
    )
    db.add(annotation)
    db.commit()
    db.refresh(annotation)
    return {
        "id": annotation.id,
        "user_id": annotation.user_id,
        "literature_id": annotation.literature_id,
        "annotation_type": annotation_type,
        "page_number": annotation.page_number,
        "x": x,
        "y": y,
        "width": width,
        "height": height,
        "content": annotation.highlighted_text,
        "note": annotation.note,
        "color": annotation.color,
        "created_at": annotation.created_at,
    }


def get_annotations(
    db: Session,
    literature_id: int,
    user_id: Optional[int] = None,
    page_number: Optional[int] = None,
    annotation_type: Optional[str] = None,
) -> list[dict]:
    query = db.query(LiteratureAnnotation).filter(
        LiteratureAnnotation.literature_id == literature_id,
    )
    if user_id:
        query = query.filter(LiteratureAnnotation.user_id == user_id)
    if page_number is not None:
        query = query.filter(LiteratureAnnotation.page_number == page_number)

    query = query.order_by(LiteratureAnnotation.page_number, LiteratureAnnotation.created_at)
    annotations = query.all()
    return [
        {
            "id": a.id,
            "user_id": a.user_id,
            "literature_id": a.literature_id,
            "annotation_type": "highlight",
            "page_number": a.page_number,
            "content": a.highlighted_text,
            "note": a.note,
            "color": a.color,
            "created_at": a.created_at,
        }
        for a in annotations
    ]


def search_annotations(
    db: Session,
    user_id: int,
    query_text: str,
    literature_id: Optional[int] = None,
) -> list[dict]:
    search_pattern = f"%{query_text}%"
    query = db.query(LiteratureAnnotation).filter(
        LiteratureAnnotation.user_id == user_id,
        or_(
            LiteratureAnnotation.highlighted_text.ilike(search_pattern),
            LiteratureAnnotation.note.ilike(search_pattern),
        ),
    )
    if literature_id:
        query = query.filter(LiteratureAnnotation.literature_id == literature_id)

    query = query.order_by(LiteratureAnnotation.created_at.desc())
    annotations = query.all()
    return [
        {
            "id": a.id,
            "user_id": a.user_id,
            "literature_id": a.literature_id,
            "page_number": a.page_number,
            "content": a.highlighted_text,
            "note": a.note,
            "color": a.color,
            "created_at": a.created_at,
        }
        for a in annotations
    ]


def _default_color(annotation_type: str) -> str:
    color_map = {
        "highlight": "yellow",
        "underline": "blue",
        "note": "green",
        "strikethrough": "red",
    }
    return color_map.get(annotation_type, "yellow")
