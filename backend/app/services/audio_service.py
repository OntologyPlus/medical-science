import os
import logging
from typing import Optional
from datetime import datetime
from sqlalchemy.orm import Session

from app.config import settings
from app.services.summary_service import summary_service
from app.services.llm_service import llm_service
from app.services.tts_service import tts_service
from app.services.document_service import document_service
from app.services.notebook_service import notebook_service

logger = logging.getLogger(__name__)

AUDIO_DIR = os.path.join(settings.upload_dir, "audio")


class AudioService:
    """音频概览服务：使用 LLM 总结文档，再使用 TTS 合成音频"""

    def _ensure_audio_dir(self) -> None:
        """确保音频存储目录存在"""
        os.makedirs(AUDIO_DIR, exist_ok=True)

    def generate_audio_summary(
        self,
        db: Session,
        notebook_id: int,
        document_id: int,
        voice: Optional[str] = None,
    ) -> Optional[dict]:
        """
        为单个文档生成语音摘要

        Returns:
            {"audio_path": str, "duration": str, "text_summary": str, "created_at": str}
        """
        notebook = notebook_service.get_notebook(db, notebook_id)
        if not notebook:
            logger.warning(f"Notebook not found: id={notebook_id}")
            return None

        document = document_service.get_document(db, document_id)
        if not document or document.notebook_id != notebook_id:
            logger.warning(f"Document not found: id={document_id}")
            return None

        # 1. 使用 LLM 生成摘要
        text = document_service.get_document_text(db, document_id)
        if not text:
            text = document.summary or ""
        if not text:
            logger.warning(f"Document has no text content: id={document_id}")
            return None

        summary = summary_service.generate_document_summary(db, document_id)
        if not summary:
            summary = text[:2000]

        # 2. TTS 合成音频
        self._ensure_audio_dir()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"doc_{document_id}_{timestamp}.mp3"
        audio_path = os.path.join(AUDIO_DIR, filename)

        try:
            tts_service.synthesize_to_file(
                text=summary,
                output_path=audio_path,
                voice=voice,
            )

            result = {
                "audio_path": audio_path,
                "duration": self._estimate_duration(summary),
                "text_summary": summary,
                "created_at": datetime.now().isoformat(),
            }
            logger.info(f"Audio summary generated: {audio_path}")
            return result
        except Exception as e:
            logger.error(f"Audio summary generation failed: {e}")
            return None

    def generate_notebook_audio(
        self,
        db: Session,
        notebook_id: int,
        voice: Optional[str] = None,
    ) -> Optional[dict]:
        """
        为整个笔记本生成语音摘要

        Returns:
            {"audio_path": str, "duration": str, "text_summary": str, "created_at": str}
        """
        notebook = notebook_service.get_notebook(db, notebook_id)
        if not notebook:
            logger.warning(f"Notebook not found: id={notebook_id}")
            return None

        # 1. 生成笔记本综合摘要
        summary = summary_service.generate_notebook_summary(db, notebook_id)
        if not summary:
            documents, _ = document_service.list_documents(
                db, notebook_id=notebook_id, page_size=50
            )
            if not documents:
                logger.warning(f"No documents in notebook: id={notebook_id}")
                return None
            parts = [doc.summary or doc.filename for doc in documents]
            summary = "\n\n".join(parts)

        # 2. TTS 合成音频
        self._ensure_audio_dir()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"notebook_{notebook_id}_{timestamp}.mp3"
        audio_path = os.path.join(AUDIO_DIR, filename)

        try:
            if len(summary) > 3000:
                audio_bytes = tts_service.synthesize_long_text(
                    text=summary, voice=voice
                )
                with open(audio_path, "wb") as f:
                    f.write(audio_bytes)
            else:
                tts_service.synthesize_to_file(
                    text=summary,
                    output_path=audio_path,
                    voice=voice,
                )

            result = {
                "audio_path": audio_path,
                "duration": self._estimate_duration(summary),
                "text_summary": summary,
                "created_at": datetime.now().isoformat(),
            }
            logger.info(f"Notebook audio generated: {audio_path}")
            return result
        except Exception as e:
            logger.error(f"Notebook audio generation failed: {e}")
            return None

    def get_audio_file(self, audio_path: str) -> Optional[bytes]:
        """读取音频文件内容"""
        if not os.path.exists(audio_path):
            logger.warning(f"Audio file not found: {audio_path}")
            return None
        try:
            with open(audio_path, "rb") as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to read audio file: {e}")
            return None

    def _estimate_duration(self, text: str, chars_per_second: float = 8.0) -> str:
        """估算语音时长（秒）"""
        if not text:
            return "0:00"
        total_seconds = int(len(text) / chars_per_second)
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:02d}"


audio_service = AudioService()
