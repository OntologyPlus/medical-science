import logging
from openai import OpenAI

from app.config import settings

logger = logging.getLogger(__name__)


class EmbeddingNotConfigured(RuntimeError):
    """Embedding 未配置或调用失败时不得用零向量冒充检索。"""


_PLACEHOLDER_KEYS = {"", "your-api-key", "changeme", "sk-xxx"}


class EmbeddingService:
    """文本 embedding 服务，使用 OpenAI 兼容 API"""

    def __init__(self):
        self.client = OpenAI(
            api_key=settings.embedding_api_key or "not-configured",
            base_url=settings.embedding_base_url,
        )
        self.model = settings.embedding_model
        self.dims = settings.embedding_dims

    def is_configured(self) -> bool:
        key = (settings.embedding_api_key or "").strip().lower()
        return bool(key) and key not in _PLACEHOLDER_KEYS

    def embed_text(self, text: str) -> list[float]:
        if not self.is_configured():
            raise EmbeddingNotConfigured("未配置 Embedding API（EMBEDDING_API_KEY），无法做语义检索。")
        if not text or not text.strip():
            raise EmbeddingNotConfigured("空文本无法生成 embedding。")
        try:
            response = self.client.embeddings.create(
                model=self.model,
                input=text.strip(),
            )
            return response.data[0].embedding
        except EmbeddingNotConfigured:
            raise
        except Exception as e:
            logger.error(f"Embedding failed for text: {e}")
            raise EmbeddingNotConfigured(f"Embedding 调用失败: {e}") from e

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not self.is_configured():
            raise EmbeddingNotConfigured("未配置 Embedding API，无法批量向量化。")
        if not any(t and t.strip() for t in texts):
            raise EmbeddingNotConfigured("没有可向量化的文本。")
        try:
            response = self.client.embeddings.create(
                model=self.model,
                input=[t.strip() if t else " " for t in texts],
            )
            sorted_data = sorted(response.data, key=lambda x: x.index)
            return [item.embedding for item in sorted_data]
        except EmbeddingNotConfigured:
            raise
        except Exception as e:
            logger.error(f"Batch embedding failed: {e}")
            raise EmbeddingNotConfigured(f"批量 Embedding 失败: {e}") from e

    def embed_chunks(self, chunks: list[dict]) -> list[dict]:
        texts = [chunk.get("content", "") or " " for chunk in chunks]
        embeddings = self.embed_texts(texts)
        for i, chunk in enumerate(chunks):
            chunk["content_vector"] = embeddings[i]
        return chunks

    def index_chunks(self, chunks: list[dict], batch_size: int = 100):
        from app.elasticsearch_client import es_client

        if not chunks:
            return
        if not self.is_configured():
            raise EmbeddingNotConfigured("未配置 Embedding，拒绝写入全零向量到检索索引。")
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            batch_with_vectors = self.embed_chunks(batch)
            es_client.index_chunks_bulk(batch_with_vectors)
        logger.info(f"Indexed {len(chunks)} chunks to Elasticsearch")

    def compute_similarity(self, text_a: str, text_b: str) -> float:
        vec_a = self.embed_text(text_a)
        vec_b = self.embed_text(text_b)
        dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = sum(a * a for a in vec_a) ** 0.5
        norm_b = sum(b * b for b in vec_b) ** 0.5
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot_product / (norm_a * norm_b)


embedding_service = EmbeddingService()
