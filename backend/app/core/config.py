"""Centralized application configuration.

All configuration is environment-based via a .env file (see .env.example).
Never hardcode secrets; values fall back to safe development defaults only.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite+aiosqlite:///./aurarupee.db"
    SECRET_KEY: str = "dev-secret-change-me-in-production"
    APP_TITLE: str = "AuraRupee API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    GEMINI_API_KEY: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
