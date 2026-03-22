from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # LLM
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    llm_model: str = "anthropic/claude-opus-4-6"
    embedding_model: str = "local/all-MiniLM-L6-v2"  # local, no API key needed

    # DB / Redis
    database_url: str = "postgresql+asyncpg://morphik:morphik@localhost:5432/morphik"
    redis_url: str = "redis://localhost:6379"

    # Auth
    jwt_secret: str = "changeme"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    # Upload
    upload_dir: str = "./uploads"
    max_upload_mb: int = 100

    # Agent
    agent_max_iterations: int = 10

    # Embedding dimensions (all-MiniLM-L6-v2 = 384)
    embedding_dim: int = 384

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
