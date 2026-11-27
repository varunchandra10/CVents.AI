"""
armor.py — CVents.AI
File Ingestion Armor (Pre-Flight Guardrail Layer).
Performs multi-layered threat mitigation before any document parsing occurs:
1. Path Traversal Guard
2. Magic Byte & Extension Matching
3. SHA-256 Fingerprint & Duplicate Detection
4. PDF Active Content (JavaScript) Stripping / Rejection
5. DOCX Macro Rejection & Decompression Bomb Guard
"""

from enum import Enum
import hashlib
from pathlib import Path
import re
from typing import Any, Dict, Sequence, Set, Tuple
import pymupdf
from pydantic import BaseModel, Field

from backend.core.config import get_settings
from backend.core.exceptions import IngestionArmorError, PathTraversalError
from backend.core.logging import get_logger
from backend.ingestion.decompression import DecompressionBombGuard
from backend.ingestion.magic_bytes import (
    FORBIDDEN_MACRO_EXTENSIONS,
    SUPPORTED_EXTENSIONS,
    check_magic_bytes,
)

logger = get_logger("cvents.ingestion.armor")


class ArmorDecision(str, Enum):
    """Outcome of pre-flight file ingestion armor check."""

    PASSED = "passed"
    REJECTED = "rejected"
    DUPLICATE_DETECTED = "duplicate_detected"


class ArmorResult(BaseModel):
    """Structured report returned by FileIngestionArmor."""

    decision: ArmorDecision
    sha256_hash: str
    file_size_bytes: int
    file_type: str
    rejection_reason: str | None = None
    details: Dict[str, Any] = Field(default_factory=dict)

    @property
    def is_safe(self) -> bool:
        return self.decision == ArmorDecision.PASSED


class FileIngestionArmor:
    """
    Pre-flight security boundary for all ingested career documents.
    Prevents injection, execution, decompression bombs, and path traversal attacks.
    """

    def __init__(self, max_file_size_mb: int | None = None) -> None:
        settings = get_settings()
        self.max_file_size_bytes = (max_file_size_mb or settings.max_file_size_mb) * 1024 * 1024

    def check(
        self,
        file_path: Path | str,
        declared_filename: str | None = None,
        allowed_base_dir: Path | None = None,
        existing_hashes: Set[str] | Sequence[str] | None = None,
    ) -> ArmorResult:
        """
        Executes complete pre-flight armor check.
        Raises PathTraversalError if traversal attempts are detected.
        Returns ArmorResult with decision: PASSED, REJECTED, or DUPLICATE_DETECTED.
        """
        # ======================================================================
        # 1. Path Traversal Guard
        # ======================================================================
        path_str = str(file_path)
        if declared_filename:
            self._validate_no_path_traversal(declared_filename)
        self._validate_no_path_traversal(path_str)

        path_obj = Path(file_path)
        if allowed_base_dir:
            try:
                resolved = path_obj.resolve()
                allowed_resolved = allowed_base_dir.resolve()
                resolved.relative_to(allowed_resolved)
            except ValueError:
                raise PathTraversalError(
                    f"Path '{path_obj}' escapes allowed directory '{allowed_base_dir}'",
                    path=path_str,
                )

        # ======================================================================
        # 2. Extension & Forbidden Macro Check
        # ======================================================================
        ext = Path(declared_filename or path_obj).suffix.lower()
        if not ext:
            return ArmorResult(
                decision=ArmorDecision.REJECTED,
                sha256_hash="",
                file_size_bytes=0,
                file_type="",
                rejection_reason="missing_file_extension",
            )

        if ext in FORBIDDEN_MACRO_EXTENSIONS:
            return ArmorResult(
                decision=ArmorDecision.REJECTED,
                sha256_hash="",
                file_size_bytes=0,
                file_type=ext,
                rejection_reason="forbidden_macro_extension",
                details={"extension": ext},
            )

        if ext not in SUPPORTED_EXTENSIONS:
            return ArmorResult(
                decision=ArmorDecision.REJECTED,
                sha256_hash="",
                file_size_bytes=0,
                file_type=ext,
                rejection_reason=f"unsupported_extension_{ext}",
            )

        # ======================================================================
        # 3. File Existence & Size Checks
        # ======================================================================
        if not path_obj.exists() or not path_obj.is_file():
            raise FileNotFoundError(f"File not found for ingestion armor check: {path_obj}")

        file_size = path_obj.stat().st_size
        if file_size == 0:
            return ArmorResult(
                decision=ArmorDecision.REJECTED,
                sha256_hash="",
                file_size_bytes=0,
                file_type=ext,
                rejection_reason="empty_file",
            )

        if file_size > self.max_file_size_bytes:
            return ArmorResult(
                decision=ArmorDecision.REJECTED,
                sha256_hash="",
                file_size_bytes=file_size,
                file_type=ext,
                rejection_reason="file_size_exceeded",
                details={
                    "file_size": file_size,
                    "max_allowed": self.max_file_size_bytes,
                },
            )

        # ======================================================================
        # 4. SHA-256 Fingerprint & Duplicate Detection
        # ======================================================================
        sha256 = self.compute_sha256(path_obj)
        if existing_hashes and sha256 in existing_hashes:
            logger.info("duplicate_document_detected", sha256=sha256)
            return ArmorResult(
                decision=ArmorDecision.DUPLICATE_DETECTED,
                sha256_hash=sha256,
                file_size_bytes=file_size,
                file_type=ext,
                rejection_reason="duplicate_detected",
                details={"sha256": sha256},
            )

        # ======================================================================
        # 5. Magic Byte Validation
        # ======================================================================
        with open(path_obj, "rb") as f:
            header_bytes = f.read(4096)

        is_valid_magic, magic_reason = check_magic_bytes(header_bytes, ext)
        if not is_valid_magic:
            logger.warning("magic_byte_mismatch", ext=ext, reason=magic_reason)
            return ArmorResult(
                decision=ArmorDecision.REJECTED,
                sha256_hash=sha256,
                file_size_bytes=file_size,
                file_type=ext,
                rejection_reason="magic_byte_mismatch",
                details={"reason": magic_reason},
            )

        # ======================================================================
        # 6. Deep Format Inspection (PDF JavaScript & DOCX Bombs)
        # ======================================================================
        if ext == ".pdf":
            pdf_check, pdf_reason, pdf_details = self._inspect_pdf(path_obj, header_bytes)
            if not pdf_check:
                return ArmorResult(
                    decision=ArmorDecision.REJECTED,
                    sha256_hash=sha256,
                    file_size_bytes=file_size,
                    file_type=ext,
                    rejection_reason=pdf_reason,
                    details=pdf_details,
                )

        elif ext == ".docx":
            zip_safe, zip_reason, zip_details = DecompressionBombGuard.inspect_zip(path_obj)
            if not zip_safe:
                return ArmorResult(
                    decision=ArmorDecision.REJECTED,
                    sha256_hash=sha256,
                    file_size_bytes=file_size,
                    file_type=ext,
                    rejection_reason=zip_reason,
                    details=zip_details,
                )

        # All pre-flight armor checks passed
        return ArmorResult(
            decision=ArmorDecision.PASSED,
            sha256_hash=sha256,
            file_size_bytes=file_size,
            file_type=ext,
            details={"status": "clean"},
        )

    @staticmethod
    def compute_sha256(file_path: Path) -> str:
        """Computes SHA-256 hash across streaming 64 KB blocks."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    @staticmethod
    def _validate_no_path_traversal(path_str: str) -> None:
        """Rejects paths containing traversal tokens (e.g. '../', '..\\')."""
        normalized = path_str.replace("\\", "/")
        if "/../" in normalized or normalized.startswith("../") or normalized.endswith("/..") or normalized == "..":
            raise PathTraversalError(
                f"Path traversal sequence detected in '{path_str}'",
                path=path_str,
            )

    @staticmethod
    def _inspect_pdf(file_path: Path, header_bytes: bytes) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Inspects PDF documents for active content (JavaScript, Launch, Embedded Files).
        Acceptance Gate 2.1: PDF containing << /JavaScript "..." >> is rejected.
        """
        # Fast byte check for common active content tags
        active_tags = [
            b"/JavaScript",
            b"/JS",
            b"/Launch",
            b"/SubmitForm",
            b"/ImportData",
            b"/RichMedia",
        ]

        with open(file_path, "rb") as f:
            content = f.read()

        for tag in active_tags:
            if tag in content:
                logger.warning("pdf_active_content_detected", tag=tag.decode("ascii", errors="ignore"))
                return False, "active_content_detected", {
                    "detected_tag": tag.decode("ascii", errors="ignore"),
                    "threat": "Embedded active script/executable action in PDF",
                }

        # PyMuPDF deep document inspection
        try:
            doc = pymupdf.open(file_path)
            if doc.is_encrypted and not doc.authenticate(""):
                return False, "encrypted_pdf_unsupported", {"reason": "PDF is encrypted with password"}

            # Check for embedded files
            if doc.embfile_count() > 0:
                return False, "active_content_detected", {
                    "reason": f"PDF contains {doc.embfile_count()} embedded file attachment(s)"
                }

            doc.close()
        except Exception as exc:
            logger.error("pymupdf_open_failed", error=str(exc))
            return False, "corrupted_pdf_structure", {"error": str(exc)}

        return True, "ok", {}
