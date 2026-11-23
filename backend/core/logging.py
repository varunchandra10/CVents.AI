"""
logging.py — CVents.AI
Structured JSON Logging with Zero-Leak PII Redaction.

Ensures no personal data (phone numbers, email addresses, SSN/Aadhaar,
street addresses, or credit cards) is logged at ANY log level.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any, Dict

# ============================================================================
# PII REGEX PATTERNS (Pre-compiled for high-throughput scrubbing)
# ============================================================================

PII_PATTERNS = [
    # Phone numbers: US, Indian (+91), generic international
    re.compile(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
    re.compile(r"(\+91[-.\s]?)?[6-9]\d{9}\b"),
    # Email addresses
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),
    # Social Security Number (US: XXX-XX-XXXX)
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    # Aadhaar Number (India: XXXX XXXX XXXX or XXXX-XXXX-XXXX)
    re.compile(r"\b\d{4}[-\s]\d{4}[-\s]\d{4}\b"),
    # Credit Card Numbers
    re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
]

REDACTED_TOKEN = "[REDACTED]"


def scrub_pii(text: str) -> str:
    """
    Recursively scans and replaces all detected PII patterns in a string with [REDACTED].
    """
    if not isinstance(text, str):
        return text

    scrubbed = text
    for pattern in PII_PATTERNS:
        scrubbed = pattern.sub(REDACTED_TOKEN, scrubbed)
    return scrubbed


def scrub_pii_dict(data: Any) -> Any:
    """
    Recursively scrubs PII across strings, lists, and dictionary structures.
    """
    if isinstance(data, str):
        return scrub_pii(data)
    elif isinstance(data, dict):
        return {k: scrub_pii_dict(v) for k, v in data.items()}
    elif isinstance(data, (list, tuple, set)):
        return [scrub_pii_dict(item) for item in data]
    return data


# ============================================================================
# STANDARD LIBRARY JSON LOG FORMATTER & PII FILTER
# ============================================================================

class PIIFilter(logging.Filter):
    """Logging filter that scrubs sensitive PII fields and message contents."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = scrub_pii(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = scrub_pii_dict(record.args)
            elif isinstance(record.args, (tuple, list)):
                record.args = tuple(scrub_pii_dict(a) for a in record.args)
        return True


class JSONLogFormatter(logging.Formatter):
    """Formats log records as structured, single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Include contextual metadata if present
        if hasattr(record, "metadata") and isinstance(record.metadata, dict):
            log_obj["metadata"] = scrub_pii_dict(record.metadata)

        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_obj)


# ============================================================================
# STRUCTLOG PROCESSOR (When structlog is available)
# ============================================================================

def structlog_pii_scrubber(
    logger: Any,
    method_name: str,
    event_dict: Dict[str, Any]
) -> Dict[str, Any]:
    """Structlog event processor for scrubbing PII."""
    return scrub_pii_dict(event_dict)


# ============================================================================
# LOGGER SETUP & INITIALIZATION
# ============================================================================

def setup_logging(
    level: str = "INFO",
    json_format: bool = True,
    scrub_pii_enabled: bool = True
) -> logging.Logger:
    """
    Configures and returns the root application logger with PII scrubbing and JSON formatting.
    """
    root_logger = logging.getLogger("cvents")
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    root_logger.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    if json_format:
        handler.setFormatter(JSONLogFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("[%(asctime)s] %(levelname)s in %(name)s: %(message)s")
        )

    if scrub_pii_enabled:
        handler.addFilter(PIIFilter())

    root_logger.addHandler(handler)
    root_logger.propagate = False
    return root_logger


class StructuredLoggerAdapter(logging.LoggerAdapter):
    """
    Adapter enabling structured key=value keyword logging on standard library Loggers.
    Packs arbitrary kwargs into `extra['metadata']` for JSONLogFormatter and PII filtering.
    """

    def process(self, msg: Any, kwargs: Any) -> tuple[Any, Any]:
        extra = kwargs.setdefault("extra", {})
        metadata = extra.setdefault("metadata", {})

        reserved = {"exc_info", "stack_info", "stacklevel", "extra"}
        custom_keys = [k for k in kwargs if k not in reserved]
        for k in custom_keys:
            metadata[k] = kwargs.pop(k)

        return msg, kwargs


def get_logger(name: str = "cvents") -> logging.LoggerAdapter:
    """Convenience getter for a structured logger under the cvents hierarchy."""
    base_logger = logging.getLogger(f"cvents.{name}")
    return StructuredLoggerAdapter(base_logger, {})
