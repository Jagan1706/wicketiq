"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """WicketIQ runtime settings."""

    app_name: str = "WicketIQ"
    app_env: str = "development"
    debug: bool = True
    secret_key: str = "change-this-to-a-secure-random-secret-key"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    database_url: str = "postgresql+asyncpg://wicketiq:wicketiq@localhost:5432/wicketiq"
    database_sync_url: str = "postgresql+psycopg2://wicketiq:wicketiq@localhost:5432/wicketiq"

    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
