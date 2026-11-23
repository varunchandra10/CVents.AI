"""
base.py — CVents.AI
Formal LLM Provider Protocol and Response Contracts.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol, Sequence, TypeVar, runtime_checkable
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class LLMResponse:
    """Standardized response from an LLM inference call."""

    content: str
    model: str
    done: bool = True
    total_duration_ns: int | None = None
    prompt_eval_count: int | None = None
    eval_count: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LLMHealthStatus:
    """Health check status for local LLM runtime."""

    status: str  # "OK", "DEGRADED", "OFFLINE"
    is_healthy: bool
    base_url: str
    models_available: list[str] = field(default_factory=list)
    missing_models: list[str] = field(default_factory=list)
    error_message: str | None = None


@runtime_checkable
class LLMProvider(Protocol):
    """
    Contractual protocol for local inference providers.
    All inference must execute strictly over local loopback (127.0.0.1).
    """

    async def generate(
        self,
        prompt: str,
        model: str | None = None,
        system: str | None = None,
        temperature: float = 0.0,
        **kwargs: Any,
    ) -> LLMResponse:
        """Execute raw text completion."""
        ...

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        model: str | None = None,
        system: str | None = None,
        temperature: float = 0.0,
        **kwargs: Any,
    ) -> T:
        """
        Execute structured JSON completion guaranteed by sampler grammar (GBNF/JSON Schema)
        and validated against the target Pydantic v2 schema.
        """
        ...

    async def health_check(
        self, required_models: Sequence[str] | None = None
    ) -> LLMHealthStatus:
        """Check provider reachability and verify that target model weights are loaded."""
        ...

    async def embed(
        self, texts: Sequence[str], model: str | None = None
    ) -> list[list[float]]:
        """Generate dense vector embeddings for input texts."""
        ...

    async def close(self) -> None:
        """Close underlying client connections."""
        ...
