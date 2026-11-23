"""
source_documents.py — CareerForge AI
Schema: SourceDocument, ExtractionWarning, ExtractionResult.

A SourceDocument is the original, immutable file the user imported.
It is NEVER modified after ingestion. All facts are extracted FROM it
into EvidenceNodes, but the source file and its metadata are preserved forever.

The SHA-256 hash is used for:
  1. Duplicate detection (same hash = same file, skip re-processing).
  2. Tamper evidence (hash mismatch on re-read = file was modified externally).

Dependency graph position: ROOT (no internal schema imports)
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class DocumentFileType(str, Enum):
    """Supported ingestion file formats."""

    PDF = "pdf"
    DOCX = "docx"
    MARKDOWN = "markdown"
    TXT = "txt"
    IMAGE = "image"       # Scanned image; requires OCR path


class IngestionStatus(str, Enum):
    """
    Lifecycle of a source document through the ingestion pipeline.

    PENDING       — Queued, not yet processed.
    SANITIZING    — File armor checks in progress.
    EXTRACTING    — Text and fact extraction in progress.
    COMPLETED     — All facts extracted; evidence nodes created.
    NEEDS_REVIEW  — Extraction completed but items require user confirmation.
    REJECTED      — File armor or injection scrubber blocked the file.
    FAILED        — Unexpected extraction error; see extraction_warnings.
    DUPLICATE     — SHA-256 matches an already-ingested document.
    """

    PENDING = "pending"
    SANITIZING = "sanitizing"
    EXTRACTING = "extracting"
    COMPLETED = "completed"
    NEEDS_REVIEW = "needs_review"
    REJECTED = "rejected"
    FAILED = "failed"
    DUPLICATE = "duplicate"


class WarningSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class RejectionReason(str, Enum):
    """Why the File Ingestion Armor rejected a document."""

    MAGIC_BYTE_MISMATCH = "magic_byte_mismatch"
    ACTIVE_CONTENT_DETECTED = "active_content_detected"   # PDF JS / DOCX macros
    DECOMPRESSION_BOMB = "decompression_bomb"
    PATH_TRAVERSAL = "path_traversal"
    FILE_TOO_LARGE = "file_too_large"
    UNSUPPORTED_FORMAT = "unsupported_format"
    INJECTION_SUSPECTED = "injection_suspected"
    CORRUPT_FILE = "corrupt_file"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class ExtractionWarning(BaseModel):
    """
    A non-fatal issue encountered during text extraction or fact extraction.
    Warnings do not stop the pipeline — they are reported to the user for awareness.
    """

    model_config = ConfigDict(strict=True)

    severity: WarningSeverity
    code: str = Field(
        description="Machine-readable warning code, e.g. 'DOUBLE_COLUMN_DETECTED'",
        pattern=r"^[A-Z_]+$",
    )
    message: str = Field(
        max_length=500,
        description="Human-readable explanation. Must NOT contain document content or PII.",
    )
    page_number: int | None = Field(default=None, ge=1)


class SourceDocument(BaseModel):
    """
    An immutable record of a file imported by the user.

    Security notes:
        - file_path is stored as a string to avoid Path serialization issues,
          but always validated as an absolute path at creation time.
        - sha256_hash is stored in lowercase hex (64 chars).
        - raw text is stored server-side only; this model carries metadata.
          Full text retrieval uses a separate service call, never this model.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(
        pattern=r"^SRC-\d{4}-\d{4}$",
        description="Unique source document ID in format SRC-YYYY-NNNN",
    )
    file_name: str = Field(
        min_length=1,
        max_length=255,
        description="Original file name as provided by the user.",
    )
    file_path: str = Field(
        description="Absolute path on the local machine. Validated against path traversal.",
    )
    file_type: DocumentFileType
    file_size_bytes: int = Field(
        ge=1,
        le=52_428_800,              # 50 MB hard limit
        description="File size in bytes. Enforced by armor before parsing.",
    )
    sha256_hash: str = Field(
        pattern=r"^[a-f0-9]{64}$",
        description="Lowercase SHA-256 hex digest of the raw file bytes.",
    )
    ingestion_status: IngestionStatus = IngestionStatus.PENDING
    rejection_reason: RejectionReason | None = None
    page_count: int | None = Field(default=None, ge=1)
    extracted_text_length: int | None = Field(
        default=None,
        ge=0,
        description="Character count of normalized extracted text. None until extraction completes.",
    )
    evidence_node_count: int = Field(
        default=0,
        ge=0,
        description="Number of EvidenceNodes created from this document.",
    )
    extraction_warnings: list[ExtractionWarning] = Field(default_factory=list)
    ocr_applied: bool = Field(
        default=False,
        description="True if Tesseract OCR was used for this document.",
    )
    ingested_at: datetime
    extraction_completed_at: datetime | None = None

    @field_validator("file_path")
    @classmethod
    def validate_no_traversal(cls, v: str) -> str:
        p = Path(v)
        if not p.is_absolute():
            raise ValueError(f"file_path must be absolute. Got: {v!r}")
        # Resolve and check the path does not escape via symlinks or ../
        try:
            resolved = p.resolve()
        except (OSError, ValueError) as exc:
            raise ValueError(f"file_path could not be resolved: {exc}") from exc
        if ".." in p.parts:
            raise ValueError("file_path must not contain '..' components.")
        return str(resolved)


class SourceDocumentCreate(BaseModel):
    """Input payload for registering a new source document before ingestion begins."""

    model_config = ConfigDict(strict=True)

    file_name: str = Field(min_length=1, max_length=255)
    file_path: str
    file_type: DocumentFileType
    file_size_bytes: int = Field(ge=1, le=52_428_800)
    sha256_hash: str = Field(pattern=r"^[a-f0-9]{64}$")

    @field_validator("file_path")
    @classmethod
    def validate_no_traversal(cls, v: str) -> str:
        p = Path(v)
        if not p.is_absolute():
            raise ValueError(f"file_path must be absolute. Got: {v!r}")
        if ".." in p.parts:
            raise ValueError("file_path must not contain '..' components.")
        return str(p.resolve())


class ExtractionResult(BaseModel):
    """
    The final outcome of running the full extraction pipeline on a SourceDocument.
    Returned by the ingestion service after all stages complete.
    """

    model_config = ConfigDict(strict=True)

    source_doc_id: str
    ingestion_status: IngestionStatus
    rejection_reason: RejectionReason | None = None
    evidence_nodes_created: int = Field(ge=0)
    items_needs_review: int = Field(ge=0)
    items_verified: int = Field(ge=0)
    warnings: list[ExtractionWarning] = Field(default_factory=list)
    duration_ms: int = Field(ge=0, description="Total pipeline wall-clock time in milliseconds.")
    llm_tokens_used: int = Field(
        default=0,
        ge=0,
        description="Total prompt + completion tokens consumed across all LLM calls for this document.",
    )
