from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field
from dotenv import load_dotenv
import os


load_dotenv()


class Settings(BaseModel):
    """Application settings loaded from environment variables."""

    app_name: str = Field(default="Sentiment Agent")
    environment: Literal["local", "dev", "prod"] = Field(
        default=os.getenv("ENVIRONMENT", "local")
    )
    log_level: str = Field(default=os.getenv("LOG_LEVEL", "INFO"))

    # Gemini / ADK configuration
    gemini_model: str = Field(default=os.getenv("GEMINI_MODEL", "gemini-2.0-flash"))
    google_api_key: str | None = Field(default=os.getenv("GOOGLE_API_KEY"))
    agent_mode: Literal["auto", "online", "offline"] = Field(
        default=os.getenv("AGENT_MODE", "auto")
    )

    request_timeout_seconds: int = Field(
        default=int(os.getenv("REQUEST_TIMEOUT_SECONDS", "20"))
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

