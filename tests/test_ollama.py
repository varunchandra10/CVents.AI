"""
test_ollama.py — CVents.AI
Unit and Contract Tests for OllamaProvider, ModelRouter, and Prompt Templates.
Verifies Acceptance Gate 1.3:
- Protocol compliance
- Strict air-gap / loopback enforcement (external endpoints fail fast)
- GBNF-enforced structured generation with Pydantic v2 validation
- Health check verification
- Embedding generation
- Model routing per task type
"""

import json
from typing import Any
import httpx
import pytest
from pydantic import BaseModel, Field

from backend.core.exceptions import OllamaError
from backend.llm.base import LLMProvider, LLMResponse
from backend.llm.model_router import ModelRouter, TaskType
from backend.llm.ollama_provider import OllamaProvider
from backend.llm.prompts import PromptTemplate


class SampleExtractionSchema(BaseModel):
    tool_name: str
    years_experience: int = Field(ge=0)
    confidence: float = Field(ge=0.0, le=1.0)


# ==============================================================================
# 1. Protocol & Air-Gap Enforcement Tests
# ==============================================================================

def test_ollama_provider_implements_protocol() -> None:
    """Verifies that OllamaProvider satisfies the LLMProvider runtime protocol."""
    provider = OllamaProvider(base_url="http://127.0.0.1:11434")
    assert isinstance(provider, LLMProvider)


def test_reject_external_endpoint_binding() -> None:
    """
    Acceptance Gate 1.3 Requirement:
    Fails fast if configured with an external endpoint (strictly air-gapped / local only).
    """
    with pytest.raises(OllamaError) as exc_info:
        OllamaProvider(base_url="https://api.openai.com/v1")
    assert exc_info.value.code == "EXTERNAL_NETWORK_BLOCKED"

    with pytest.raises(OllamaError) as exc_info2:
        OllamaProvider(base_url="http://192.168.1.100:11434")
    assert exc_info2.value.code == "EXTERNAL_NETWORK_BLOCKED"


# ==============================================================================
# 2. Text Generation & Error Handling
# ==============================================================================

@pytest.mark.anyio
async def test_generate_text_success() -> None:
    """Verifies standard generation endpoint parsing."""
    def mock_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/generate"
        body = json.loads(request.content)
        assert body["model"] == "mistral:latest"
        assert body["prompt"] == "Hello world"
        assert body["stream"] is False
        return httpx.Response(
            status_code=200,
            json={
                "model": "mistral:latest",
                "response": "Hello from local Ollama!",
                "done": True,
                "total_duration": 12345678,
                "prompt_eval_count": 5,
                "eval_count": 8,
            },
        )

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        res = await provider.generate(prompt="Hello world")

        assert isinstance(res, LLMResponse)
        assert res.content == "Hello from local Ollama!"
        assert res.model == "mistral:latest"
        assert res.done is True
        assert res.total_duration_ns == 12345678


@pytest.mark.anyio
async def test_generate_connection_refused_error() -> None:
    """Verifies that connection refusal raises OllamaError with code OLLAMA_CONNECTION_REFUSED."""
    def mock_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused by peer")

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        with pytest.raises(OllamaError) as exc_info:
            await provider.generate(prompt="Ping")
        assert exc_info.value.code == "OLLAMA_CONNECTION_REFUSED"


@pytest.mark.anyio
async def test_generate_timeout_error() -> None:
    """Verifies that timeouts raise OllamaError with code OLLAMA_TIMEOUT."""
    def mock_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Read timed out")

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        with pytest.raises(OllamaError) as exc_info:
            await provider.generate(prompt="Ping")
        assert exc_info.value.code == "OLLAMA_TIMEOUT"


# ==============================================================================
# 3. GBNF-Enforced Structured Generation
# ==============================================================================

@pytest.mark.anyio
async def test_generate_structured_success() -> None:
    """
    Acceptance Gate 1.3 Core Requirement:
    GBNF JSON Schema passed in 'format' field and output validated strictly into Pydantic model.
    """
    sent_payload: dict[str, Any] = {}

    def mock_handler(request: httpx.Request) -> httpx.Response:
        nonlocal sent_payload
        assert request.url.path == "/api/generate"
        sent_payload = json.loads(request.content)
        # Verify GBNF format argument was passed as JSON schema
        assert "format" in sent_payload
        assert sent_payload["format"]["properties"]["tool_name"]["type"] == "string"

        return httpx.Response(
            status_code=200,
            json={
                "model": "mistral:latest",
                "response": json.dumps({
                    "tool_name": "Docker",
                    "years_experience": 4,
                    "confidence": 0.95
                }),
                "done": True,
            },
        )

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        result = await provider.generate_structured(
            prompt="Extract Docker skills",
            schema=SampleExtractionSchema,
        )

        assert isinstance(result, SampleExtractionSchema)
        assert result.tool_name == "Docker"
        assert result.years_experience == 4
        assert result.confidence == 0.95
        assert sent_payload["options"]["temperature"] == 0.0


@pytest.mark.anyio
async def test_generate_structured_validation_failure() -> None:
    """Verifies that invalid schema output from LLM raises an OllamaError."""
    def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            json={
                "model": "mistral:latest",
                # Invalid schema: years_experience is negative, violating ge=0 constraint
                "response": json.dumps({
                    "tool_name": "Kubernetes",
                    "years_experience": -5,
                    "confidence": 1.5
                }),
                "done": True,
            },
        )

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        with pytest.raises(OllamaError) as exc_info:
            await provider.generate_structured(
                prompt="Extract K8s",
                schema=SampleExtractionSchema,
            )
        assert exc_info.value.code == "OLLAMA_SCHEMA_VALIDATION_ERROR"


# ==============================================================================
# 4. Health Check Tests
# ==============================================================================

@pytest.mark.anyio
async def test_health_check_ok_when_models_present() -> None:
    """Acceptance Gate 1.3: health_check returns OK when required models are loaded."""
    def mock_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        return httpx.Response(
            status_code=200,
            json={
                "models": [
                    {"name": "mistral:latest", "size": 4109812345},
                    {"name": "nomic-embed-text:latest", "size": 274381234},
                ]
            },
        )

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        health = await provider.health_check(required_models=["mistral:latest", "nomic-embed-text"])

        assert health.status == "OK"
        assert health.is_healthy is True
        assert len(health.missing_models) == 0
        assert "mistral:latest" in health.models_available


@pytest.mark.anyio
async def test_health_check_degraded_when_model_missing() -> None:
    """Verifies that missing model weights return DEGRADED."""
    def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            json={"models": [{"name": "nomic-embed-text:latest"}]},
        )

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        health = await provider.health_check(required_models=["mistral:latest", "nomic-embed-text"])

        assert health.status == "DEGRADED"
        assert health.is_healthy is False
        assert "mistral:latest" in health.missing_models


@pytest.mark.anyio
async def test_health_check_offline_when_unreachable() -> None:
    """Verifies that connection error returns OFFLINE status."""
    def mock_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Daemon not running")

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        health = await provider.health_check(required_models=["mistral:latest"])

        assert health.status == "OFFLINE"
        assert health.is_healthy is False
        assert health.error_message is not None


# ==============================================================================
# 5. Embedding Generation Tests
# ==============================================================================

@pytest.mark.anyio
async def test_embed_batch_success() -> None:
    """Verifies dense vector generation using Ollama /api/embed."""
    def mock_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/embed"
        body = json.loads(request.content)
        assert body["model"] == "nomic-embed-text"
        assert body["input"] == ["sentence one", "sentence two"]
        return httpx.Response(
            status_code=200,
            json={"embeddings": [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]},
        )

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        embeddings = await provider.embed(["sentence one", "sentence two"])

        assert len(embeddings) == 2
        assert embeddings[0] == [0.1, 0.2, 0.3]
        assert embeddings[1] == [0.4, 0.5, 0.6]


# ==============================================================================
# 6. ModelRouter & PromptTemplate Tests
# ==============================================================================

@pytest.mark.anyio
async def test_model_router_dispatches_correct_parameters() -> None:
    """Verifies that ModelRouter enforces task-based temperature and system prompts."""
    captured_payload: dict[str, Any] = {}

    def mock_handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_payload
        captured_payload = json.loads(request.content)
        return httpx.Response(
            status_code=200,
            json={"model": captured_payload["model"], "response": "Routed output", "done": True},
        )

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        router = ModelRouter(provider=provider)

        # Extraction task: temperature should be 0.0 and extraction system prompt applied
        await router.generate_for_task(TaskType.EXTRACTION, prompt="Extract claims")
        assert captured_payload["options"]["temperature"] == 0.0
        assert "Extraction Agent" in captured_payload.get("system", "")

        # Drafting task: temperature should be 0.2 and drafting system prompt applied
        await router.generate_for_task(TaskType.DRAFTING, prompt="Draft bullet")
        assert captured_payload["options"]["temperature"] == 0.2
        assert "Action-Context-Result" in captured_payload.get("system", "")


def test_prompt_template_rendering() -> None:
    """Verifies PromptTemplate rendering and missing key validation."""
    template = PromptTemplate(
        template="Extract evidence for candidate {candidate_name} from document {doc_id}."
    )
    rendered = template.render(candidate_name="Alice", doc_id="DOC-001")
    assert rendered == "Extract evidence for candidate Alice from document DOC-001."

    with pytest.raises(ValueError):
        template.render(candidate_name="Alice")  # Missing doc_id
