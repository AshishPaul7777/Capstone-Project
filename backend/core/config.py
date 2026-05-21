"""Application configuration via pydantic-settings."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Centralised application configuration loaded from environment."""

    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    GEMINI_EMBED_MODEL: str = "models/gemini-embedding-001"
    # RAGAS makes many parallel LLM calls; use a more reliable model than chat
    RAGAS_MODEL: str = "gemini-2.0-flash"

    LANGCHAIN_API_KEY: str = ""
    LANGCHAIN_TRACING_V2: str = "true"
    LANGCHAIN_PROJECT: str = "Capstone"
    LANGSMITH_TRACING: str = "true"
    LANGSMITH_ENDPOINT: str = "https://api.smith.langchain.com"

    POSTGRES_USER: str = "analytics"
    POSTGRES_PASSWORD: str = "analytics123"
    POSTGRES_DB: str = "analytics"
    DATABASE_URL: str = "postgresql+asyncpg://analytics:analytics123@postgres/analytics"

    REDIS_URL: str = "redis://redis:6379"

    CHROMA_HOST: str = "chromadb"
    CHROMA_PORT: int = 8000

    MINIO_ROOT_USER: str = "minioadmin"
    MINIO_ROOT_PASSWORD: str = "minioadmin123"
    MINIO_ENDPOINT: str = "minio:9000"

    KAFKA_BROKER: str = "redpanda:9092"
    KAFKA_TOPIC: str = "chatbot-logs"

    SECRET_KEY: str = "supersecretjwtkey2024"
    ALGORITHM: str = "HS256"

    GRAFANA_PASSWORD: str = "grafana123"

    GOOGLE_SHEETS_SERVICE_ACCOUNT_JSON: str = ""

    class Config:
        env_file = ".env"
        extra = "allow"


settings = Settings()
