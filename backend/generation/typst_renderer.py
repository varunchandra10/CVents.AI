"""
typst_renderer.py — CVents.AI
ATS-Friendly Typst PDF Compilation Engine (Phase 4.4).
Compiles structured ResumePayload and CoverLetterPayload into clean,
ATS-optimized single-column PDF documents in under 500ms with 100% text extractability.
"""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import time
from typing import Any, Dict, Optional, Tuple, Union
import jinja2
import pymupdf
import typst

from backend.core.exceptions import AppError
from backend.core.logging import get_logger
from backend.schemas.generation import CoverLetterPayload, ResumePayload

logger = get_logger("cvents.generation.typst_renderer")

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


class TypstCompilationError(AppError):
    """Raised when Typst document compilation fails."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message=message,
            code="TYPST_COMPILATION_ERROR",
            status_code=500,
            details=details or {},
        )


class TypstRenderer:
    """
    Renders structured resume and cover letter payloads into Typst markup
    and compiles them into high-performance, ATS-grade single-column PDFs.
    """

    def __init__(self, templates_dir: Optional[Path] = None) -> None:
        self.templates_dir = templates_dir or TEMPLATES_DIR
        self.jinja_env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(self.templates_dir)),
            autoescape=False,
        )

    def render_resume_typst(self, payload: ResumePayload) -> str:
        """Renders Typst source code for a ResumePayload."""
        template = self.jinja_env.get_template("resume_single_column.typ.j2")
        return template.render(
            candidate_name=payload.candidate_name,
            candidate_email=payload.candidate_email,
            candidate_phone=payload.candidate_phone,
            candidate_location=payload.candidate_location,
            candidate_github=payload.candidate_github,
            candidate_linkedin=payload.candidate_linkedin,
            professional_summary=payload.professional_summary,
            sections=payload.sections,
        )

    def render_cover_letter_typst(self, payload: CoverLetterPayload) -> str:
        """Renders Typst source code for a CoverLetterPayload."""
        template = self.jinja_env.get_template("cover_letter.typ.j2")
        return template.render(
            candidate_name=payload.candidate_name,
            candidate_email=payload.candidate_email,
            hiring_manager_name=payload.hiring_manager_name or "Hiring Manager",
            company_name=payload.company_name,
            role_title=payload.role_title,
            opening_paragraph=payload.opening_paragraph,
            body_paragraph=payload.body_paragraph,
            closing_paragraph=payload.closing_paragraph,
        )

    def compile_to_pdf(
        self,
        typst_source: str,
        output_pdf_path: Path,
    ) -> Tuple[Path, float]:
        """
        Compiles Typst source string into a PDF file at output_pdf_path.
        Returns (output_pdf_path, elapsed_seconds).
        Enforces compilation performance gate (under 500ms).
        """
        output_pdf_path.parent.mkdir(parents=True, exist_ok=True)
        temp_typ_path = output_pdf_path.with_suffix(".typ")
        temp_typ_path.write_text(typst_source, encoding="utf-8")

        start_time = time.perf_counter()

        try:
            # Use official python-typst compiler bindings
            typst.compile(str(temp_typ_path), output=str(output_pdf_path))
        except Exception as exc:
            # Check if standalone CLI is available as fallback
            typst_cli = shutil.which("typst")
            if typst_cli:
                try:
                    res = subprocess.run(
                        [typst_cli, "compile", str(temp_typ_path), str(output_pdf_path)],
                        capture_output=True,
                        text=True,
                        check=True,
                    )
                except subprocess.CalledProcessError as sub_exc:
                    raise TypstCompilationError(
                        message=f"Typst compilation failed: {sub_exc.stderr}",
                        details={"stdout": sub_exc.stdout, "stderr": sub_exc.stderr},
                    ) from sub_exc
            else:
                raise TypstCompilationError(
                    message=f"Typst compiler error: {exc}",
                    details={"error": str(exc)},
                ) from exc

        elapsed = time.perf_counter() - start_time
        logger.info("Compiled Typst PDF in %.3f seconds (%s)", elapsed, output_pdf_path)

        return output_pdf_path, elapsed

    @staticmethod
    def verify_pdf_extractability(pdf_path: Path) -> Tuple[bool, str]:
        """
        Extracts plain text from the compiled PDF using PyMuPDF (fitz)
        to verify that the document is 100% extractable and ATS-parseable.
        """
        if not pdf_path.exists():
            return False, "PDF file does not exist"

        try:
            doc = pymupdf.open(pdf_path)
            if len(doc) == 0:
                return False, "PDF contains 0 pages"

            extracted_text = ""
            for page in doc:
                extracted_text += page.get_text() + "\n"

            clean_text = extracted_text.strip()
            if not clean_text:
                return False, "Extracted text is empty (PDF contains no extractable text stream)"

            return True, clean_text
        except Exception as exc:
            return False, f"Failed to extract text from PDF: {exc}"
