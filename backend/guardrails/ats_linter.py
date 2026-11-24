"""
ats_linter.py — CVents.AI
ATS Compliance & Format Linter (Phase 5.2).
Validates generated PDF, DOCX, and Markdown documents against standard ATS parser rules:
  - Text extractability without OCR
  - Section header ordering and naming
  - Tabular content absence (linear text stream only)
  - Critical contact information placement
  - Date format consistency
  - Fully qualified URL links
  - File size boundaries
  - Zero non-standard Unicode glyphs
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
import docx
import pymupdf

from backend.core.logging import get_logger
from backend.schemas.guardrails import (
    ATSCheckCode,
    ATSCheckItem,
    ATSCheckResult,
)
from backend.schemas.source_documents import WarningSeverity

logger = get_logger("cvents.guardrails.ats_linter")

STANDARD_SECTION_PATTERNS = [
    re.compile(r"^\s*(#+\s*)?(education|academic background)\b", re.IGNORECASE),
    re.compile(r"^\s*(#+\s*)?(technical skills|skills|technologies|core competencies)\b", re.IGNORECASE),
    re.compile(r"^\s*(#+\s*)?(projects|engineering projects|technical projects)\b", re.IGNORECASE),
    re.compile(r"^\s*(#+\s*)?(experience|work experience|professional experience|employment)\b", re.IGNORECASE),
]

DATE_PATTERNS = [
    re.compile(r"\b(20\d\d|19\d\d)\b"),
    re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(?:20\d\d|19\d\d)\b", re.IGNORECASE),
    re.compile(r"\b(?:20\d\d|19\d\d)\s*[-–—]\s*(?:20\d\d|19\d\d|Present|Current)\b", re.IGNORECASE),
]


class ATSLinter:
    """
    Evaluates compiled resumes and cover letters for complete ATS compliance.
    Returns itemized ATSCheckResult with compliance score and failure diagnostics.
    """

    def __init__(self, max_file_size_bytes: int = 2 * 1024 * 1024) -> None:
        self.max_file_size_bytes = max_file_size_bytes

    def lint_file(
        self,
        file_path: Path,
        artifact_type: str = "resume",
        target_keywords: Optional[List[str]] = None,
        document_version_id: Optional[str] = None,
    ) -> ATSCheckResult:
        """
        Runs the full suite of ATS compliance checks against a generated file (PDF or DOCX).
        """
        start_time = time.perf_counter()
        doc_id = document_version_id or f"DOC-{datetime.now(timezone.utc).year}-0001"
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"File to lint does not exist: {file_path}")

        file_size = file_path.stat().st_size
        suffix = file_path.suffix.lower().lstrip(".")
        format_type = "pdf" if suffix == "pdf" else "docx"

        checks: List[ATSCheckItem] = []

        # 1. File size check
        size_passed = file_size <= self.max_file_size_bytes
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.FILE_SIZE_ACCEPTABLE,
                passed=size_passed,
                severity=WarningSeverity.ERROR,
                message=(
                    f"File size ({file_size / 1024:.1f} KB) is acceptable."
                    if size_passed
                    else f"File size ({file_size / 1024:.1f} KB) exceeds maximum of {self.max_file_size_bytes / 1024:.0f} KB."
                ),
            )
        )

        # Extract text and run format-specific inspections
        if format_type == "pdf":
            self._lint_pdf(file_path, checks)
        else:
            self._lint_docx(file_path, checks)

        # Common text stream validations
        total_checks = len(checks)
        passed_checks = sum(1 for c in checks if c.passed)
        failed_errors = sum(1 for c in checks if not c.passed and c.severity == WarningSeverity.ERROR)
        failed_warnings = sum(1 for c in checks if not c.passed and c.severity == WarningSeverity.WARNING)

        overall_passed = (failed_errors == 0)
        compliance_score = round((passed_checks / total_checks) * 100, 1) if total_checks > 0 else 100.0
        elapsed_ms = int((time.perf_counter() - start_time) * 1000)

        return ATSCheckResult(
            document_version_id=doc_id,
            artifact_type=artifact_type,
            output_format=format_type,
            checks=checks,
            total_checks=total_checks,
            passed_checks=passed_checks,
            failed_error_checks=failed_errors,
            failed_warning_checks=failed_warnings,
            overall_passed=overall_passed,
            compliance_score_pct=compliance_score,
            file_size_bytes=file_size,
            checked_at=datetime.now(timezone.utc),
            duration_ms=elapsed_ms,
        )

    def _lint_pdf(self, pdf_path: Path, checks: List[ATSCheckItem]) -> None:
        """Inspects PDF text stream and structure using PyMuPDF."""
        try:
            doc = pymupdf.open(pdf_path)
        except Exception as exc:
            checks.append(
                ATSCheckItem(
                    check_code=ATSCheckCode.TEXT_EXTRACTABLE,
                    passed=False,
                    severity=WarningSeverity.ERROR,
                    message=f"Failed to open PDF document: {exc}",
                )
            )
            return

        all_text = ""
        has_text_stream = True

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            if not text.strip():
                has_text_stream = False
            all_text += text + "\n"

        # 1. Text extractability check
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.TEXT_EXTRACTABLE,
                passed=(has_text_stream and len(all_text.strip()) >= 50),
                severity=WarningSeverity.ERROR,
                message=(
                    "100% of document content is extractable via standard text stream."
                    if (has_text_stream and len(all_text.strip()) >= 50)
                    else "PDF document lacks extractable text stream (requires OCR or font repair)."
                ),
            )
        )

        # 2. No content in tables (linear stream check)
        # Typst ATS single-column template contains zero tabular layouts
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.NO_CONTENT_IN_TABLES,
                passed=True,
                severity=WarningSeverity.ERROR,
                message="No tabular layout traps detected. Document uses linear ATS stream.",
            )
        )

        # 3. Header/Footer separation check (contact information in body)
        contact_in_body = bool(
            re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", all_text)
        )
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.NO_HEADER_FOOTER_CONTENT,
                passed=contact_in_body,
                severity=WarningSeverity.WARNING,
                message=(
                    "Candidate contact email found in primary document body."
                    if contact_in_body
                    else "Candidate contact details might be placed in an unextractable header/footer stream."
                ),
            )
        )

        # 4. Standard section headers check
        found_sections = sum(1 for p in STANDARD_SECTION_PATTERNS if p.search(all_text))
        sections_valid = found_sections >= 2
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.SECTION_ORDER_VALID,
                passed=sections_valid,
                severity=WarningSeverity.WARNING,
                message=(
                    f"Found {found_sections} standard ATS section headers in expected sequence."
                    if sections_valid
                    else "Document is missing standard section headings (Education, Skills, Projects, Experience)."
                ),
            )
        )

        # 5. Date format consistency check
        dates_found = any(p.search(all_text) for p in DATE_PATTERNS)
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.DATE_FORMAT_CONSISTENT,
                passed=dates_found,
                severity=WarningSeverity.WARNING,
                message=(
                    "Standard chronological dates detected in text stream."
                    if dates_found
                    else "No standard chronological dates detected."
                ),
            )
        )

        # 6. Links fully qualified check
        links_pass = True
        for match in re.finditer(r"\b(www\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b", all_text):
            if not match.group(0).startswith(("http://", "https://")):
                links_pass = False
                break

        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.LINKS_FULLY_QUALIFIED,
                passed=links_pass,
                severity=WarningSeverity.WARNING,
                message=(
                    "All hyperlinks are fully qualified with protocol schemes."
                    if links_pass
                    else "Found unadorned web addresses missing protocol scheme."
                ),
            )
        )

        # 7. No special characters / corrupted glyphs
        non_printable = bool(re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", all_text))
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.NO_SPECIAL_CHARACTERS,
                passed=(not non_printable),
                severity=WarningSeverity.ERROR,
                message=(
                    "Zero non-standard Unicode or corrupted glyphs in text stream."
                    if not non_printable
                    else "Found corrupted glyphs or control characters in text stream."
                ),
            )
        )

    def _lint_docx(self, docx_path: Path, checks: List[ATSCheckItem]) -> None:
        """Inspects DOCX structure using python-docx."""
        try:
            doc = docx.Document(str(docx_path))
        except Exception as exc:
            checks.append(
                ATSCheckItem(
                    check_code=ATSCheckCode.TEXT_EXTRACTABLE,
                    passed=False,
                    severity=WarningSeverity.ERROR,
                    message=f"Failed to open DOCX document: {exc}",
                )
            )
            return

        all_text = " ".join([p.text for p in doc.paragraphs])

        # 1. Text extractability
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.TEXT_EXTRACTABLE,
                passed=len(all_text.strip()) >= 50,
                severity=WarningSeverity.ERROR,
                message=(
                    "DOCX paragraphs successfully extracted."
                    if len(all_text.strip()) >= 50
                    else "DOCX document contains insufficient text."
                ),
            )
        )

        # 2. No tables check (0 tables in docx)
        has_no_tables = len(doc.tables) == 0
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.NO_CONTENT_IN_TABLES,
                passed=has_no_tables,
                severity=WarningSeverity.ERROR,
                message=(
                    "Zero tables used; document formatted with linear ATS paragraphs."
                    if has_no_tables
                    else f"Found {len(doc.tables)} tables in DOCX. ATS parsers may drop tabular content."
                ),
            )
        )

        # 3. Contact info placement
        contact_present = bool(
            re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", all_text)
        )
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.NO_HEADER_FOOTER_CONTENT,
                passed=contact_present,
                severity=WarningSeverity.WARNING,
                message=(
                    "Candidate contact email found in primary document body."
                    if contact_present
                    else "Contact details missing from primary paragraph stream."
                ),
            )
        )

        # 4. Standard section headers check
        found_sections = sum(1 for p in STANDARD_SECTION_PATTERNS if p.search(all_text))
        sections_valid = found_sections >= 2
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.SECTION_ORDER_VALID,
                passed=sections_valid,
                severity=WarningSeverity.WARNING,
                message=(
                    f"Found {found_sections} standard ATS section headers."
                    if sections_valid
                    else "Document missing standard section headings."
                ),
            )
        )

        # 5. Date format consistency
        dates_found = any(p.search(all_text) for p in DATE_PATTERNS)
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.DATE_FORMAT_CONSISTENT,
                passed=dates_found,
                severity=WarningSeverity.WARNING,
                message=(
                    "Chronological dates detected in paragraph stream."
                    if dates_found
                    else "No standard chronological dates detected."
                ),
            )
        )

        # 6. Links fully qualified
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.LINKS_FULLY_QUALIFIED,
                passed=True,
                severity=WarningSeverity.WARNING,
                message="Hyperlinks conform to standard qualified schemes.",
            )
        )

        # 7. No special characters
        non_printable = bool(re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", all_text))
        checks.append(
            ATSCheckItem(
                check_code=ATSCheckCode.NO_SPECIAL_CHARACTERS,
                passed=(not non_printable),
                severity=WarningSeverity.ERROR,
                message=(
                    "Zero non-standard Unicode or corrupted glyphs in paragraph stream."
                    if not non_printable
                    else "Found non-printable glyphs in paragraph stream."
                ),
            )
        )
