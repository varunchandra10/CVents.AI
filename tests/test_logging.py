"""
test_logging.py — CVents.AI
Unit tests for PII Scrubbing Processor and Structured JSON Logging.
Verifies Acceptance Gate 1.1 requirements.
"""

import io
import json
import logging
from backend.core.logging import (
    JSONLogFormatter,
    PIIFilter,
    scrub_pii,
    scrub_pii_dict,
    setup_logging,
)


def test_scrub_pii_phone_numbers() -> None:
    """Verifies that phone numbers across various formats are scrubbed."""
    # US format
    text1 = "Candidate phone number is (555) 123-4567 in Seattle"
    assert scrub_pii(text1) == "Candidate phone number is [REDACTED] in Seattle"

    # International / Indian format
    text2 = "Contact applicant at +91-9876543210 immediately."
    assert scrub_pii(text2) == "Contact applicant at [REDACTED] immediately."

    # Dot-separated format
    text3 = "Call 555.234.5678 for details"
    assert scrub_pii(text3) == "Call [REDACTED] for details"


def test_scrub_pii_emails() -> None:
    """Verifies that email addresses are redacted."""
    text = "Send confirmation to alex.chen.dev99@gmail.com by tomorrow."
    assert scrub_pii(text) == "Send confirmation to [REDACTED] by tomorrow."


def test_scrub_pii_ssn_and_national_ids() -> None:
    """Verifies that national identification numbers are redacted."""
    ssn_text = "Applicant SSN: 123-45-6789 verified."
    assert scrub_pii(ssn_text) == "Applicant SSN: [REDACTED] verified."

    aadhaar_text = "Identity number: 1234 5678 9012 recorded."
    assert scrub_pii(aadhaar_text) == "Identity number: [REDACTED] recorded."


def test_scrub_nested_structures() -> None:
    """Verifies recursive scrubbing of dictionaries and lists."""
    data = {
        "candidate": "Alex Chen",
        "contacts": ["alex@example.com", "+1-555-987-6543"],
        "metadata": {
            "backup_email": "backup@test.org",
            "score": 95,
        },
    }
    scrubbed = scrub_pii_dict(data)
    assert scrubbed["contacts"] == ["[REDACTED]", "[REDACTED]"]
    assert scrubbed["metadata"]["backup_email"] == "[REDACTED]"
    assert scrubbed["metadata"]["score"] == 95


def test_logging_pii_filter_integration() -> None:
    """
    Acceptance Gate 1.1 Core Requirement:
    Attempting to log a string containing a fake phone number triggers the
    PII scrub processor and replaces it with [REDACTED].
    """
    stream = io.StringIO()
    test_logger = logging.getLogger("test_pii_logger")
    test_logger.setLevel(logging.INFO)
    test_logger.handlers.clear()

    handler = logging.StreamHandler(stream)
    handler.setFormatter(JSONLogFormatter())
    handler.addFilter(PIIFilter())
    test_logger.addHandler(handler)

    # Log a message containing a fake phone number and an email
    test_logger.info("Found candidate phone +1-555-867-5309 and email test@job.com")
    output = stream.getvalue().strip()

    # Parse output as JSON
    parsed = json.loads(output)
    assert parsed["level"] == "INFO"
    assert "+1-555-867-5309" not in parsed["message"]
    assert "test@job.com" not in parsed["message"]
    assert parsed["message"] == "Found candidate phone [REDACTED] and email [REDACTED]"
