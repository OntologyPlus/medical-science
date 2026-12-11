import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.audio import AudioGenerateRequest, AudioResponse
from app.services.audio_service import audio_service
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/audio", tags=["audio"])


@router.post("/generate", response_model=AudioResponse, status_code=201, summary="生成音频概览")
def generate_audio(
    data: AudioGenerateRequest,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """生成文档或笔记本的音频概览（语音摘要）"""
    user_id = user.id

    if data.document_id:
        result = audio_service.generate_audio_summary(
            db,
            notebook_id=data.notebook_id,
            document_id=data.document_id,
            voice=data.voice,
        )
    else:
        result = audio_service.generate_notebook_audio(
            db,
            notebook_id=data.notebook_id,
            voice=data.voice,
        )

    if not result:
        raise HTTPException(status_code=500, detail="Audio generation failed")

    return AudioResponse(
        audio_url=result["audio_path"],
        duration=result["duration"],
        text_summary=result["text_summary"],
        created_at=result["created_at"],
    )


@router.get("/{audio_id}", response_model=AudioResponse, summary="获取音频信息")
def get_audio(
    audio_id: str,
    db: Session = Depends(get_db),
):
    """获取音频文件信息"""
    audio_path = audio_service.get_audio_file(audio_id)
    if audio_path is None:
        raise HTTPException(status_code=404, detail="Audio file not found")

    return AudioResponse(
        audio_url=audio_id,
        duration="",
        text_summary="",
        created_at="",
    )


@router.get("/stream/{audio_id}", summary="流式播放音频")
def stream_audio(
    audio_id: str,
    db: Session = Depends(get_db),
):
    """流式传输音频文件"""
    audio_data = audio_service.get_audio_file(audio_id)
    if audio_data is None:
        raise HTTPException(status_code=404, detail="Audio file not found")

    return StreamingResponse(
        iter([audio_data]),
        media_type="audio/mpeg",
        headers={"Content-Disposition": f"inline; filename={os.path.basename(audio_id)}"},
    )
