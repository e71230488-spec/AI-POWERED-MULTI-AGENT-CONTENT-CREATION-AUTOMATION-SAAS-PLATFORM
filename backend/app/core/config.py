from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "OmniStudio AI"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = "CHANGE-ME-IN-PRODUCTION-32-BYTE-SECRET-KEY-001"
    ENCRYPTION_MASTER_KEY: str = "CHANGE-ME-IN-PRODUCTION-ENCRYPTION-KEY-002"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Database (PostgreSQL 16 in production; SQLite fallback only if explicitly configured)
    DATABASE_URL: str = "postgresql+asyncpg://omnistudio:omnistudio@localhost:5432/omnistudio"
    SYNC_DATABASE_URL: str = "postgresql+psycopg://omnistudio:omnistudio@localhost:5432/omnistudio"

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    CELERY_TASK_ALWAYS_EAGER: bool = False

    # Storage
    STORAGE_BACKEND: str = "local"  # "local" or "s3"
    LOCAL_STORAGE_PATH: str = str(Path(__file__).resolve().parents[2] / "storage")
    S3_BUCKET: str = ""
    S3_REGION: str = "us-east-1"
    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""

    # CORS & URLs
    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_PUBLIC_URL: str = "http://localhost:8000"
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Third-Party AI Providers (platform defaults; tenants may also supply encrypted BYOK keys)
    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    TAVILY_API_KEY: str = ""
    SERPER_API_KEY: str = ""
    YOUTUBE_API_KEY: str = ""
    ELEVENLABS_API_KEY: str = ""
    HEYGEN_API_KEY: str = ""
    DID_API_KEY: str = ""
    RUNWAY_API_KEY: str = ""

    # Social OAuth App Credentials
    YOUTUBE_CLIENT_ID: str = ""
    YOUTUBE_CLIENT_SECRET: str = ""
    META_APP_ID: str = ""
    META_APP_SECRET: str = ""
    TIKTOK_CLIENT_KEY: str = ""
    TIKTOK_CLIENT_SECRET: str = ""
    LINKEDIN_CLIENT_ID: str = ""
    LINKEDIN_CLIENT_SECRET: str = ""

    # Stripe Billing
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""

    # Rate Limiting
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 120

    # Super Admin Bootstrap (optional CLI / initial seed)
    SUPER_ADMIN_EMAIL: str = "superadmin@omnistudio.ai"
    SUPER_ADMIN_PASSWORD: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
