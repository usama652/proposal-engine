"""
Application Configuration
Pydantic v2 Settings with .env support and validation
"""

from functools import lru_cache
from typing import List

from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────────
    APP_NAME: str = "Proposal Engine"
    APP_ENV: str = "development"
    APP_URL: str = "http://localhost:8000"
    APP_DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"

    # ── Database ─────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://user:pass@localhost:5432/proposal_engine"
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 40

    # ── Redis ────────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_CELERY_BROKER: str = "redis://localhost:6379/1"
    REDIS_CELERY_RESULT: str = "redis://localhost:6379/2"

    # ── OpenAI ───────────────────────────────────────────────────────────────
    OPENAI_API_KEY: str = "sk-..."
    OPENAI_MODEL: str = "gpt-4-turbo-preview"
    OPENAI_MAX_TOKENS: int = 4096
    OPENAI_TEMPERATURE: float = 0.7

    # ── JWT ───────────────────────────────────────────────────────────────────
    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Email ────────────────────────────────────────────────────────────────
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_NAME: str = "Proposal Engine"
    SMTP_FROM_EMAIL: str = "no-reply@proposal-engine.com"
    SMTP_TLS: bool = True

    # ── Webhooks ──────────────────────────────────────────────────────────────
    WEBHOOK_SECRET: str = "webhook-secret"
    WEBHOOK_RETRY_MAX: int = 5
    WEBHOOK_TIMEOUT_SECONDS: int = 30

    # ── File Storage ─────────────────────────────────────────────────────────
    UPLOAD_DIR: str = "/app/uploads"
    PDF_OUTPUT_DIR: str = "/app/generated_pdfs"
    MAX_UPLOAD_SIZE_MB: int = 10

    # ── Rate Limiting ─────────────────────────────────────────────────────────
    RATE_LIMIT_AI_REQUESTS_PER_HOUR: int = 50
    RATE_LIMIT_API_REQUESTS_PER_MINUTE: int = 100

    # ── Celery ────────────────────────────────────────────────────────────────
    CELERY_WORKER_CONCURRENCY: int = 4
    CELERY_TASK_SOFT_TIME_LIMIT: int = 300
    CELERY_TASK_HARD_TIME_LIMIT: int = 600

    # ── CORS ─────────────────────────────────────────────────────────────────
    FRONTEND_URL: str = "http://localhost:3000"
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8000"]

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    # ── Sentry ────────────────────────────────────────────────────────────────
    SENTRY_DSN: str = ""

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"


@lru_cache()
def get_settings() -> Settings:
    """Cached settings instance — call this everywhere."""
    return Settings()


settings = get_settings()
