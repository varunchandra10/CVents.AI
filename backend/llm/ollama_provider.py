"""
ollama_provider.py — CVents.AI
Local Ollama Provider implementation with strict localhost enforcement,
GBNF JSON Schema constrained generation, health verification, and embeddings.
"""

import socket
import time
from typing import Any, Sequence, TypeVar
import urllib.parse
import httpx
from pydantic import BaseModel, ValidationError

from backend.core.exceptions import OllamaError
from backend.core.logging import get_logger
from backend.llm.base import LLMHealthStatus, LLMProvider, LLMResponse

T = TypeVar("T", bound=BaseModel)
logger = get_logger("cvents.llm.ollama")

ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


class OllamaProvider:
    """
    Local Ollama inference client conforming to LLMProvider.
    Enforces zero external data egress by rejecting non-loopback endpoints.
    """

    _GLOBAL_OFFLINE_TIMESTAMP: float = 0.0
    _OFFLINE_COOLDOWN: float = 30.0

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        default_model: str = "mistral:latest",
        default_embed_model: str = "nomic-embed-text",
        timeout_seconds: float = 45.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.default_embed_model = default_embed_model
        self.timeout_seconds = timeout_seconds
        self._validate_local_binding(self.base_url)
        parsed = urllib.parse.urlparse(self.base_url)
        self._host = parsed.hostname or "127.0.0.1"
        self._port = parsed.port or 11434

        self._custom_client = client is not None
        self._client = client or httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout_seconds, connect=1.0),
        )

    @staticmethod
    def _is_socket_reachable(host: str, port: int, timeout: float = 0.2) -> bool:
        """Fast non-blocking probe to verify loopback socket before making HTTP requests."""
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except Exception:
            return False

    @staticmethod
    def _validate_local_binding(url: str) -> None:
        """Enforces that the inference URL strictly targets loopback."""
        parsed = urllib.parse.urlparse(url)
        host = (parsed.hostname or "").lower()
        if host not in ALLOWED_HOSTS:
            raise OllamaError(
                f"Air-gap boundary violation: LLM base URL '{url}' is not a local loopback address. "
                f"Allowed hosts: {sorted(list(ALLOWED_HOSTS))}",
                code="EXTERNAL_NETWORK_BLOCKED",
                status_code=403,
            )

    async def generate(
        self,
        prompt: str,
        model: str | None = None,
        system: str | None = None,
        temperature: float = 0.0,
        **kwargs: Any,
    ) -> LLMResponse:
        """Executes raw text completion via Ollama /api/generate."""
        if time.time() - OllamaProvider._GLOBAL_OFFLINE_TIMESTAMP < OllamaProvider._OFFLINE_COOLDOWN:
            raise OllamaError(
                f"Local Ollama at {self.base_url} is currently offline (circuit breaker active).",
                code="OLLAMA_CONNECTION_REFUSED",
            )
        if not self._is_socket_reachable(self._host, self._port):
            OllamaProvider._GLOBAL_OFFLINE_TIMESTAMP = time.time()
            raise OllamaError(
                f"Failed to connect to local Ollama at {self.base_url}. Verify Ollama is running.",
                code="OLLAMA_CONNECTION_REFUSED",
            )

        target_model = model or self.default_model
        payload: dict[str, Any] = {
            "model": target_model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_ctx": kwargs.get("num_ctx", 8192),
                "num_predict": kwargs.get("num_predict", 2048),
                **kwargs.get("options", {}),
            },
        }
        if system:
            payload["system"] = system

        try:
            response = await self._client.post(
                f"{self.base_url}/api/generate",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            return LLMResponse(
                content=data.get("response", ""),
                model=data.get("model", target_model),
                done=data.get("done", True),
                total_duration_ns=data.get("total_duration"),
                prompt_eval_count=data.get("prompt_eval_count"),
                eval_count=data.get("eval_count"),
                raw=data,
            )
        except httpx.ConnectError as exc:
            OllamaProvider._GLOBAL_OFFLINE_TIMESTAMP = time.time()
            logger.error("ollama_connection_failed", base_url=self.base_url, error=str(exc))
            raise OllamaError(
                f"Failed to connect to local Ollama at {self.base_url}. Verify Ollama is running.",
                code="OLLAMA_CONNECTION_REFUSED",
            ) from exc
        except httpx.TimeoutException as exc:
            OllamaProvider._GLOBAL_OFFLINE_TIMESTAMP = time.time()
            logger.error("ollama_timeout", timeout_seconds=self.timeout_seconds)
            raise OllamaError(
                f"Ollama inference timed out after {self.timeout_seconds}s.",
                code="OLLAMA_TIMEOUT",
                status_code=504,
            ) from exc
        except httpx.HTTPStatusError as exc:
            logger.error("ollama_http_error", status_code=exc.response.status_code, text=exc.response.text)
            raise OllamaError(
                f"Ollama API returned HTTP {exc.response.status_code}: {exc.response.text}",
                code="OLLAMA_HTTP_ERROR",
                status_code=exc.response.status_code,
            ) from exc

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
        Executes structured JSON generation by supplying schema.model_json_schema()
        to Ollama's 'format' parameter, enforcing sampler grammar (GBNF), then
        strictly validates the parsed JSON through Pydantic v2.
        """
        if time.time() - OllamaProvider._GLOBAL_OFFLINE_TIMESTAMP < OllamaProvider._OFFLINE_COOLDOWN:
            raise OllamaError(
                f"Local Ollama at {self.base_url} is currently offline (circuit breaker active).",
                code="OLLAMA_CONNECTION_REFUSED",
            )
        if not self._is_socket_reachable(self._host, self._port):
            OllamaProvider._GLOBAL_OFFLINE_TIMESTAMP = time.time()
            raise OllamaError(
                f"Failed to connect to local Ollama at {self.base_url}. Verify Ollama is running.",
                code="OLLAMA_CONNECTION_REFUSED",
            )

        target_model = model or self.default_model
        json_schema = schema.model_json_schema()

        payload: dict[str, Any] = {
            "model": target_model,
            "prompt": prompt,
            "stream": False,
            "format": json_schema,
            "options": {
                "temperature": temperature,
                "num_ctx": kwargs.get("num_ctx", 8192),
                "num_predict": kwargs.get("num_predict", 2048),
                **kwargs.get("options", {}),
            },
        }
        if system:
            payload["system"] = system

        try:
            response = await self._client.post(
                f"{self.base_url}/api/generate",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            raw_json = data.get("response", "")
        except httpx.ConnectError as exc:
            OllamaProvider._GLOBAL_OFFLINE_TIMESTAMP = time.time()
            logger.error("ollama_connection_failed", base_url=self.base_url, error=str(exc))
            raise OllamaError(
                f"Failed to connect to local Ollama at {self.base_url}. Verify Ollama is running.",
                code="OLLAMA_CONNECTION_REFUSED",
            ) from exc
        except httpx.TimeoutException as exc:
            OllamaProvider._GLOBAL_OFFLINE_TIMESTAMP = time.time()
            logger.error("ollama_timeout", timeout_seconds=self.timeout_seconds)
            raise OllamaError(
                f"Ollama inference timed out after {self.timeout_seconds}s.",
                code="OLLAMA_TIMEOUT",
                status_code=504,
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise OllamaError(
                f"Ollama API returned HTTP {exc.response.status_code}: {exc.response.text}",
                code="OLLAMA_HTTP_ERROR",
                status_code=exc.response.status_code,
            ) from exc

        # Strict validation against Pydantic schema
        try:
            return schema.model_validate_json(raw_json)
        except ValidationError as exc:
            logger.error(
                "ollama_schema_validation_failed",
                schema=schema.__name__,
                raw_json=raw_json[:500],
                errors=exc.errors(),
            )
            raise OllamaError(
                f"Output failed strict {schema.__name__} schema validation: {exc}",
                code="OLLAMA_SCHEMA_VALIDATION_ERROR",
                status_code=422,
            ) from exc

    async def health_check(
        self, required_models: Sequence[str] | None = None
    ) -> LLMHealthStatus:
        """
        Pings Ollama's /api/tags to verify daemon reachability and confirm
        the presence of required model weights.
        """
        try:
            response = await self._client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            data = response.json()
            available_raw = [m.get("name", "") for m in data.get("models", [])]
            # Normalize available model tags (both "mistral:latest" and "mistral")
            available_set = set(available_raw)
            for m in available_raw:
                if ":" in m:
                    available_set.add(m.split(":")[0])

            missing: list[str] = []
            if required_models:
                for req in required_models:
                    req_norm = req.split(":")[0] if ":" in req else req
                    if req not in available_set and req_norm not in available_set:
                        missing.append(req)

            status = "OK" if not missing else "DEGRADED"
            return LLMHealthStatus(
                status=status,
                is_healthy=len(missing) == 0,
                base_url=self.base_url,
                models_available=available_raw,
                missing_models=missing,
            )
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            return LLMHealthStatus(
                status="OFFLINE",
                is_healthy=False,
                base_url=self.base_url,
                models_available=[],
                missing_models=list(required_models or []),
                error_message=f"Local Ollama unreachable: {exc}",
            )
        except Exception as exc:  # pylint: disable=broad-except
            return LLMHealthStatus(
                status="OFFLINE",
                is_healthy=False,
                base_url=self.base_url,
                models_available=[],
                missing_models=list(required_models or []),
                error_message=str(exc),
            )

    async def embed(
        self, texts: Sequence[str], model: str | None = None
    ) -> list[list[float]]:
        """Generates dense vector embeddings for input texts."""
        target_model = model or self.default_embed_model
        text_list = list(texts)
        if not text_list:
            return []

        # Try /api/embed (batch endpoint supported in modern Ollama)
        try:
            res = await self._client.post(
                f"{self.base_url}/api/embed",
                json={"model": target_model, "input": text_list},
            )
            if res.status_code == 200:
                data = res.json()
                embeddings: list[list[float]] = data.get("embeddings", [])
                return embeddings
        except httpx.ConnectError as exc:
            raise OllamaError(
                f"Failed to connect to local Ollama at {self.base_url}",
                code="OLLAMA_CONNECTION_REFUSED",
            ) from exc
        except Exception:
            # Fall back to single-text /api/embeddings loop
            pass

        # Fallback to /api/embeddings
        results: list[list[float]] = []
        for text_item in text_list:
            try:
                res = await self._client.post(
                    f"{self.base_url}/api/embeddings",
                    json={"model": target_model, "prompt": text_item},
                )
                res.raise_for_status()
                data = res.json()
                results.append(data.get("embedding", []))
            except Exception as exc:
                raise OllamaError(
                    f"Embedding generation failed for text item: {exc}",
                    code="OLLAMA_EMBED_ERROR",
                ) from exc
        return results

    async def close(self) -> None:
        """Closes the underlying HTTP client if internally created."""
        if not self._custom_client and self._client:
            await self._client.aclose()

    async def __aenter__(self) -> "OllamaProvider":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()
