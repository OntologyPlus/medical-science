import asyncio
import logging
from typing import Optional
import edge_tts

from app.config import settings

logger = logging.getLogger(__name__)

# 常用中文语音
CHINESE_VOICES = [
    "zh-CN-XiaoxiaoNeural",      # 女声，温柔
    "zh-CN-YunxiNeural",         # 男声，年轻
    "zh-CN-YunjianNeural",       # 男声，沉稳
    "zh-CN-XiaoyiNeural",        # 女声，活泼
    "zh-CN-YunyangNeural",       # 男声，专业（适合新闻）
    "zh-CN-liaoning-XiaobeiNeural",  # 辽宁女声
]

SUPPORTED_VOICES = CHINESE_VOICES + [
    "en-US-JennyNeural",
    "en-US-GuyNeural",
    "en-US-AriaNeural",
    "en-US-DavisNeural",
]


class TTSService:
    """文本转语音服务（基于 edge-tts，免费开源）"""

    def __init__(self):
        self.default_voice = settings.tts_voice or "zh-CN-XiaoxiaoNeural"
        self.rate = getattr(settings, "tts_rate", "+15%")
        self.pitch = getattr(settings, "tts_pitch", "+0Hz")

    async def _synthesize_async(
        self,
        text: str,
        voice: Optional[str] = None,
        rate: Optional[str] = None,
        pitch: Optional[str] = None,
    ) -> bytes:
        """异步合成语音"""
        voice = voice or self.default_voice
        rate = rate or self.rate
        pitch = pitch or self.pitch

        communicate = edge_tts.Communicate(
            text=text.strip(),
            voice=voice,
            rate=rate,
            pitch=pitch,
        )

        audio_data = b""
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_data += chunk["data"]

        return audio_data

    def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: float = 1.0,
    ) -> bytes:
        """
        将文本转换为语音音频

        Args:
            text: 要转换的文本
            voice: 声音类型
            speed: 语速 (0.25 - 4.0)，转换为 edge-tts rate 格式

        Returns:
            音频二进制数据 (mp3)
        """
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        voice = voice or self.default_voice
        if voice not in SUPPORTED_VOICES:
            logger.warning(f"Unsupported voice '{voice}', using default '{self.default_voice}'")
            voice = self.default_voice

        # 转换 speed 到 edge-tts rate 格式
        if speed != 1.0:
            rate_pct = int((speed - 1.0) * 100)
            rate = f"+{rate_pct}%" if rate_pct >= 0 else f"{rate_pct}%"
        else:
            rate = self.rate

        try:
            return asyncio.run(self._synthesize_async(text, voice=voice, rate=rate))
        except Exception as e:
            logger.error(f"TTS synthesis failed: {e}")
            raise

    def synthesize_to_file(
        self,
        text: str,
        output_path: str,
        voice: Optional[str] = None,
        speed: float = 1.0,
    ) -> str:
        """
        将文本转换为语音并保存到文件

        Returns:
            输出文件路径
        """
        audio_bytes = self.synthesize(text, voice=voice, speed=speed)
        with open(output_path, "wb") as f:
            f.write(audio_bytes)
        logger.info(f"TTS audio saved to: {output_path}")
        return output_path

    def synthesize_long_text(
        self,
        text: str,
        voice: Optional[str] = None,
        chunk_size: int = 3000,
    ) -> bytes:
        """
        对长文本进行分段合成后拼接

        Args:
            text: 长文本
            voice: 声音类型
            chunk_size: 每段最大字符数

        Returns:
            拼接后的音频二进制数据
        """
        chunks = self._split_into_sentences(text, chunk_size)

        if len(chunks) == 1:
            return self.synthesize(chunks[0], voice=voice)

        audio_parts = []
        for chunk in chunks:
            audio_data = self.synthesize(chunk, voice=voice)
            audio_parts.append(audio_data)

        # MP3 简单拼接
        combined = b"".join(audio_parts)
        return combined

    def get_available_voices(self) -> list[str]:
        """获取可用的声音列表"""
        return SUPPORTED_VOICES.copy()

    def _split_into_sentences(self, text: str, max_length: int) -> list[str]:
        """按句子边界分割文本，确保每段不超过 max_length"""
        sentences = []
        current = ""

        separators = ["。", "！", "？", "\n", ".", "!", "?"]

        for char in text:
            current += char
            if len(current) >= max_length or char in separators:
                if current.strip():
                    sentences.append(current.strip())
                current = ""

        if current.strip():
            sentences.append(current.strip())

        merged = []
        buffer = ""
        for s in sentences:
            if len(buffer) + len(s) <= max_length:
                buffer += s + " "
            else:
                if buffer.strip():
                    merged.append(buffer.strip())
                buffer = s + " "
        if buffer.strip():
            merged.append(buffer.strip())

        return merged


tts_service = TTSService()
