"""
config.py — CVents.AI
Centralized Application Configuration.
Reads from environment variables and .env file using Pydantic Settings.
"""

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator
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
    port: int = Field(default=8001, ge=1024, le=65535)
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

    # LLM Provider & Cloud API Key Configuration (Configured & connected, but strictly inactive for testing)
    llm_provider: Literal["ollama", "openrouter", "groq"] = Field(
        default="ollama",
        description="Active LLM provider. Locked strictly to 'ollama' during testing.",
    )
    use_cloud_api: bool = Field(
        default=False,
        description="Master kill-switch for cloud APIs. Must remain False for local Ollama testing.",
    )
    openrouter_api_key: str | None = Field(
        default=None,
        description="OpenRouter API key (connected in config, inactive while testing on local Ollama).",
    )
    groq_api_key: str | None = Field(
        default=None,
        description="Groq API key (connected in config, inactive while testing on local Ollama).",
    )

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
        env_file=("backend/.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="before")
    @classmethod
    def parse_legacy_env_keys(cls, data: Any) -> Any:
        """
        Extracts OpenRouter and Groq keys even if placed loosely or in YAML style (key: value)
        in the backend/.env file.
        """
        if isinstance(data, dict):
            if not data.get("openrouter_api_key"):
                val = data.get("OPENROUTER_API_KEY") or data.get("openrouter") or data.get("OPENROUTER")
                if val:
                    data["openrouter_api_key"] = str(val).strip()

            if not data.get("groq_api_key"):
                val = data.get("GROQ_API_KEY") or data.get("groq") or data.get("GROQ")
                if val:
                    data["groq_api_key"] = str(val).strip()

        # Fallback-check the .env files directly if keys not yet populated
        for p in ("backend/.env", ".env"):
            env_path = Path(p)
            if env_path.exists():
                try:
                    for line in env_path.read_text(encoding="utf-8").splitlines():
                        line = line.strip()
                        if not line or line.startswith("#"):
                            continue
                        sep = ":" if ":" in line and "=" not in line else ("=" if "=" in line else None)
                        if sep:
                            k, v = line.split(sep, 1)
                            k, v = k.strip().lower(), v.strip()
                            if k in ("openrouter", "openrouter_api_key") and isinstance(data, dict) and not data.get("openrouter_api_key"):
                                data["openrouter_api_key"] = v
                            elif k in ("groq", "groq_api_key") and isinstance(data, dict) and not data.get("groq_api_key"):
                                data["groq_api_key"] = v
                except Exception:
                    pass

        return data

    @model_validator(mode="after")
    def enforce_local_testing_guard(self) -> "Settings":
        """
        Enforces that during local testing, cloud API keys are strictly disconnected from
        the active inference path, guaranteeing 100% of generation runs against local Ollama.
        """
        if not self.use_cloud_api and self.llm_provider != "ollama":
            object.__setattr__(self, "llm_provider", "ollama")
        return self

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
