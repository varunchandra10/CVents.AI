"""
docx_renderer.py — CVents.AI
ATS-Friendly DOCX, Markdown, and Plain-Text Exporters (Phase 4.4).
Produces clean, single-column documents without multi-column table traps
that would otherwise confuse or break applicant tracking systems.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
import jinja2

from backend.core.logging import get_logger
from backend.schemas.generation import CoverLetterPayload, ResumePayload

logger = get_logger("cvents.generation.docx_renderer")

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


class DocxRenderer:
    """
    Renders structured resume and cover letter payloads into ATS-clean DOCX,
    Markdown, and Plain Text formats.
    """

    def __init__(self, templates_dir: Optional[Path] = None) -> None:
        self.templates_dir = templates_dir or TEMPLATES_DIR
        self.jinja_env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(self.templates_dir)),
            autoescape=False,
        )

    def render_markdown(
        self, payload: Union[ResumePayload, CoverLetterPayload]
    ) -> str:
        """Exports clean, standard Markdown format."""
        if isinstance(payload, ResumePayload):
            template = self.jinja_env.get_template("resume_markdown.j2")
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
        else:
            # Cover Letter Markdown
            lines = [
                f"# {payload.candidate_name}",
                f"{payload.candidate_email}\n",
                f"**Company:** {payload.company_name}  ",
                f"**Role:** {payload.role_title}  ",
                f"**Recipient:** {payload.hiring_manager_name}\n",
                f"Dear {payload.hiring_manager_name},\n",
                f"{payload.opening_paragraph}\n",
                f"{payload.body_paragraph}\n",
                f"{payload.closing_paragraph}\n",
                f"Sincerely,  \n**{payload.candidate_name}**",
            ]
            return "\n".join(lines)

    def render_plain_text(
        self, payload: Union[ResumePayload, CoverLetterPayload]
    ) -> str:
        """Exports pure ASCII / UTF-8 plain text with zero formatting artifacts."""
        md = self.render_markdown(payload)
        # Strip simple markdown hashes and links for pure text
        import re
        plain = re.sub(r"^#+\s*", "", md, flags=re.MULTILINE)
        plain = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", plain)
        plain = re.sub(r"\*\*([^\*]+)\*\*", r"\1", plain)
        return plain

    def render_resume_docx(
        self,
        payload: ResumePayload,
        output_docx_path: Path,
    ) -> Path:
        """
        Creates an ATS-friendly single-column Word document (.docx).
        Uses standard paragraph styles and avoids nested tables.
        """
        output_docx_path.parent.mkdir(parents=True, exist_ok=True)
        doc = docx.Document()

        # Set 0.75-inch margins for clean ATS spacing
        sections = doc.sections
        for s in sections:
            s.top_margin = Inches(0.75)
            s.bottom_margin = Inches(0.75)
            s.left_margin = Inches(0.75)
            s.right_margin = Inches(0.75)

        # Candidate Name
        p_name = doc.add_paragraph()
        p_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run_name = p_name.add_run(payload.candidate_name)
        run_name.bold = True
        run_name.font.size = Pt(18)
        run_name.font.color.rgb = RGBColor(17, 24, 39)

        # Contact Info Line
        p_contact = doc.add_paragraph()
        p_contact.alignment = WD_ALIGN_PARAGRAPH.CENTER
        contact_parts = [payload.candidate_email]
        if payload.candidate_phone:
            contact_parts.append(payload.candidate_phone)
        if payload.candidate_location:
            contact_parts.append(payload.candidate_location)
        if payload.candidate_github:
            contact_parts.append(payload.candidate_github)
        if payload.candidate_linkedin:
            contact_parts.append(payload.candidate_linkedin)

        run_contact = p_contact.add_run(" | ".join(contact_parts))
        run_contact.font.size = Pt(9.5)
        run_contact.font.color.rgb = RGBColor(75, 85, 99)

        # Professional Summary
        if payload.professional_summary:
            h = doc.add_heading(level=1)
            r_h = h.add_run("PROFESSIONAL SUMMARY")
            r_h.bold = True
            r_h.font.size = Pt(12)
            r_h.font.color.rgb = RGBColor(31, 41, 55)

            p_sum = doc.add_paragraph(payload.professional_summary)
            p_sum.paragraph_format.space_after = Pt(6)

        # Sections
        for sec in payload.sections:
            h = doc.add_heading(level=1)
            r_h = h.add_run(sec.section_name.upper())
            r_h.bold = True
            r_h.font.size = Pt(12)
            r_h.font.color.rgb = RGBColor(31, 41, 55)

            if sec.free_text:
                p_free = doc.add_paragraph(sec.free_text)
                p_free.paragraph_format.space_after = Pt(4)

            for bullet in sec.bullets:
                p_bullet = doc.add_paragraph(bullet.text, style="List Bullet")
                p_bullet.paragraph_format.space_after = Pt(3)

        doc.save(str(output_docx_path))
        logger.info("Saved ATS DOCX resume to %s", output_docx_path)
        return output_docx_path

    def render_cover_letter_docx(
        self,
        payload: CoverLetterPayload,
        output_docx_path: Path,
    ) -> Path:
        """
        Creates an ATS-friendly single-column Word document (.docx) for a cover letter.
        """
        output_docx_path.parent.mkdir(parents=True, exist_ok=True)
        doc = docx.Document()

        for s in doc.sections:
            s.top_margin = Inches(1.0)
            s.bottom_margin = Inches(1.0)
            s.left_margin = Inches(1.0)
            s.right_margin = Inches(1.0)

        # Candidate Name
        p_name = doc.add_paragraph()
        run_name = p_name.add_run(payload.candidate_name)
        run_name.bold = True
        run_name.font.size = Pt(16)

        p_contact = doc.add_paragraph(payload.candidate_email)
        p_contact.paragraph_format.space_after = Pt(18)

        # Recipient Block
        doc.add_paragraph(f"To: {payload.hiring_manager_name}")
        doc.add_paragraph(f"Company: {payload.company_name}")
        p_subj = doc.add_paragraph(f"Subject: Application for {payload.role_title}")
        p_subj.paragraph_format.space_after = Pt(18)

        # Salutation
        p_sal = doc.add_paragraph(f"Dear {payload.hiring_manager_name},")
        p_sal.paragraph_format.space_after = Pt(12)

        # Paragraphs
        p_open = doc.add_paragraph(payload.opening_paragraph)
        p_open.paragraph_format.space_after = Pt(10)

        p_body = doc.add_paragraph(payload.body_paragraph)
        p_body.paragraph_format.space_after = Pt(10)

        p_close = doc.add_paragraph(payload.closing_paragraph)
        p_close.paragraph_format.space_after = Pt(18)

        # Sign-off
        doc.add_paragraph("Sincerely,")
        p_sig = doc.add_paragraph()
        r_sig = p_sig.add_run(payload.candidate_name)
        r_sig.bold = True

        doc.save(str(output_docx_path))
        logger.info("Saved ATS DOCX cover letter to %s", output_docx_path)
        return output_docx_path
