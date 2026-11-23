"""
model_router.py — CVents.AI
Task-based Model Router for Local Inference Subsystem.
Routes generation and embedding tasks to the appropriate model, temperature,
and context windows based on domain task type.
"""

from enum import Enum
from typing import Any, Sequence, TypeVar
from pydantic import BaseModel

from backend.core.config import Settings, get_settings
from backend.llm.base import LLMHealthStatus, LLMProvider, LLMResponse
from backend.llm.prompts import (
    DRAFTING_SYSTEM_PROMPT,
    EXTRACTION_SYSTEM_PROMPT,
    MATCHING_SYSTEM_PROMPT,
)

T = TypeVar("T", bound=BaseModel)


class TaskType(str, Enum):
    """Workflow task classification determining model choice and sampling parameters."""

    EXTRACTION = "EXTRACTION"
    MATCHING = "MATCHING"
    DRAFTING = "DRAFTING"
    EMBEDDING = "EMBEDDING"
    GUARDRAIL = "GUARDRAIL"


class ModelRouter:
    """
    Intelligent router selecting optimal model configurations per task.
    Enforces deterministic sampling (temperature=0.0) for factual extraction & validation,
    and calibrated temperature for creative drafting.
    """

    def __init__(
        self,
        provider: LLMProvider,
        settings: Settings | None = None,
    ) -> None:
        self.provider = provider
        self.settings = settings or get_settings()

    def get_system_prompt(self, task: TaskType) -> str | None:
        """Returns the domain system prompt for the specified task."""
        if task == TaskType.EXTRACTION:
            return EXTRACTION_SYSTEM_PROMPT
        if task == TaskType.MATCHING:
            return MATCHING_SYSTEM_PROMPT
        if task == TaskType.DRAFTING:
            return DRAFTING_SYSTEM_PROMPT
        return None

    def get_temperature_for_task(self, task: TaskType) -> float:
        """Determines sampling temperature: 0.0 for deterministic tasks, 0.2 for drafting."""
        if task == TaskType.DRAFTING:
            return 0.2
        return 0.0

    def get_model_for_task(self, task: TaskType) -> str:
        """Selects target model based on task type and active settings."""
        if task == TaskType.EMBEDDING:
            return self.settings.embedding_model
        return self.settings.primary_model

    async def generate_for_task(
        self,
        task: TaskType,
        prompt: str,
        custom_system: str | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        """Dispatches text generation using task-specific configuration."""
        model = self.get_model_for_task(task)
        system = custom_system or self.get_system_prompt(task)
        temperature = kwargs.pop("temperature", self.get_temperature_for_task(task))

        return await self.provider.generate(
            prompt=prompt,
            model=model,
            system=system,
            temperature=temperature,
            **kwargs,
        )

    async def generate_structured_for_task(
        self,
        task: TaskType,
        prompt: str,
        schema: type[T],
        custom_system: str | None = None,
        **kwargs: Any,
    ) -> T:
        """Dispatches GBNF-constrained structured generation for the task."""
        model = self.get_model_for_task(task)
        system = custom_system or self.get_system_prompt(task)
        temperature = kwargs.pop("temperature", self.get_temperature_for_task(task))

        return await self.provider.generate_structured(
            prompt=prompt,
            schema=schema,
            model=model,
            system=system,
            temperature=temperature,
            **kwargs,
        )

    async def embed_texts(
        self,
        texts: Sequence[str],
        model: str | None = None,
    ) -> list[list[float]]:
        """Dispatches vector embedding generation."""
        target_model = model or self.settings.embedding_model
        return await self.provider.embed(texts=texts, model=target_model)

    async def check_health(self) -> LLMHealthStatus:
        """Validates that both primary and embedding models are reachable."""
        required = [self.settings.primary_model, self.settings.embedding_model]
        return await self.provider.health_check(required_models=required)
