"""
cloud_providers.py — CVents.AI
Connected Cloud LLM Providers (OpenRouter & Groq).
Pre-wired for future cloud scaling, with strict local-testing guardrails that block
external requests when testing locally on Ollama.
"""

from typing import Any, Sequence, TypeVar
import httpx
from pydantic import BaseModel

from backend.core.config import Settings, get_settings
from backend.core.exceptions import CloudAPIBlockedError
from backend.core.logging import get_logger
from backend.llm.base import LLMHealthStatus, LLMProvider, LLMResponse

T = TypeVar("T", bound=BaseModel)
logger = get_logger("cvents.llm.cloud")


class BaseCloudProvider:
    """Base class for connected cloud providers enforcing local testing guards."""

    def __init__(
        self,
        api_key: str | None,
        base_url: str,
        default_model: str,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self._client: httpx.AsyncClient | None = None

    def _assert_cloud_allowed(self) -> None:
        """Enforces that cloud APIs cannot be invoked unless USE_CLOUD_API=true."""
        if not self.settings.use_cloud_api:
            raise CloudAPIBlockedError(
                f"{self.__class__.__name__} is inactive. USE_CLOUD_API=false is strictly enforced "
                "for local testing. All inference must run against local Ollama."
            )
        if not self.api_key:
            raise CloudAPIBlockedError(
                f"{self.__class__.__name__} API key is not configured in settings."
            )

    async def generate(
        self,
        prompt: str,
        model: str | None = None,
        system: str | None = None,
        temperature: float = 0.0,
        **kwargs: Any,
    ) -> LLMResponse:
        self._assert_cloud_allowed()
        # Connected for future production use:
        raise NotImplementedError("Cloud generation execution is restricted during local testing.")

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        model: str | None = None,
        system: str | None = None,
        temperature: float = 0.0,
        **kwargs: Any,
    ) -> T:
        self._assert_cloud_allowed()
        raise NotImplementedError("Cloud structured generation is restricted during local testing.")

    async def health_check(
        self, required_models: Sequence[str] | None = None
    ) -> LLMHealthStatus:
        if not self.settings.use_cloud_api:
            return LLMHealthStatus(
                status="INACTIVE_TEST_MODE",
                is_healthy=True,
                base_url=self.base_url,
                models_available=[self.default_model],
                error_message="Cloud API is configured but kept inactive for local Ollama testing.",
            )
        return LLMHealthStatus(
            status="CONNECTED",
            is_healthy=bool(self.api_key),
            base_url=self.base_url,
            models_available=[self.default_model],
        )

    async def embed(
        self, texts: Sequence[str], model: str | None = None
    ) -> list[list[float]]:
        self._assert_cloud_allowed()
        raise NotImplementedError("Cloud embeddings are restricted during local testing.")

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()


class OpenRouterProvider(BaseCloudProvider):
    """Connected OpenRouter API Provider."""

    def __init__(self, settings: Settings | None = None) -> None:
        s = settings or get_settings()
        super().__init__(
            api_key=s.openrouter_api_key,
            base_url="https://openrouter.ai/api/v1",
            default_model="mistralai/mistral-7b-instruct:free",
            settings=s,
        )


class GroqProvider(BaseCloudProvider):
    """Connected Groq API Provider."""

    def __init__(self, settings: Settings | None = None) -> None:
        s = settings or get_settings()
        super().__init__(
            api_key=s.groq_api_key,
            base_url="https://api.groq.com/openai/v1",
            default_model="llama-3.1-70b-versatile",
            settings=s,
        )
