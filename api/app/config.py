"""Application configuration.

Every setting can be supplied through environment variables (or a local .env
file). The defaults are chosen so that `uvicorn app.main:app` works on a laptop
without PostgreSQL, while docker compose overrides DATABASE_URL with Postgres.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_upload_dir() -> Path:
    return Path("./data/uploads")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "ReceiptForge"
    app_version: str = "0.1.0"
    environment: Literal["development", "production", "test"] = "development"

    database_url: str = "sqlite:///./data/receiptforge.db"
    upload_dir: Path = Field(default_factory=_default_upload_dir)
    max_upload_mb: int = 20
    session_days: int = 7
    cookie_secure: bool = False
    # Comma-separated extra origins for split-origin development. Same-origin
    # deployments (the default) do not need this.
    cors_origins: str = ""

    # Extraction
    ocr_engine: Literal["auto", "paddle", "tesseract", "none"] = "auto"
    docling_mode: Literal["auto", "always", "never"] = "auto"
    ollama_enabled: bool = False
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    ollama_timeout_seconds: int = 120
    default_currency: str = "USD"
    date_order: Literal["auto", "mdy", "dmy"] = "auto"
    max_ocr_pages: int = 20
    max_raw_text_chars: int = 300_000

    # Login throttling (in-process; keep one API worker for accurate limits)
    login_max_failures: int = 10
    login_window_seconds: int = 900

    @field_validator("default_currency")
    @classmethod
    def _validate_currency(cls, value: str) -> str:
        value = value.strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", value):
            raise ValueError("DEFAULT_CURRENCY must be a three-letter ISO code")
        return value

    @field_validator("max_upload_mb")
    @classmethod
    def _validate_upload_size(cls, value: int) -> int:
        if value < 1 or value > 500:
            raise ValueError("MAX_UPLOAD_MB must be between 1 and 500")
        return value

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
