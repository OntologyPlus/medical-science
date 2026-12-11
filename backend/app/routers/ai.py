import os
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.ai import (
    SummaryResponse,
    TimelineResponse,
    AudioOverviewResponse,
    KeyFindingsResponse,
    TimelineEvent,
)
from app.services.notebook_service import notebook_service
from app.services.document_service import DocumentService
from app.services.summary_service import summary_service
from app.services.timeline_service import timeline_service
from app.services.tts_service import tts_service

router = APIRouter(prefix="/api/notebooks/{notebook_id}/ai", tags=["ai"])

logger = logging.getLogger(__name__)
_document_service = DocumentService()


@router.post(
    "/summary",
    response_model=SummaryResponse,
    summary="生成笔记本摘要",
)
def generate_notebook_summary(
    notebook_id: int,
    db: Session = Depends(get_db),
):
    """为整个笔记本生成综合摘要"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    summary = summary_service.generate_notebook_summary(db, notebook_id)
    if not summary:
        raise HTTPException(
            status_code=400,
            detail="Failed to generate summary (no documents or LLM error)",
        )

    return SummaryResponse(summary=summary)


@router.post(
    "/documents/{doc_id}/summary",
    response_model=SummaryResponse,
    summary="生成文档摘要",
)
def generate_document_summary(
    notebook_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
):
    """为单个文档生成摘要"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    document = _document_service.get_document(db, doc_id)
    if not document or document.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Document not found")

    summary = summary_service.generate_document_summary(db, doc_id)
    if not summary:
        raise HTTPException(
            status_code=400,
            detail="Failed to generate summary (no text content or LLM error)",
        )

    return SummaryResponse(summary=summary)


@router.post(
    "/timeline",
    response_model=TimelineResponse,
    summary="生成时间线",
)
def generate_timeline(
    notebook_id: int,
    db: Session = Depends(get_db),
):
    """从笔记本所有文档中提取并合并时间线事件"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    events = timeline_service.extract_timeline_from_notebook(db, notebook_id)
    timeline_events = [
        TimelineEvent(
            date=e.get("date", ""),
            title=e.get("event", ""),
            description=e.get("context", ""),
            event_type="milestone",
        )
        for e in events
    ]
    return TimelineResponse(events=timeline_events)


@router.post(
    "/audio",
    response_model=AudioOverviewResponse,
    status_code=201,
    summary="生成音频概览",
)
def generate_audio_overview(
    notebook_id: int,
    db: Session = Depends(get_db),
):
    """基于笔记本摘要生成语音概览"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    # 获取笔记本摘要作为音频输入
    summary = summary_service.generate_notebook_summary(db, notebook_id)
    if not summary:
        summary = f"笔记本「{notebook.name}」暂无可生成摘要的内容。"

    try:
        # 生成音频文件
        audio_dir = os.path.abspath("./audio_overviews")
        os.makedirs(audio_dir, exist_ok=True)
        filename = f"audio_{notebook_id}_{uuid.uuid4().hex[:8]}.mp3"
        output_path = os.path.join(audio_dir, filename)

        tts_service.synthesize_to_file(summary, output_path)

        # 计算音频时长（粗略估算：中文约 4 字/秒）
        duration = max(1, len(summary) // 4)

        return AudioOverviewResponse(
            id=uuid.uuid4().int & 0xFFFFFFFF,
            title=f"{notebook.name} - 音频概览",
            audio_url=f"/audio_overviews/{filename}",
            duration_seconds=duration,
            created_at=__import__("datetime").datetime.now().isoformat(),
        )
    except Exception as e:
        logger.error(f"Audio generation failed for notebook {notebook_id}: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to generate audio: {str(e)}"
        )


@router.get(
    "/audio",
    response_model=list[AudioOverviewResponse],
    summary="列出音频历史",
)
def list_audio_history(
    notebook_id: int,
    db: Session = Depends(get_db),
):
    """获取笔记本的音频概览历史列表"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    audio_dir = os.path.abspath("./audio_overviews")
    if not os.path.exists(audio_dir):
        return []

    files = [
        f for f in os.listdir(audio_dir)
        if f.startswith(f"audio_{notebook_id}_") and f.endswith(".mp3")
    ]
    files.sort(key=lambda f: os.path.getmtime(os.path.join(audio_dir, f)), reverse=True)

    return [
        AudioOverviewResponse(
            id=i + 1,
            title=f"{notebook.name} - 音频概览 {i + 1}",
            audio_url=f"/audio_overviews/{filename}",
            duration_seconds=None,
            created_at=str(__import__("datetime").datetime.fromtimestamp(
                os.path.getmtime(os.path.join(audio_dir, filename))
            )),
        )
        for i, filename in enumerate(files)
    ]


@router.post(
    "/key-findings",
    response_model=KeyFindingsResponse,
    summary="生成关键发现",
)
def generate_key_findings(
    notebook_id: int,
    db: Session = Depends(get_db),
):
    """基于笔记本内容生成关键发现列表"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    # 获取所有文档摘要
    documents, _ = _document_service.list_documents(db, notebook_id=notebook_id, page_size=50)
    if not documents:
        return KeyFindingsResponse(findings=[])

    # 构建摘要上下文
    doc_summaries = []
    for doc in documents:
        if doc.summary:
            doc_summaries.append(f"- {doc.filename}: {doc.summary}")
        else:
            doc_summaries.append(f"- {doc.filename}: (暂无摘要)")

    context = "\n".join(doc_summaries)

    prompt = (
        f"以下是医疗知识库笔记本「{notebook.name}」中的文档摘要。\n"
        "请从中提取 3-5 条关键发现，以简明扼要的要点形式返回。\n"
        "直接返回 JSON 数组，格式为字符串数组，不要其他文字。\n\n"
        f"文档摘要：\n{context}"
    )

    try:
        from app.services.llm_service import llm_service

        result = llm_service.extract_json(prompt)
        findings = []
        if result and isinstance(result, list):
            findings = [str(item) for item in result if item]
        elif isinstance(result, str):
            findings = [result]

        if not findings:
            # 如果 JSON 解析失败，使用普通 chat 获取
            response = llm_service.chat(
                messages=[{"role": "user", "content": prompt}],
                system_prompt="你是一个医疗分析助手。",
                temperature=0.3,
            )
            # 按行分割作为发现
            findings = [line.strip("-• *").strip() for line in response.strip().split("\n") if line.strip()]

        return KeyFindingsResponse(findings=findings)
    except Exception as e:
        logger.error(f"Key findings generation failed: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to generate key findings: {str(e)}"
        )
