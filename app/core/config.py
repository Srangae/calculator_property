"""
Application configuration loaded from environment variables.

All secrets and deployment-specific values must be set via environment
variables or a .env file — never hardcoded here.
"""

import logging
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ── Application ──────────────────────────────────────────────────────────
    app_name: str = "Malaysian Property Affordability Engine"
    app_version: str = "1.0.0"
    debug: bool = False

    # ── Database ─────────────────────────────────────────────────────────────
    database_url: str  # e.g. postgresql://user:pass@host:5432/dbname
    db_echo: bool = False  # set True locally to log SQL statements

    # ── Logging ──────────────────────────────────────────────────────────────
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        # Silently ignore env vars that are not declared as fields above
        # (e.g. POSTGRES_USER / POSTGRES_PASSWORD used only by docker-compose)
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings singleton."""
    return Settings()  # type: ignore[call-arg]


settings: Settings = get_settings()

# Configure root logger once at import time
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
