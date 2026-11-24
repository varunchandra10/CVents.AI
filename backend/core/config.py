"""
config.py — CVents.AI
Centralized Application Configuration.
Reads from environment variables and .env file using Pydantic Settings.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application configuration with strict defaults for local-only, zero-leak privacy.
    """

    # Service & Network (Strict Localhost)
    host: str = Field(
        default="127.0.0.1",
        description="Local host binding. Must be strictly 127.0.0.1 or localhost.",
    )
    port: int = Field(default=8000, ge=1024, le=65535)
    app_env: Literal["development", "production", "test"] = "production"

    # Database & Storage
    db_path: Path = Field(
        default=Path("./cvents.db"),
        description="Local path to the SQLite database file.",
    )
    vault_path: Path = Field(
        default=Path("./vault"),
        description="Directory for sealed, immutable document artifacts.",
    )
    projects_dir: Path = Field(
        default=Path("./projects"),
        description="Local directory containing user project markdown files.",
    )
    about_me_path: Path = Field(
        default=Path("./about_me.md"),
        description="Path to user's about_me.md profile file.",
    )

    # Local LLM Runtime (Ollama)
    ollama_base_url: str = Field(
        default="http://127.0.0.1:11434",
        description="Local Ollama HTTP API endpoint.",
    )
    primary_model: str = Field(default="mistral:latest")
    embedding_model: str = Field(default="nomic-embed-text")
    inference_timeout_seconds: int = Field(default=45, ge=5, le=300)
    max_extraction_retries: int = Field(default=2, ge=0, le=5)

    # File Ingestion & Armor Limits
    max_file_size_mb: int = Field(default=50, ge=1, le=100)

    # Security & IPC Authentication
    session_token: str | None = Field(
        default=None,
        description="Shared secret for Tauri-to-FastAPI IPC authentication. Auto-generated if blank.",
    )

    # Logging & PII Defense
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["json", "console"] = "json"
    scrub_pii_logs: bool = Field(
        default=True,
        description="Whether the logging processor actively redacts phone/email/PII patterns.",
    )
    anonymized_mode: bool = Field(
        default=True,
        description="When True, user PII is redacted from text before passing to the local LLM context.",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("host")
    @classmethod
    def validate_localhost_only(cls, v: str) -> str:
        """Enforces that the host binding is strictly localhost."""
        allowed = {"127.0.0.1", "localhost"}
        if v not in allowed:
            raise ValueError(
                f"Host binding '{v}' is rejected. "
                "CVents.AI must bind strictly to 127.0.0.1 or localhost for air-gapped privacy."
            )
        return v


@lru_cache
def get_settings() -> Settings:
    """Returns the cached singleton Settings instance."""
    return Settings()
