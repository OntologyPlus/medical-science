import json
import logging
from datetime import datetime
from typing import Optional, AsyncGenerator
from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import settings

logger = logging.getLogger(__name__)


class LLMService:
    """LLM 聊天完成服务，支持流式输出"""

    def __init__(self):
        self.client = OpenAI(
            api_key=settings.llm_api_key or "unconfigured",
            base_url=settings.llm_base_url,
            timeout=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
        self.model = settings.llm_model
        self.max_tokens = settings.llm_max_tokens

    def chat(
        self,
        messages: list[dict],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        db: Optional[Session] = None,
        run_type: Optional[str] = None,
        run_id: Optional[int] = None,
        skill_id: Optional[str] = None,
        created_by: Optional[int] = None,
    ) -> str:
        """
        调用 LLM 进行聊天（非流式）

        Args:
            messages: [{"role": "user", "content": "..."}, ...]
            system_prompt: 系统提示词，会插入到消息列表最前
            temperature: 温度参数
            max_tokens: 最大生成 token 数
            db: 可选数据库会话，传入时写入 ai_call_records
            run_type: AI 调用业务类型
            run_id: 关联业务 ID
            skill_id: SKILL 标识
            created_by: 调用用户 ID

        Returns:
            LLM 回复文本
        """
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)

        ai_record = None
        if db is not None:
            from app.services.ai_call_record_service import ai_call_record_service
            summary = "Redacted: model invocation"
            ai_record = ai_call_record_service.start_call(
                db,
                run_type=run_type or "llm_chat",
                run_id=run_id,
                skill_id=skill_id,
                model=self.model,
                request_summary=summary,
                created_by=created_by,
            )

        try:
            from app.services.model_gateway import governed_call
            with governed_call(self.model) as trace:
                response = self.client.chat.completions.create(
                    model=self.model, messages=full_messages, temperature=temperature,
                    max_tokens=max_tokens or self.max_tokens,
                )
                trace["usage"] = response.usage
            result = response.choices[0].message.content or ""
            if db is not None and ai_record is not None:
                from app.services.ai_call_record_service import ai_call_record_service
                ai_call_record_service.complete_call(db, ai_record, status="SUCCESS")
            return result
        except Exception as e:
            if db is not None and ai_record is not None:
                from app.services.ai_call_record_service import ai_call_record_service
                ai_call_record_service.complete_call(db, ai_record, status="FAILED", error_message=type(e).__name__)
            logger.error("LLM chat failed: %s", type(e).__name__)
            raise

    def chat_stream(
        self,
        messages: list[dict],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        """
        调用 LLM 进行聊天（流式输出）

        Yields:
            每个 chunk 的文本内容
        """
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)

        try:
            from app.services.model_gateway import governed_call
            with governed_call(self.model) as trace:
                stream = self.client.chat.completions.create(
                    model=self.model, messages=full_messages, temperature=temperature,
                    max_tokens=max_tokens or self.max_tokens, stream=True,
                    stream_options={"include_usage": True},
                )
                with stream:
                    for chunk in stream:
                        if chunk.usage:
                            trace["usage"] = chunk.usage
                        if chunk.choices and chunk.choices[0].delta.content:
                            yield chunk.choices[0].delta.content
        except Exception as e:
            logger.error("LLM stream chat failed: %s", type(e).__name__)
            raise

    async def achat(self, **kwargs) -> str:
        import asyncio
        return await asyncio.to_thread(self.chat, **kwargs)

    async def achat_stream(self, **kwargs):
        """Bounded thread bridge keeps the event loop responsive with compatible providers."""
        import asyncio
        sentinel = object()
        stream = self.chat_stream(**kwargs)
        def take():
            return next(stream, sentinel)
        try:
            while True:
                item = await asyncio.to_thread(take)
                if item is sentinel:
                    break
                yield item
        finally:
            await asyncio.to_thread(stream.close)

    def chat_with_context(
        self,
        query: str,
        context: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> str:
        """带上下文的聊天（用于 RAG）"""
        default_system = (
            "你是一个专业的医疗知识库助手。请基于以下参考资料回答问题。"
            "如果资料中没有相关信息，请明确说明。回答要专业、准确。"
        )

        user_message = (
            f"参考资料：\n{context}\n\n"
            f"问题：{query}"
        )

        return self.chat(
            messages=[{"role": "user", "content": user_message}],
            system_prompt=system_prompt or default_system,
            temperature=temperature,
        )

    def summarize_text(
        self,
        text: str,
        max_length: int = 500,
        prompt: Optional[str] = None,
    ) -> str:
        """对文本进行摘要"""
        default_prompt = (
            "请对以下医疗相关文档进行摘要，提取关键信息。"
            f"摘要不超过{max_length}字。"
        )
        return self.chat(
            messages=[{"role": "user", "content": text[:8000]}],
            system_prompt=prompt or default_prompt,
            temperature=0.3,
            max_tokens=max_length * 2,
        )

    def extract_json(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Optional[dict]:
        """让 LLM 返回 JSON 格式的数据"""
        default_system = (
            "你是一个数据提取助手。请严格返回 JSON 格式，不要包含任何其他文本。"
            "只输出合法的 JSON，不要使用 markdown 代码块包裹。"
        )

        response = self.chat(
            messages=[{"role": "user", "content": prompt}],
            system_prompt=system_prompt or default_system,
            temperature=temperature,
        )

        # 清理可能的 markdown 包裹
        cleaned = response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```", 2)[1]
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
            cleaned = cleaned.strip()

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            logger.error("Failed to parse model JSON response")
            return None


llm_service = LLMService()
