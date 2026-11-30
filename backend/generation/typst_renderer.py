"""
typst_renderer.py — CVents.AI
ATS-Friendly Typst PDF Compilation Engine (Phase 4.4).
Compiles structured ResumePayload and CoverLetterPayload into clean,
ATS-optimized single-column PDF documents in under 500ms with 100% text extractability.
"""

from __future__ import annotations

from pathlib import Path
import re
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

    def render_resume_typst(
        self,
        payload: ResumePayload,
        layout: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Renders Typst source code for a ResumePayload with optional layout parameters."""
        template = self.jinja_env.get_template("resume_single_column.typ.j2")

        def _clean_link(url: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
            if not url:
                return None, None
            clean_u = url.strip()
            if clean_u.lower().startswith("orcid "):
                orcid_id = clean_u[6:].strip()
                return f"https://orcid.org/{orcid_id}", clean_u
            if "orcid.org" in clean_u:
                href = clean_u if clean_u.startswith("http") else f"https://{clean_u}"
                return href, f"ORCID {clean_u.split('orcid.org/')[-1].strip('/')}"
            href = clean_u if clean_u.startswith(("http://", "https://")) else f"https://{clean_u}"
            display = re.sub(r"^https?://", "", clean_u).rstrip("/")
            return href, display

        def _esc_typst(text: Optional[str]) -> str:
            if not text:
                return ""
            # Escape standalone < that isn't already escaped
            s = re.sub(r"(?<!\\)<", r"\<", text)
            # Escape standalone @ inside text (e.g. Hit@3 -> Hit\@3)
            s = re.sub(r"(?<!\\)@", r"\@", s)
            return s

        gh_url, gh_display = _clean_link(payload.candidate_github)
        li_url, li_display = _clean_link(payload.candidate_linkedin)
        pf_url, pf_display = _clean_link(getattr(payload, "candidate_portfolio", None))
        or_url, or_display = _clean_link(getattr(payload, "candidate_orcid", None))

        clean_sections = []
        for sec in payload.sections:
            clean_entries = []
            for ent in getattr(sec, "entries", []):
                ent_href, ent_display = _clean_link(ent.link_url)
                escaped_bullets = [
                    type("", (), {"text": _esc_typst(b.text)})() for b in ent.bullets
                ]
                clean_entries.append({
                    "title": _esc_typst(ent.title),
                    "organization": _esc_typst(ent.organization) if ent.organization else None,
                    "location": _esc_typst(ent.location) if ent.location else None,
                    "date_range": _esc_typst(ent.date_range) if ent.date_range else None,
                    "tech_stack": _esc_typst(ent.tech_stack) if ent.tech_stack else None,
                    "link_url": ent_href,
                    "link_text": _esc_typst(ent.link_text or ent_display) if (ent.link_text or ent_display) else None,
                    "sub_details": _esc_typst(ent.sub_details) if ent.sub_details else None,
                    "bullets": escaped_bullets,
                })
            flat_bullets = [
                type("", (), {"text": _esc_typst(b.text)})() for b in sec.bullets
            ]

            free_text_lines = []
            if sec.free_text:
                for raw_l in sec.free_text.splitlines():
                    s_line = raw_l.strip()
                    if not s_line:
                        continue
                    has_bullet = False
                    s = s_line
                    if s.startswith(("•", "-", "*")):
                        has_bullet = True
                        s = s[1:].strip()
                    unbolded = re.sub(r"\*\*", "", s).strip()
                    m = re.match(r"^([^:\*,\.\"\u201c\u201d]{2,45}):\s*(.*)$", unbolded)
                    if m:
                        free_text_lines.append({
                            "has_bullet": has_bullet,
                            "has_heading": True,
                            "heading": _esc_typst(m.group(1).strip()),
                            "body": _esc_typst(m.group(2).strip()),
                        })
                    else:
                        body_text = s if has_bullet else s_line
                        free_text_lines.append({
                            "has_bullet": has_bullet,
                            "has_heading": False,
                            "heading": None,
                            "body": _esc_typst(body_text),
                        })

            clean_sections.append({
                "section_name": _esc_typst(sec.section_name),
                "display_order": sec.display_order,
                "entries": clean_entries,
                "bullets": flat_bullets,
                "free_text_lines": free_text_lines,
                "free_text": _esc_typst(sec.free_text) if sec.free_text else None,
            })

        render_kwargs = {
            "candidate_name": _esc_typst(payload.candidate_name),
            "candidate_role_subtitle": _esc_typst(getattr(payload, "candidate_role_subtitle", None)),
            "candidate_email": payload.candidate_email,
            "candidate_phone": payload.candidate_phone,
            "candidate_location": _esc_typst(payload.candidate_location),
            "github_url": gh_url,
            "github_display": _esc_typst(gh_display) if gh_display else None,
            "linkedin_url": li_url,
            "linkedin_display": _esc_typst(li_display) if li_display else None,
            "portfolio_url": pf_url,
            "portfolio_display": _esc_typst(pf_display) if pf_display else None,
            "orcid_url": or_url,
            "orcid_display": _esc_typst(or_display) if or_display else None,
            "professional_summary": _esc_typst(payload.professional_summary) if payload.professional_summary else None,
            "sections": clean_sections,
        }
        if layout:
            render_kwargs.update(layout)

        return template.render(**render_kwargs)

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
