"""
guardrails.py — CareerForge AI
Schema: All pre-flight, in-flight, and post-flight guardrail result types.

This module defines the data contracts for every safety check in the system.
Guardrail results are:
  1. Returned by each guardrail service to the orchestrator.
  2. Stored in the database for auditability.
  3. Surfaced to the user when a check fails.

Three temporal layers (defined in Blueprint Section 4):

  PRE-FLIGHT (before LLM is called):
      ArmorResult         — File Ingestion Armor (magic bytes, decompression, active content)
      InjectionScanResult — Indirect Prompt Injection Scrubber
      PIIRedactionReport  — PII Detection & Redaction Engine

  IN-FLIGHT (during LLM execution):
      SchemaRepairResult  — GBNF grammar failure and repair loop tracking

  POST-FLIGHT (after LLM output is received):
      AtomicClaim         — Decomposed claim from a generated bullet
      EntailmentResult    — NLI cross-encoder result for one (claim, evidence) pair
      ATSCheckItem        — One specific ATS linter check result
      ATSCheckResult      — Aggregate of all ATS linter checks for one document
      GroundednessReport  — Aggregate entailment results for one document

PII rule: These result schemas must NEVER store the actual PII values detected.
They store entity types and counts only.

Dependency graph position: imports from evidence.py only.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.schemas.evidence import ClaimType
from backend.schemas.source_documents import RejectionReason, WarningSeverity


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class InjectionSeverity(str, Enum):
    """
    How confident the scrubber is that an injection attempt was detected.
    SUSPECTED → human is warned, processing halted.
    CONFIRMED → hard reject, logged as security event.
    """

    CLEAN = "clean"
    LOW_RISK = "low_risk"       # Borderline pattern detected; proceeding with caution
    SUSPECTED = "suspected"     # Clear injection signature; processing halted
    CONFIRMED = "confirmed"     # Canary token leaked or high-confidence pattern


class EntailmentLabel(str, Enum):
    """
    The NLI classification output for a (hypothesis, premise) pair.
    Produced by the local cross-encoder (cross-encoder/nli-MiniLM2-L6-H768).
    """

    ENTAILMENT = "entailment"       # Premise logically supports hypothesis → claim is valid
    NEUTRAL = "neutral"             # Premise neither supports nor contradicts → unverified
    CONTRADICTION = "contradiction" # Premise contradicts hypothesis → possible hallucination


class PIIEntityType(str, Enum):
    """
    Types of PII that the Presidio-based detector recognizes.
    Stored in redaction reports; actual values are NEVER stored.
    """

    PERSON_NAME = "person_name"
    EMAIL_ADDRESS = "email_address"
    PHONE_NUMBER = "phone_number"
    LOCATION_ADDRESS = "location_address"
    NATIONAL_ID = "national_id"         # Aadhaar, SSN, PAN, etc.
    DATE_OF_BIRTH = "date_of_birth"
    FINANCIAL_ACCOUNT = "financial_account"
    URL = "url"                          # Personal website (sometimes PII)
    OTHER = "other"


class ATSCheckCode(str, Enum):
    """Machine-readable codes for each individual ATS linter check."""

    TEXT_EXTRACTABLE = "text_extractable"           # 100% text in PDF text stream
    SECTION_ORDER_VALID = "section_order_valid"     # Headings in expected sequence
    NO_CONTENT_IN_TABLES = "no_content_in_tables"  # Core content not trapped in tables
    NO_HEADER_FOOTER_CONTENT = "no_header_footer"  # Critical info not in page header/footer
    DATE_FORMAT_CONSISTENT = "date_format"          # All dates in Month YYYY or YYYY format
    LINKS_FULLY_QUALIFIED = "links_qualified"       # All links start with https://
    FILE_SIZE_ACCEPTABLE = "file_size"              # PDF <= 500 KB
    NO_SPECIAL_CHARACTERS = "no_special_chars"      # No non-standard Unicode in section names
    READING_ORDER_CORRECT = "reading_order"         # Text extraction order matches visual order


# ---------------------------------------------------------------------------
# PRE-FLIGHT guardrail result models
# ---------------------------------------------------------------------------


class ArmorResult(BaseModel):
    """
    Result of running the File Ingestion Armor on a candidate file.
    Returned before any text extraction or LLM call.
    """

    model_config = ConfigDict(strict=True)

    source_doc_id: str
    file_name: str = Field(max_length=255)
    passed: bool
    rejection_reason: RejectionReason | None = None
    rejection_detail: str | None = Field(
        default=None,
        max_length=500,
        description="Human-readable explanation of why the file was rejected.",
    )
    file_size_bytes: int = Field(ge=0)
    detected_mime_type: str | None = Field(default=None, max_length=100)
    declared_extension: str | None = Field(default=None, max_length=10)
    magic_byte_matched: bool = Field(
        default=False,
        description="True if the declared extension matches the detected MIME type.",
    )
    active_content_found: bool = Field(
        default=False,
        description="True if PDF JavaScript or DOCX macro content was detected.",
    )
    is_duplicate: bool = False
    duplicate_of_doc_id: str | None = None
    checked_at: datetime
    duration_ms: int = Field(ge=0)


class InjectionScanResult(BaseModel):
    """
    Result of running the Indirect Prompt Injection Scrubber on a text payload.
    Applied to job descriptions, cover letter inputs, and any user-supplied free text.
    """

    model_config = ConfigDict(strict=True)

    payload_id: str = Field(description="ID of the job/document/text being scanned.")
    payload_type: str = Field(
        pattern=r"^(job_description|source_document_text|user_text)$",
    )
    severity: InjectionSeverity
    passed: bool = Field(description="True if severity is CLEAN or LOW_RISK.")
    patterns_matched: list[str] = Field(
        default_factory=list,
        max_length=20,
        description=(
            "Sanitized pattern identifiers that triggered the scan "
            "(e.g., 'IGNORE_PREVIOUS_INSTRUCTIONS'). "
            "NEVER the actual matched text from the payload."
        ),
    )
    canary_token_leaked: bool = Field(
        default=False,
        description="True if the canary token appeared in the LLM output at an unexpected position.",
    )
    text_length_chars: int = Field(ge=0)
    scanned_at: datetime
    duration_ms: int = Field(ge=0)

    @model_validator(mode="after")
    def passed_matches_severity(self) -> "InjectionScanResult":
        safe_severities = {InjectionSeverity.CLEAN, InjectionSeverity.LOW_RISK}
        if self.passed and self.severity not in safe_severities:
            raise ValueError(
                f"InjectionScanResult.passed=True is inconsistent with severity={self.severity}. "
                "SUSPECTED and CONFIRMED severities must have passed=False."
            )
        if not self.passed and self.severity in safe_severities:
            raise ValueError(
                f"InjectionScanResult.passed=False is inconsistent with severity={self.severity}. "
                "CLEAN and LOW_RISK severities must have passed=True."
            )
        return self


class PIIRedactionReport(BaseModel):
    """
    Report from the Presidio-based PII detection and redaction pipeline.

    Privacy guarantee: This report stores ONLY entity types and counts.
    The actual PII values (names, phone numbers, addresses) are NEVER stored
    in any report, log, or database record.
    """

    model_config = ConfigDict(strict=True)

    source_doc_id: str
    entities_detected: list[PIIEntityType] = Field(
        default_factory=list,
        description="Types of PII found. Actual values are NOT stored anywhere.",
    )
    entity_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Count per entity type (e.g., {'phone_number': 2, 'email_address': 1}).",
    )
    total_entities_redacted: int = Field(ge=0)
    anonymized_mode_active: bool = Field(
        default=False,
        description="True if the user has enabled anonymized export mode in settings.",
    )
    redaction_applied_to_llm_context: bool = Field(
        default=True,
        description=(
            "Always True — redaction is ALWAYS applied before LLM context. "
            "Original source files are never modified."
        ),
    )
    scanned_at: datetime
    duration_ms: int = Field(ge=0)


# ---------------------------------------------------------------------------
# IN-FLIGHT guardrail result models
# ---------------------------------------------------------------------------


class SchemaRepairResult(BaseModel):
    """
    Tracks whether the GBNF grammar constraint prevented a schema failure,
    or whether a repair retry was needed.

    Schema failure rate target: <= 2% across all LLM inferences.
    """

    model_config = ConfigDict(strict=True)

    run_id: str
    stage_id: str
    inference_number: int = Field(ge=1, description="1-indexed call number within the stage.")
    gbnf_grammar_applied: bool = Field(
        default=True,
        description="Should always be True. If False, a code path skipped grammar constraints.",
    )
    initial_parse_succeeded: bool
    repair_attempted: bool = False
    repair_succeeded: bool | None = None
    retry_count: int = Field(default=0, ge=0, le=5)
    model_used: str = Field(max_length=100)
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)
    duration_ms: int = Field(ge=0)
    recorded_at: datetime


# ---------------------------------------------------------------------------
# POST-FLIGHT guardrail result models
# ---------------------------------------------------------------------------


class AtomicClaim(BaseModel):
    """
    A single atomic claim decomposed from a generated bullet point.
    Each claim is verified independently by the EntailmentChecker.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^CLM-\d{4}-\d{6}$")
    bullet_id: str = Field(description="FK → BulletPoint.id or CoverLetterPayload.id")
    claim_text: str = Field(
        min_length=5,
        max_length=300,
        description="The isolated atomic claim as a natural language sentence.",
    )
    claim_type: ClaimType
    is_metric_claim: bool = Field(
        default=False,
        description="True if this claim contains a quantitative assertion.",
    )
    candidate_evidence_id: str = Field(
        description="The EvidenceNode ID proposed as the support for this claim.",
    )


class EntailmentResult(BaseModel):
    """
    The NLI cross-encoder classification for one (AtomicClaim, EvidenceNode) pair.

    The cross-encoder model used is: cross-encoder/nli-MiniLM2-L6-H768 (ONNX).
    Runs on CPU; average latency ~20ms per pair.

    Threshold rule (enforced by ValidationOrchestrator):
        - entailment_probability >= 0.85 → PASS. Bullet included in document.
        - entailment_probability < 0.85  → QUARANTINE. Bullet removed; re-draft triggered.
        - label == CONTRADICTION → HARD REJECT. Logged as potential hallucination.
    """

    model_config = ConfigDict(strict=True)

    claim_id: str = Field(pattern=r"^CLM-\d{4}-\d{6}$")
    evidence_id: str
    label: EntailmentLabel
    entailment_probability: float = Field(ge=0.0, le=1.0)
    neutral_probability: float = Field(ge=0.0, le=1.0)
    contradiction_probability: float = Field(ge=0.0, le=1.0)
    passed_threshold: bool = Field(
        description="True if entailment_probability >= 0.85 and label != CONTRADICTION.",
    )
    threshold_used: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="The threshold applied. Stored for auditability if threshold changes.",
    )
    model_id: str = Field(
        default="cross-encoder/nli-MiniLM2-L6-H768",
        description="The NLI model identifier used.",
    )
    inference_duration_ms: int = Field(ge=0)
    checked_at: datetime

    @model_validator(mode="after")
    def probabilities_sum_to_one(self) -> "EntailmentResult":
        total = self.entailment_probability + self.neutral_probability + self.contradiction_probability
        if abs(total - 1.0) > 0.02:  # Allow small floating-point tolerance
            raise ValueError(
                f"NLI probabilities must sum to ~1.0. Got: "
                f"{self.entailment_probability:.3f} + {self.neutral_probability:.3f} + "
                f"{self.contradiction_probability:.3f} = {total:.3f}"
            )
        return self

    @model_validator(mode="after")
    def passed_threshold_consistent(self) -> "EntailmentResult":
        expected_pass = (
            self.entailment_probability >= self.threshold_used
            and self.label != EntailmentLabel.CONTRADICTION
        )
        if self.passed_threshold != expected_pass:
            raise ValueError(
                f"passed_threshold={self.passed_threshold} is inconsistent with "
                f"entailment_probability={self.entailment_probability:.3f} "
                f"and label={self.label}. "
                f"Expected passed_threshold={expected_pass}."
            )
        return self


class ATSCheckItem(BaseModel):
    """Result for a single ATS linter check."""

    model_config = ConfigDict(strict=True)

    check_code: ATSCheckCode
    passed: bool
    severity: WarningSeverity = Field(
        description="ERROR = document should not be exported. WARNING = advisory only.",
    )
    message: str = Field(
        max_length=500,
        description="Human-readable explanation if check failed.",
    )
    page_reference: int | None = Field(
        default=None,
        ge=1,
        description="Page number where the issue was detected, if applicable.",
    )


class ATSCheckResult(BaseModel):
    """
    Aggregate result of running all ATS linter checks on one generated document.
    Produced by the ATSLinter service in Phase 5.
    """

    model_config = ConfigDict(strict=True)

    document_version_id: str
    artifact_type: str = Field(
        pattern=r"^(resume|cover_letter)$",
        description="Only resumes and cover letters go through ATS linting.",
    )
    output_format: str = Field(pattern=r"^(pdf|docx)$")
    checks: list[ATSCheckItem] = Field(
        min_length=1,
        description="All individual check results.",
    )
    total_checks: int = Field(ge=1)
    passed_checks: int = Field(ge=0)
    failed_error_checks: int = Field(
        ge=0,
        description="Checks that failed with severity=ERROR. These block export.",
    )
    failed_warning_checks: int = Field(
        ge=0,
        description="Checks that failed with severity=WARNING. These are advisory only.",
    )
    overall_passed: bool = Field(
        description="True only if failed_error_checks == 0.",
    )
    compliance_score_pct: float = Field(
        ge=0.0,
        le=100.0,
        description="passed_checks / total_checks * 100.",
    )
    file_size_bytes: int = Field(ge=0)
    checked_at: datetime
    duration_ms: int = Field(ge=0)

    @model_validator(mode="after")
    def overall_passed_consistent(self) -> "ATSCheckResult":
        if self.overall_passed and self.failed_error_checks > 0:
            raise ValueError(
                f"overall_passed=True but failed_error_checks={self.failed_error_checks}. "
                "Overall pass requires zero ERROR-severity failures."
            )
        if not self.overall_passed and self.failed_error_checks == 0:
            raise ValueError(
                "overall_passed=False but failed_error_checks=0. "
                "If no ERROR checks failed, overall_passed must be True."
            )
        return self

    @model_validator(mode="after")
    def compliance_score_consistent(self) -> "ATSCheckResult":
        expected_score = round(self.passed_checks / self.total_checks * 100, 1)
        if abs(self.compliance_score_pct - expected_score) > 0.5:
            raise ValueError(
                f"compliance_score_pct={self.compliance_score_pct} is inconsistent with "
                f"passed_checks={self.passed_checks} / total_checks={self.total_checks}. "
                f"Expected: {expected_score}."
            )
        return self


class GroundednessReport(BaseModel):
    """
    The aggregate NLI entailment result for an entire generated document
    (resume, cover letter, or LinkedIn content).

    The minimum_entailment_score is the worst-case claim score —
    this is what matters for the approval gate, NOT the average.
    """

    model_config = ConfigDict(strict=True)

    document_id: str = Field(description="FK → ResumePayload.id, CoverLetterPayload.id, etc.")
    total_claims_checked: int = Field(ge=0)
    claims_passed: int = Field(ge=0)
    claims_quarantined: int = Field(ge=0)
    claims_contradicted: int = Field(
        ge=0,
        description="Claims where the NLI label was CONTRADICTION — potential hallucinations.",
    )
    minimum_entailment_score: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Minimum entailment_probability across ALL checked claims. "
            "This is the value compared against the 0.85 approval threshold. "
            "1.0 means all claims passed perfectly."
        ),
    )
    average_entailment_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Average entailment score across all claims. For informational purposes.",
    )
    overall_passed: bool = Field(
        description=(
            "True if claims_quarantined == 0 AND claims_contradicted == 0 "
            "AND minimum_entailment_score >= 0.85."
        ),
    )
    retry_triggered: bool = Field(
        default=False,
        description="True if at least one re-draft retry was triggered due to entailment failures.",
    )
    retry_count: int = Field(default=0, ge=0, le=2)
    escalated_to_hitl: bool = Field(
        default=False,
        description="True if max retries exhausted and quarantined bullets were sent to user review.",
    )
    checked_at: datetime
    duration_ms: int = Field(ge=0)

    @model_validator(mode="after")
    def claims_counts_consistent(self) -> "GroundednessReport":
        total_accounted = self.claims_passed + self.claims_quarantined + self.claims_contradicted
        if total_accounted != self.total_claims_checked:
            raise ValueError(
                f"claims_passed ({self.claims_passed}) + claims_quarantined ({self.claims_quarantined}) "
                f"+ claims_contradicted ({self.claims_contradicted}) = {total_accounted} "
                f"does not equal total_claims_checked ({self.total_claims_checked})."
            )
        return self

    @model_validator(mode="after")
    def overall_passed_consistent(self) -> "GroundednessReport":
        threshold = 0.85
        expected = (
            self.claims_quarantined == 0
            and self.claims_contradicted == 0
            and self.minimum_entailment_score >= threshold
        )
        if self.overall_passed != expected:
            raise ValueError(
                f"overall_passed={self.overall_passed} is inconsistent with the check results. "
                f"Expected overall_passed={expected} given: "
                f"quarantined={self.claims_quarantined}, "
                f"contradicted={self.claims_contradicted}, "
                f"min_score={self.minimum_entailment_score:.3f} (threshold={threshold})."
            )
        return self
