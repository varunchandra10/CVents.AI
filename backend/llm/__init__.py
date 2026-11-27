"""
backend/llm — Local LLM Provider and Routing Subsystem.
"""

from backend.core.config import Settings, get_settings
from backend.llm.base import LLMHealthStatus, LLMProvider, LLMResponse
from backend.llm.cloud_providers import GroqProvider, OpenRouterProvider
from backend.llm.model_router import ModelRouter, TaskType
from backend.llm.ollama_provider import OllamaProvider
from backend.llm.prompts import PromptTemplate


def get_provider(settings: Settings | None = None) -> LLMProvider:
    """
    Returns the active LLM provider.
    Strictly defaults to OllamaProvider for local testing, ensuring cloud API keys
    are never consumed while testing on local Ollama.
    """
    cfg = settings or get_settings()
    if not cfg.use_cloud_api or cfg.llm_provider == "ollama":
        return OllamaProvider(
            base_url=cfg.ollama_base_url,
            default_model=cfg.primary_model,
            default_embed_model=cfg.embedding_model,
            timeout_seconds=float(cfg.inference_timeout_seconds),
        )

    if cfg.llm_provider == "openrouter":
        return OpenRouterProvider(settings=cfg)
    if cfg.llm_provider == "groq":
        return GroqProvider(settings=cfg)

    return OllamaProvider(
        base_url=cfg.ollama_base_url,
        default_model=cfg.primary_model,
        default_embed_model=cfg.embedding_model,
        timeout_seconds=float(cfg.inference_timeout_seconds),
    )


__all__ = [
    "LLMProvider",
    "LLMResponse",
    "LLMHealthStatus",
    "OllamaProvider",
    "OpenRouterProvider",
    "GroqProvider",
    "ModelRouter",
    "TaskType",
    "PromptTemplate",
    "get_provider",
]
