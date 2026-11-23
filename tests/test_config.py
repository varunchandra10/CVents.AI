"""
test_config.py — CVents.AI
Unit tests for application configuration and security validation constraints.
"""

from pathlib import Path
import pytest
from pydantic import ValidationError

from backend.core.config import Settings, get_settings


def test_default_settings() -> None:
    """Verifies safe local defaults."""
    settings = Settings()
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000
    assert settings.max_file_size_mb == 50
    assert settings.inference_timeout_seconds == 45
    assert settings.scrub_pii_logs is True
    assert settings.ollama_base_url == "http://127.0.0.1:11434"


def test_reject_external_host_binding() -> None:
    """Verifies that non-localhost bindings (e.g. 0.0.0.0) are strictly rejected."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(host="0.0.0.0")
    assert "CVents.AI must bind strictly to 127.0.0.1 or localhost" in str(exc_info.value)

    with pytest.raises(ValidationError) as exc_info:
        Settings(host="192.168.1.50")
    assert "CVents.AI must bind strictly to 127.0.0.1 or localhost" in str(exc_info.value)


def test_singleton_get_settings() -> None:
    """Verifies LRU cache singleton behavior."""
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2
