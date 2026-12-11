from pydantic_settings import BaseSettings
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    app_name: str = "ai-medical-knowledge-base"
    debug: bool = True
    secret_key: str = "your-secret-key-change-in-production"

    # Database
    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = "rootpassword"
    db_name: str = "notebook_lm"
    db_connection_limit: int = 10

    # Elasticsearch
    elastic_url: str = "https://localhost:9200"
    elastic_auth: str = "elastic,changeme"
    es_index_name: str = "document_chunks"
    es_vector_dims: int = 1024

    # LLM
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o"
    llm_max_tokens: int = 4096
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 2
    llm_max_concurrency: int = 4
    llm_input_price_per_million: float = 0.0
    llm_output_price_per_million: float = 0.0
    llm_cost_currency: str = "USD"
    agent_max_calls: int = 5
    agent_run_timeout_seconds: int = 600
    agent_lease_seconds: int = 90
    agent_generation_enabled: bool = True
    agent_prompt_version: str = "evidence-1"
    agent_skill_version: str = "controlled-1"

    # MinIO
    minio_endpoint: str = ""
    minio_access_key: str = ""
    minio_secret_key: str = ""
    minio_bucket_file: str = "ai-kg-file"
    minio_bucket_image: str = "ai-kg-file"
    minio_secure: bool = True

    # Vision model (for document parsing etc.)
    vision_api_key: str = ""
    vision_base_url: str = ""
    vision_model: str = ""

    # Embedding
    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "text-embedding-3-large"
    embedding_dims: int = 1024

    # TTS (edge-tts)
    tts_voice: str = "zh-CN-XiaoxiaoNeural"
    tts_rate: str = "+15%"
    tts_pitch: str = "+0Hz"

    # File storage
    upload_dir: str = "./uploads"
    max_file_size: int = 52428800  # 50MB

    # Database migration
    db_auto_migrate: bool = True
    db_use_create_all_fallback: bool = False

    @property
    def database_url(self) -> str:
        return (
            f"mysql+pymysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def es_host(self) -> str:
        return self.elastic_url.strip().strip('"').strip("'")

    @property
    def es_credentials(self) -> tuple[str, str]:
        auth = self.elastic_auth.strip().strip('"').strip("'").replace("(", "").replace(")", "")
        parts = [p.strip().strip('"').strip("'") for p in auth.split(",") if p.strip()]
        if len(parts) >= 2:
            return (parts[0], parts[1])
        logger.warning("Invalid ES credentials format, using defaults")
        return ("elastic", "changeme")

    class Config:
        env_file = ".env"


settings = Settings()
