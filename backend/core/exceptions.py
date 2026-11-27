"""
exceptions.py — CVents.AI
Core Application Exceptions Hierarchy.
"""

from typing import Any, Dict, Optional


class AppError(Exception):
    """Base application exception for all CVents domain errors."""

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class AuthenticationError(AppError):
    """Raised when session token authentication fails between Tauri and FastAPI."""

    def __init__(self, message: str = "Invalid or missing session authentication token.") -> None:
        super().__init__(message=message, code="UNAUTHORIZED", status_code=401)


class GuardrailError(AppError):
    """Raised when a pre-flight, in-flight, or post-flight safety guardrail trips."""

    def __init__(
        self,
        message: str,
        code: str = "GUARDRAIL_VIOLATION",
        details: Optional[Dict[str, Any]] = None,
        status_code: int = 422,
    ) -> None:
        super().__init__(message=message, code=code, status_code=status_code, details=details)


class IngestionArmorError(GuardrailError):
    """Raised when File Ingestion Armor blocks a hostile, oversized, or malicious file."""

    def __init__(self, message: str, reason: str, details: Optional[Dict[str, Any]] = None) -> None:
        merged_details = {"rejection_reason": reason}
        if details:
            merged_details.update(details)
        super().__init__(
            message=message,
            code=f"ARMOR_REJECTED_{reason.upper()}",
            details=merged_details,
        )


class PathTraversalError(GuardrailError):
    """Raised when a file path contains illegal traversal attempts (e.g. '../')."""

    def __init__(self, message: str = "Path traversal attempt detected.", path: str = "") -> None:
        super().__init__(
            message=message,
            code="PATH_TRAVERSAL_DETECTED",
            details={"path": path},
            status_code=400,
        )


class OllamaError(AppError):
    """Raised when local Ollama inference fails, times out, or returns invalid syntax."""

    def __init__(
        self,
        message: str,
        code: str = "OLLAMA_INFERENCE_ERROR",
        status_code: int = 503,
    ) -> None:
        super().__init__(message=message, code=code, status_code=status_code)


class CloudAPIBlockedError(AppError):
    """Raised when an attempt is made to call a cloud API while in local testing mode."""

    def __init__(
        self,
        message: str = "Cloud API access is disabled during testing. All inference must run on local Ollama.",
    ) -> None:
        super().__init__(message=message, code="CLOUD_API_BLOCKED", status_code=403)


class DBError(AppError):
    """Raised on SQLite database connection or referential integrity errors."""

    def __init__(self, message: str, code: str = "DATABASE_ERROR") -> None:
        super().__init__(message=message, code=code, status_code=500)
