"""
test_pii_scrubber.py — CVents.AI
Unit and Contract Tests for PII Detection and Redaction Engine.
Verifies Acceptance Gate 2.3:
- Input containing fake phone number '+91-99999-99999' is redacted to '[PHONE_NUMBER]'.
- Original source document is confirmed unchanged in vault (SHA-256 match).
- PIIRedactionReport lists entity types (e.g. 'phone_number') without storing raw values.
- Comprehensive detection for emails, Aadhaar, PAN, SSN, street addresses, DOB.
- Anonymized Mode toggle allows disabling redaction when explicitly deactivated.
"""

from pathlib import Path
from typing import Generator
import pytest

from backend.ingestion.pii_scrubber import PIIScrubber
from backend.schemas.guardrails import PIIEntityType, PIIRedactionReport


@pytest.fixture
def pii_scrubber() -> PIIScrubber:
    return PIIScrubber(anonymized_mode=True)


@pytest.fixture
def vault_dir() -> Generator[Path, None, None]:
    """Temporary test vault directory."""
    path = Path(__file__).resolve().parent / "_test_vault_tmp"
    path.mkdir(parents=True, exist_ok=True)
    yield path
    # Cleanup files
    for f in path.glob("*"):
        try:
            f.unlink()
        except OSError:
            pass
    try:
        path.rmdir()
    except OSError:
        pass


# ==============================================================================
# 1. Acceptance Gate 2.3 Core Tests
# ==============================================================================

def test_indian_phone_number_redaction(pii_scrubber: PIIScrubber) -> None:
    """
    Acceptance Gate 2.3:
    Input containing fake phone number '+91-99999-99999' is redacted to '[PHONE_NUMBER]' in LLM context.
    """
    text = "Candidate Varun Chandra. Mobile: +91-99999-99999. Bangalore, India."
    redacted_text, report = pii_scrubber.scrub(text, source_doc_id="DOC-2026-001")

    assert "+91-99999-99999" not in redacted_text
    assert "[PHONE_NUMBER]" in redacted_text
    assert PIIEntityType.PHONE_NUMBER in report.entities_detected
    assert report.entity_counts.get("phone_number") == 1
    assert report.total_entities_redacted == 1


def test_vault_immutability_verification(pii_scrubber: PIIScrubber, vault_dir: Path) -> None:
    """
    Acceptance Gate 2.3:
    The original source document in the vault is confirmed 100% unchanged (SHA-256 matches pre-redaction).
    """
    vault_file = vault_dir / "candidate_resume.txt"
    original_content = (
        "John Doe\n"
        "Email: john.doe@example.com\n"
        "Phone: +91-99999-99999\n"
        "Aadhaar: 2345-6789-0123\n"
        "Address: 42 Palm Street, Indiranagar, Bangalore\n"
        "Experience: 5 years in Distributed Systems.\n"
    )
    vault_file.write_text(original_content, encoding="utf-8")

    # Execute scrub with vault immutability verification
    redacted_text, report = pii_scrubber.scrub_and_verify_vault_immutability(
        vault_file_path=vault_file,
        source_doc_id="DOC-VAULT-001",
    )

    # In-memory text has PII redacted
    assert "john.doe@example.com" not in redacted_text
    assert "+91-99999-99999" not in redacted_text
    assert "2345-6789-0123" not in redacted_text
    assert "[EMAIL_ADDRESS]" in redacted_text
    assert "[PHONE_NUMBER]" in redacted_text
    assert "[NATIONAL_ID]" in redacted_text

    # Disk file in vault is completely untouched
    disk_content = vault_file.read_text(encoding="utf-8")
    assert disk_content == original_content


def test_pii_report_never_stores_raw_values(pii_scrubber: PIIScrubber) -> None:
    """
    Acceptance Gate 2.3:
    PIIReport lists entity_types: ['phone_number'] without logging or storing the actual phone number value.
    """
    secret_phone = "+91-99999-99999"
    secret_email = "confidential_ceo@enterprise.com"
    raw_text = f"Contact me at {secret_phone} or email {secret_email}."

    redacted_text, report = pii_scrubber.scrub(raw_text, source_doc_id="DOC-PRIVACY-TEST")

    # Serialize report to JSON / dict to verify no secret values leak into data structure
    report_dict = report.model_dump(mode="json")
    report_json_str = str(report_dict)

    assert secret_phone not in report_json_str
    assert secret_email not in report_json_str
    assert "phone_number" in report_dict["entity_counts"]
    assert "email_address" in report_dict["entity_counts"]
    assert report_dict["total_entities_redacted"] == 2


# ==============================================================================
# 2. Comprehensive Entity Recognizer Tests (US & Indian Identity)
# ==============================================================================

def test_aadhaar_card_redaction(pii_scrubber: PIIScrubber) -> None:
    """Verifies that 12-digit Indian Aadhaar numbers are redacted to [NATIONAL_ID]."""
    text = "Identity Proof (Aadhaar): 4567 8901 2345 attached."
    redacted, report = pii_scrubber.scrub(text)

    assert "4567 8901 2345" not in redacted
    assert "[NATIONAL_ID]" in redacted
    assert PIIEntityType.NATIONAL_ID in report.entities_detected


def test_pan_card_redaction(pii_scrubber: PIIScrubber) -> None:
    """Verifies that 10-char Indian PAN cards are redacted to [NATIONAL_ID]."""
    text = "Tax ID / PAN: ABCDE1234F submitted for background check."
    redacted, report = pii_scrubber.scrub(text)

    assert "ABCDE1234F" not in redacted
    assert "[NATIONAL_ID]" in redacted
    assert PIIEntityType.NATIONAL_ID in report.entities_detected


def test_us_ssn_redaction(pii_scrubber: PIIScrubber) -> None:
    """Verifies that US Social Security Numbers are redacted to [NATIONAL_ID]."""
    text = "US Citizen SSN: 123-45-6789 on tax form."
    redacted, report = pii_scrubber.scrub(text)

    assert "123-45-6789" not in redacted
    assert "[NATIONAL_ID]" in redacted
    assert PIIEntityType.NATIONAL_ID in report.entities_detected


def test_street_address_redaction(pii_scrubber: PIIScrubber) -> None:
    """Verifies that physical street addresses are redacted to [LOCATION_ADDRESS]."""
    text = "Residential Address: 742 Evergreen Terrace, Springfield."
    redacted, report = pii_scrubber.scrub(text)

    assert "742 Evergreen Terrace" not in redacted
    assert "[LOCATION_ADDRESS]" in redacted
    assert PIIEntityType.LOCATION_ADDRESS in report.entities_detected


def test_date_of_birth_redaction(pii_scrubber: PIIScrubber) -> None:
    """Verifies that Date of Birth patterns are redacted to [DATE_OF_BIRTH]."""
    text = "Personal Information: DOB: 14/05/1992, Nationality: Indian."
    redacted, report = pii_scrubber.scrub(text)

    assert "DOB: 14/05/1992" not in redacted
    assert "[DATE_OF_BIRTH]" in redacted
    assert PIIEntityType.DATE_OF_BIRTH in report.entities_detected


# ==============================================================================
# 3. Anonymized Mode Toggle Tests
# ==============================================================================

def test_anonymized_mode_disabled_leaves_text_raw() -> None:
    """Verifies that when anonymized mode is deactivated, text is preserved intact."""
    disabled_scrubber = PIIScrubber(anonymized_mode=False)
    raw_text = "Call me at +91-99999-99999 or email test@gmail.com."

    text_out, report = disabled_scrubber.scrub(raw_text)

    assert text_out == raw_text
    assert report.total_entities_redacted == 0
    assert report.anonymized_mode_active is False
    assert len(report.entities_detected) == 0
