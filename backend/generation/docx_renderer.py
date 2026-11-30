"""
docx_renderer.py — CVents.AI
ATS-Friendly DOCX, Markdown, and Plain-Text Exporters (Phase 4.4).
Produces clean, single-column documents without multi-column table traps
that would otherwise confuse or break applicant tracking systems.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Tuple, Union
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt, RGBColor
import jinja2

from backend.core.logging import get_logger
from backend.schemas.generation import CoverLetterPayload, ResumePayload

logger = get_logger("cvents.generation.docx_renderer")

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


def clean_link_info(raw: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    if not raw:
        return None, None
    clean_u = raw.strip()
    if clean_u.lower().startswith("orcid "):
        orcid_id = clean_u[6:].strip()
        return f"https://orcid.org/{orcid_id}", clean_u
    if "orcid.org" in clean_u:
        href = clean_u if clean_u.startswith("http") else f"https://{clean_u}"
        return href, f"ORCID {clean_u.split('orcid.org/')[-1].strip('/')}"
    href = clean_u if clean_u.startswith(("http://", "https://")) else f"https://{clean_u}"
    display = re.sub(r"^https?://", "", clean_u).rstrip("/")
    return href, display


def parse_category_line(line: str) -> dict:
    """Extracts boldable category heading, bullet flag, and body from a skill/free-text line."""
    raw = line.strip()
    if not raw:
        return {"empty": True}
    has_bullet = False
    s = raw
    if s.startswith(("•", "-", "*")):
        has_bullet = True
        s = s[1:].strip()
    unbolded = re.sub(r"\*\*", "", s).strip()
    # Heading: 2 to 45 chars, no colons, commas, periods, or quotes
    m = re.match(r"^([^:\*,\.\"\u201c\u201d]{2,45}):\s*(.*)$", unbolded)
    if m:
        return {
            "empty": False,
            "has_bullet": has_bullet,
            "has_heading": True,
            "heading": m.group(1).strip(),
            "body": m.group(2).strip(),
        }
    body = s if has_bullet else raw
    return {
        "empty": False,
        "has_bullet": has_bullet,
        "has_heading": False,
        "heading": None,
        "body": body,
    }


def add_hyperlink(paragraph, url: str, text: str, color_hex="1D4ED8", underline=True):
    """Adds a clickable hyperlink run to a python-docx paragraph."""
    part = paragraph.part
    r_id = part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = parse_xml(f'<w:hyperlink {nsdecls("w", "r")} r:id="{r_id}" w:history="1"/>')
    new_run = parse_xml(
        f'<w:r {nsdecls("w")}><w:rPr><w:color w:val="{color_hex}"/>'
        f'{"<w:u w:val=\'single\'/>" if underline else ""}</w:rPr><w:t>{text}</w:t></w:r>'
    )
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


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
        """Exports clean, standard Markdown format matching the elite resume structure."""
        if isinstance(payload, ResumePayload):
            lines = [f"# {payload.candidate_name}"]
            subtitle = getattr(payload, "candidate_role_subtitle", None)
            if subtitle:
                lines.append(f"**{subtitle}**  ")

            contact_parts = []
            if payload.candidate_location:
                contact_parts.append(payload.candidate_location)
            if payload.candidate_phone:
                contact_parts.append(payload.candidate_phone)
            if payload.candidate_email:
                contact_parts.append(payload.candidate_email)
            if contact_parts:
                lines.append(" | ".join(contact_parts) + "  ")

            link_parts = []
            for field in [
                payload.candidate_github,
                payload.candidate_linkedin,
                getattr(payload, "candidate_portfolio", None),
                getattr(payload, "candidate_orcid", None),
            ]:
                u, d = clean_link_info(field)
                if u and d:
                    link_parts.append(f"[{d}]({u})")
            if link_parts:
                lines.append(" | ".join(link_parts) + "\n")

            if payload.professional_summary:
                lines.append("## Summary\n" + payload.professional_summary + "\n")

            for sec in payload.sections:
                lines.append(f"## {sec.section_name.upper()}\n")
                if getattr(sec, "entries", None):
                    for entry in sec.entries:
                        header_parts = [f"**{entry.title}**"]
                        if entry.organization:
                            header_parts.append(entry.organization)
                        if entry.tech_stack:
                            header_parts.append(entry.tech_stack)
                        if entry.link_url:
                            disp = entry.link_text or re.sub(r"^https?://", "", entry.link_url).rstrip("/")
                            header_parts.append(f"[{disp}]({entry.link_url})")
                        header_line = " | ".join(header_parts)
                        if entry.date_range:
                            header_line += f"\t*{entry.date_range}*"
                        lines.append(header_line)
                        if entry.sub_details:
                            lines.append(f"*{entry.sub_details}*")
                        for b in entry.bullets:
                            lines.append(f"- {b.text}")
                        lines.append("")
                if sec.free_text:
                    for raw_l in sec.free_text.splitlines():
                        s_line = raw_l.strip()
                        if not s_line:
                            continue
                        sub_m = re.match(r"^([A-Za-z0-9&/\-,\s]{2,45}):$", s_line)
                        if sub_m:
                            lines.append(f"\n### {sub_m.group(1).strip()}\n")
                            continue
                        is_bullet = bool(re.match(r"^[•\-\*]", s_line))
                        content = re.sub(r"^[•\-\*]\s*", "", s_line).strip()
                        unbolded = re.sub(r"\*\*", "", content).strip()
                        cat_m = re.match(r"^([^:\*,\.\"\u201c\u201d]{2,45}):\s*(.*)$", unbolded)
                        if cat_m:
                            prefix = "- " if is_bullet else ""
                            lines.append(f"{prefix}**{cat_m.group(1).strip()}:** {cat_m.group(2).strip()}")
                        elif is_bullet:
                            lines.append(f"- {unbolded}")
                        else:
                            lines.append(s_line)
                    lines.append("")
                if sec.bullets and not getattr(sec, "entries", None):
                    for b in sec.bullets:
                        lines.append(f"- {b.text}")
                    lines.append("")

            return "\n".join(lines).strip()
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
        plain = re.sub(r"^#+\s*", "", md, flags=re.MULTILINE)
        plain = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", plain)
        plain = re.sub(r"\*\*([^\*]+)\*\*", r"\1", plain)
        return plain

    def render_resume_docx(
        self,
        payload: ResumePayload,
        output_docx_path: Path,
        layout: Optional[Dict[str, Any]] = None,
    ) -> Path:
        """
        Creates an ATS-friendly single-column Word document (.docx).
        Uses right-aligned tab stops for timelines and embedded hyperlinks.
        Supports layout options for margins, line spacing, and paragraph spacing.
        """
        output_docx_path.parent.mkdir(parents=True, exist_ok=True)
        doc = docx.Document()

        cfg = layout or {}
        margin_in = float(cfg.get("margin_in", 0.5))
        # Ensure margin is clamped within Spec 7.1 / 7.6 hard limits (0.5 to 1.0)
        margin_in = max(0.5, min(1.0, margin_in))
        right_tab_stop = Inches(8.5 - 2 * margin_in)

        font_size_body = float(cfg.get("font_size_body_pt", 9.0))
        line_spacing = float(cfg.get("line_spacing", 1.15))
        line_spacing = max(1.0, min(1.15, line_spacing))

        space_before_heading = float(cfg.get("space_before_heading_pt", 7.0))
        space_after_heading = float(cfg.get("space_after_heading_pt", 2.0))
        space_after_entry = float(cfg.get("space_after_entry_pt", 1.0))
        space_after_bullet = float(cfg.get("space_after_bullet_pt", 2.0))

        # Set margins for clean ATS spacing
        sections = doc.sections
        for s in sections:
            s.top_margin = Inches(margin_in)
            s.bottom_margin = Inches(margin_in)
            s.left_margin = Inches(margin_in)
            s.right_margin = Inches(margin_in)

        # Candidate Name
        p_name = doc.add_paragraph()
        p_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run_name = p_name.add_run(payload.candidate_name)
        run_name.bold = True
        run_name.font.size = Pt(17)
        run_name.font.color.rgb = RGBColor(17, 24, 39)
        p_name.paragraph_format.space_after = Pt(2)

        # Role Subtitle (if available)
        role_subtitle = getattr(payload, "candidate_role_subtitle", None)
        if role_subtitle:
            p_sub = doc.add_paragraph()
            p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run_sub = p_sub.add_run(role_subtitle)
            run_sub.bold = True
            run_sub.font.size = Pt(9.5)
            run_sub.font.color.rgb = RGBColor(55, 65, 81)
            p_sub.paragraph_format.space_after = Pt(2)

        # Contact Info Line (Location | Phone | Email)
        contact_parts = []
        if payload.candidate_location:
            contact_parts.append(payload.candidate_location)
        if payload.candidate_phone:
            contact_parts.append(payload.candidate_phone)
        if payload.candidate_email:
            contact_parts.append(payload.candidate_email)

        if contact_parts:
            p_contact = doc.add_paragraph()
            p_contact.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run_contact = p_contact.add_run(" | ".join(contact_parts))
            run_contact.font.size = Pt(9)
            run_contact.font.color.rgb = RGBColor(31, 41, 55)
            p_contact.paragraph_format.space_after = Pt(2)

        # Embedded Clickable Links Line
        link_items = []
        for field in [
            payload.candidate_github,
            payload.candidate_linkedin,
            getattr(payload, "candidate_portfolio", None),
            getattr(payload, "candidate_orcid", None),
        ]:
            u, d = clean_link_info(field)
            if u and d:
                link_items.append((u, d))

        if link_items:
            p_links = doc.add_paragraph()
            p_links.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for idx, (url, disp) in enumerate(link_items):
                if idx > 0:
                    r_pipe = p_links.add_run(" | ")
                    r_pipe.font.size = Pt(8.8)
                    r_pipe.font.color.rgb = RGBColor(107, 114, 128)
                add_hyperlink(p_links, url, disp, color_hex="1D4ED8", underline=True)
            p_links.paragraph_format.space_after = Pt(5)

        # Professional Summary
        if payload.professional_summary:
            h = doc.add_heading(level=1)
            r_h = h.add_run("SUMMARY")
            r_h.bold = True
            r_h.font.size = Pt(11)
            r_h.font.color.rgb = RGBColor(17, 24, 39)
            h.paragraph_format.space_before = Pt(6)
            h.paragraph_format.space_after = Pt(2)

            p_sum = doc.add_paragraph(payload.professional_summary)
            p_sum.paragraph_format.space_after = Pt(4)
            p_sum.paragraph_format.line_spacing = 1.15
            for r in p_sum.runs:
                r.font.size = Pt(9)
                r.font.color.rgb = RGBColor(55, 65, 81)

        # Sections
        for sec in payload.sections:
            h = doc.add_heading(level=1)
            r_h = h.add_run(sec.section_name.upper())
            r_h.bold = True
            r_h.font.size = Pt(11)
            r_h.font.color.rgb = RGBColor(17, 24, 39)
            h.paragraph_format.space_before = Pt(space_before_heading)
            h.paragraph_format.space_after = Pt(space_after_heading)

            # Entries (Structured layout with right-aligned dates)
            if getattr(sec, "entries", None):
                for entry in sec.entries:
                    p_entry = doc.add_paragraph()
                    # Dynamic right tab stop based on margin
                    p_entry.paragraph_format.tab_stops.add_tab_stop(right_tab_stop, WD_TAB_ALIGNMENT.RIGHT)
                    p_entry.paragraph_format.space_before = Pt(3)
                    p_entry.paragraph_format.space_after = Pt(space_after_entry)
                    p_entry.paragraph_format.line_spacing = line_spacing

                    r_t = p_entry.add_run(entry.title)
                    r_t.bold = True
                    r_t.font.size = Pt(font_size_body + 0.5)
                    r_t.font.color.rgb = RGBColor(17, 24, 39)

                    if entry.organization:
                        r_org = p_entry.add_run(f" | {entry.organization}")
                        r_org.font.size = Pt(font_size_body + 0.5)
                    if entry.tech_stack:
                        r_tech = p_entry.add_run(f" | {entry.tech_stack}")
                        r_tech.font.size = Pt(font_size_body)
                        r_tech.font.color.rgb = RGBColor(55, 65, 81)
                    if entry.link_url:
                        p_entry.add_run(" | ")
                        disp_link = entry.link_text or re.sub(r"^https?://", "", entry.link_url).rstrip("/")
                        add_hyperlink(p_entry, entry.link_url, disp_link, color_hex="1D4ED8", underline=True)

                    if entry.date_range:
                        r_date = p_entry.add_run(f"\t{entry.date_range}")
                        r_date.bold = True
                        r_date.font.size = Pt(font_size_body)
                        r_date.font.color.rgb = RGBColor(31, 41, 55)

                    if entry.sub_details:
                        p_sub = doc.add_paragraph(entry.sub_details)
                        p_sub.paragraph_format.space_before = Pt(0)
                        p_sub.paragraph_format.space_after = Pt(space_after_entry)
                        p_sub.paragraph_format.line_spacing = line_spacing
                        for r in p_sub.runs:
                            r.font.size = Pt(font_size_body - 0.2)
                            r.font.italic = True
                            r.font.color.rgb = RGBColor(75, 85, 99)

                    for bullet in entry.bullets:
                        p_bullet = doc.add_paragraph(bullet.text, style="List Bullet")
                        p_bullet.paragraph_format.space_before = Pt(0)
                        p_bullet.paragraph_format.space_after = Pt(space_after_bullet)
                        p_bullet.paragraph_format.line_spacing = line_spacing
                        for r in p_bullet.runs:
                            r.font.size = Pt(font_size_body)
                            r.font.color.rgb = RGBColor(55, 65, 81)

            if sec.free_text:
                for raw_l in sec.free_text.splitlines():
                    s_line = raw_l.strip()
                    if not s_line:
                        continue

                    sub_m = re.match(r"^([A-Za-z0-9&/\-,\s]{2,45}):$", s_line)
                    if sub_m:
                        p_subhead = doc.add_paragraph()
                        p_subhead.paragraph_format.space_before = Pt(space_after_heading + 2)
                        p_subhead.paragraph_format.space_after = Pt(space_after_entry)
                        p_subhead.paragraph_format.line_spacing = line_spacing
                        r_sh = p_subhead.add_run(sub_m.group(1).strip() + ":")
                        r_sh.bold = True
                        r_sh.font.size = Pt(font_size_body + 0.5)
                        r_sh.font.color.rgb = RGBColor(17, 24, 39)
                        continue

                    p_line = doc.add_paragraph()
                    p_line.paragraph_format.space_before = Pt(0)
                    p_line.paragraph_format.space_after = Pt(space_after_bullet)
                    p_line.paragraph_format.line_spacing = line_spacing

                    is_bullet = bool(re.match(r"^[•\-\*]", s_line))
                    content = re.sub(r"^[•\-\*]\s*", "", s_line).strip()
                    unbolded = re.sub(r"\*\*", "", content).strip()
                    cat_m = re.match(r"^([^:\*,\.\"\u201c\u201d]{2,45}):\s*(.*)$", unbolded)

                    if cat_m:
                        bullet_prefix = "• " if is_bullet else ""
                        r_head = p_line.add_run(f"{bullet_prefix}{cat_m.group(1).strip()}: ")
                        r_head.bold = True
                        r_head.font.size = Pt(font_size_body)
                        r_head.font.color.rgb = RGBColor(17, 24, 39)

                        r_body = p_line.add_run(cat_m.group(2).strip())
                        r_body.bold = False
                        r_body.font.size = Pt(font_size_body)
                        r_body.font.color.rgb = RGBColor(55, 65, 81)
                    elif is_bullet:
                        r_bullet = p_line.add_run("• ")
                        r_bullet.bold = True
                        r_bullet.font.size = Pt(font_size_body)
                        r_bullet.font.color.rgb = RGBColor(17, 24, 39)

                        r_body = p_line.add_run(unbolded)
                        r_body.font.size = Pt(font_size_body)
                        r_body.font.color.rgb = RGBColor(55, 65, 81)
                    else:
                        r_body = p_line.add_run(s_line)
                        r_body.font.size = Pt(font_size_body)
                        r_body.font.color.rgb = RGBColor(55, 65, 81)

            if sec.bullets and not getattr(sec, "entries", None):
                for bullet in sec.bullets:
                    p_bullet = doc.add_paragraph(bullet.text, style="List Bullet")
                    p_bullet.paragraph_format.space_before = Pt(0)
                    p_bullet.paragraph_format.space_after = Pt(space_after_bullet)
                    p_bullet.paragraph_format.line_spacing = line_spacing
                    for r in p_bullet.runs:
                        r.font.size = Pt(font_size_body)
                        r.font.color.rgb = RGBColor(55, 65, 81)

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
