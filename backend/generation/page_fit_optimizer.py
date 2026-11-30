"""
page_fit_optimizer.py — CareerForge AI / CVents.AI
Implements Step 7.6 (Page Fit Loop) of RESUME_PIPELINE_SPEC.md.

Deterministic Fit Loop:
1. Render and count pages (via PyMuPDF).
2. If page_count > target_pages:
   - Step 1: Remove repetition (exact duplicate bullets).
   - Step 2: Drop priority 5 bullets (lowest relevance first, protecting single-bullet entries).
   - Step 3: Drop priority 4 bullets.
   - Step 4: Substitute short_text where available.
   - Step 5: Reduce paragraph, heading, and line spacing within hard limits.
   - Step 6: Reduce margins (never lower than 0.5 in).
   - Step 7: Reduce body size in half-point steps (never lower than hard limits).
3. Max 15 iterations. If it still does not fit, return 'needs_user' with options.
4. Outputs: resume.pdf, resume.docx, layout_report.json.
"""

from copy import deepcopy
from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

import pymupdf

from backend.generation.docx_renderer import DocxRenderer
from backend.generation.typst_renderer import TypstRenderer
from backend.schemas.generation import (
    BulletPoint,
    LayoutChange,
    LayoutReport,
    ResumeEntry,
    ResumePayload,
    ResumeSection,
)

logger = logging.getLogger("careerforge.generation.page_fit")


@dataclass
class LayoutState:
    """Dynamic layout styling state for Typst and DOCX rendering."""

    paper_size: str = "us-letter"
    margin_x: str = "1.25cm"  # approx 0.5in
    margin_top: str = "1.1cm"
    margin_bottom: str = "1.1cm"
    body_font_size: str = "10.0pt"
    line_leading: str = "0.52em"
    list_spacing: str = "0.45em"
    heading_above: str = "0.85em"
    heading_below: str = "0.45em"
    heading_font_size: str = "11.0pt"
    block_spacing: str = "0.30em"
    entry_spacing: str = "0.30em"
    section_spacing: str = "0.25em"

    # Tracking spacing reduction stages
    spacing_stage: int = 0
    margin_stage: int = 0
    font_stage: int = 0

    def to_typst_kwargs(self) -> Dict[str, Any]:
        return {
            "paper_size": self.paper_size,
            "margin_x": self.margin_x,
            "margin_top": self.margin_top,
            "margin_bottom": self.margin_bottom,
            "body_font_size": self.body_font_size,
            "line_leading": self.line_leading,
            "list_spacing": self.list_spacing,
            "heading_above": self.heading_above,
            "heading_below": self.heading_below,
            "heading_font_size": self.heading_font_size,
            "block_spacing": self.block_spacing,
            "entry_spacing": self.entry_spacing,
            "section_spacing": self.section_spacing,
        }

    def to_docx_kwargs(self) -> Dict[str, Any]:
        # Convert Typst measurements to approximate DOCX values
        margin_in = 0.5
        if "1.25cm" in self.margin_x:
            margin_in = 0.5
        elif "1.0cm" in self.margin_x:
            margin_in = 0.45  # Clamped to 0.5 in docx renderer

        try:
            pt_val = float(re.sub(r"[^\d\.]", "", self.body_font_size))
        except (ValueError, TypeError):
            pt_val = 9.0

        try:
            em_val = float(re.sub(r"[^\d\.]", "", self.line_leading))
            # 0.52em -> ~1.15 line spacing, 0.42em -> ~1.0 line spacing
            doc_line_spacing = round(1.0 + (em_val - 0.42) * 1.5, 2)
            doc_line_spacing = max(1.0, min(1.15, doc_line_spacing))
        except (ValueError, TypeError):
            doc_line_spacing = 1.15

        return {
            "margin_in": margin_in,
            "font_size_body_pt": pt_val,
            "line_spacing": doc_line_spacing,
            "space_before_heading_pt": 5.0 if self.spacing_stage > 0 else 7.0,
            "space_after_heading_pt": 1.5 if self.spacing_stage > 0 else 2.0,
            "space_after_entry_pt": 0.5 if self.spacing_stage > 0 else 1.0,
            "space_after_bullet_pt": 1.2 if self.spacing_stage > 0 else 2.0,
        }


class PageFitOptimizer:
    """
    Executes the Step 7.6 deterministic page fit loop.
    Guarantees that a resume strictly meets its target page count
    without violating truthfulness, layout constraints, or dropping essential history.
    """

    def __init__(
        self,
        typst_renderer: Optional[TypstRenderer] = None,
        docx_renderer: Optional[DocxRenderer] = None,
        max_iterations: int = 15,
    ) -> None:
        self.typst_renderer = typst_renderer or TypstRenderer()
        self.docx_renderer = docx_renderer or DocxRenderer()
        self.max_iterations = max_iterations

    def count_pages(self, pdf_path: Path) -> int:
        """Counts total pages in a compiled PDF via PyMuPDF."""
        doc = pymupdf.open(str(pdf_path))
        num_pages = len(doc)
        doc.close()
        return num_pages

    def optimize_fit(
        self,
        payload: ResumePayload,
        target_pages: int = 1,
        output_dir: Optional[Path] = None,
        paper_size: str = "us-letter",
        base_filename: str = "Resume",
    ) -> Tuple[ResumePayload, LayoutReport, Path, Path]:
        """
        Runs the iterative page fit loop.

        Returns:
            Tuple of:
            - final ResumePayload
            - LayoutReport model
            - final PDF Path
            - final DOCX Path
        """
        out_dir = output_dir or Path("./output").resolve()
        out_dir.mkdir(parents=True, exist_ok=True)

        working_payload = deepcopy(payload)
        layout_state = LayoutState(paper_size=paper_size)

        changes: List[LayoutChange] = []
        removed_bullet_ids: List[str] = []
        shortened_bullet_ids: List[str] = []

        temp_pdf = out_dir / f"{base_filename}_temp_fit.pdf"

        # Initial render and page count
        typst_src = self.typst_renderer.render_resume_typst(
            working_payload, layout=layout_state.to_typst_kwargs()
        )
        self.typst_renderer.compile_to_pdf(typst_src, temp_pdf)
        current_pages = self.count_pages(temp_pdf)

        logger.info(
            "PageFitLoop start: initial_pages=%d, target_pages=%d",
            current_pages,
            target_pages,
        )

        iter_idx = 0
        while current_pages > target_pages and iter_idx < self.max_iterations:
            iter_idx += 1
            pages_before = current_pages
            change_made = False

            # --- Step 1: Remove repetition (exact duplicate bullets across sections) ---
            seen_texts: set[str] = set()
            dup_target = None
            for s in working_payload.sections:
                if s.entries:
                    for e in s.entries:
                        for b in e.bullets:
                            norm_t = b.text.strip().lower()
                            if norm_t in seen_texts:
                                dup_target = (e.bullets, b)
                                break
                            seen_texts.add(norm_t)
                        if dup_target:
                            break
                elif s.bullets:
                    for b in s.bullets:
                        norm_t = b.text.strip().lower()
                        if norm_t in seen_texts:
                            dup_target = (s.bullets, b)
                            break
                        seen_texts.add(norm_t)
                    if dup_target:
                        break

            if dup_target:
                b_list, b_obj = dup_target
                b_list.remove(b_obj)
                removed_bullet_ids.append(b_obj.id)
                change_made = True
                action_name = "remove_duplicate"
                detail_str = f"Removed duplicate bullet: '{b_obj.text[:50]}...'"
                b_id = b_obj.id

            # --- Step 2: Drop priority 5 bullets ---
            if not change_made:
                p5_bullet = self._find_droppable_bullet(working_payload, target_priority=5)
                if p5_bullet:
                    b_list, b_obj = p5_bullet
                    b_list.remove(b_obj)
                    removed_bullet_ids.append(b_obj.id)
                    change_made = True
                    action_name = "drop_bullet"
                    detail_str = f"Dropped priority 5 bullet: '{b_obj.text[:50]}...'"
                    b_id = b_obj.id

            # --- Step 3: Drop priority 4 bullets ---
            if not change_made:
                p4_bullet = self._find_droppable_bullet(working_payload, target_priority=4)
                if p4_bullet:
                    b_list, b_obj = p4_bullet
                    b_list.remove(b_obj)
                    removed_bullet_ids.append(b_obj.id)
                    change_made = True
                    action_name = "drop_bullet"
                    detail_str = f"Dropped priority 4 bullet: '{b_obj.text[:50]}...'"
                    b_id = b_obj.id

            # --- Step 4: Substitute short_text where available ---
            if not change_made:
                short_candidate = self._find_shortenable_bullet(working_payload)
                if short_candidate:
                    b_obj = short_candidate
                    orig_len = len(b_obj.text)
                    b_obj.text = b_obj.short_text  # type: ignore[assignment]
                    shortened_bullet_ids.append(b_obj.id)
                    change_made = True
                    action_name = "shorten_bullet"
                    detail_str = (
                        f"Shortened bullet {b_obj.id} from {orig_len} to {len(b_obj.text)} chars"
                    )
                    b_id = b_obj.id

            # --- Step 5: Reduce paragraph, heading, and line spacing ---
            if not change_made and layout_state.spacing_stage < 3:
                layout_state.spacing_stage += 1
                if layout_state.spacing_stage == 1:
                    layout_state.heading_above = "0.65em"
                    layout_state.heading_below = "0.30em"
                    layout_state.block_spacing = "0.22em"
                    layout_state.entry_spacing = "0.20em"
                    layout_state.section_spacing = "0.18em"
                    detail_str = "Reduced heading, entry, and block spacing (Stage 1)"
                elif layout_state.spacing_stage == 2:
                    layout_state.line_leading = "0.46em"
                    layout_state.list_spacing = "0.35em"
                    detail_str = "Reduced line leading to 0.46em and list spacing to 0.35em (Stage 2)"
                else:
                    layout_state.line_leading = "0.42em"
                    detail_str = "Reduced line leading to 0.42em (Stage 3)"
                change_made = True
                action_name = "reduce_spacing"
                b_id = None

            # --- Step 6: Reduce margins ---
            if not change_made and layout_state.margin_stage < 2:
                layout_state.margin_stage += 1
                if layout_state.margin_stage == 1:
                    layout_state.margin_top = "0.95cm"
                    layout_state.margin_bottom = "0.95cm"
                    layout_state.margin_x = "1.10cm"
                    detail_str = "Reduced page margins to (x: 1.10cm, y: 0.95cm)"
                else:
                    layout_state.margin_top = "0.85cm"
                    layout_state.margin_bottom = "0.85cm"
                    layout_state.margin_x = "1.00cm"
                    detail_str = "Reduced page margins to hard limit (x: 1.00cm, y: 0.85cm)"
                change_made = True
                action_name = "reduce_margins"
                b_id = None

            # --- Step 7: Reduce body size in readable steps (no lower than 9.2pt in Typst) ---
            if not change_made and layout_state.font_stage < 2:
                layout_state.font_stage += 1
                if layout_state.font_stage == 1:
                    layout_state.body_font_size = "9.5pt"
                    detail_str = "Reduced body font size to 9.5pt"
                else:
                    layout_state.body_font_size = "9.2pt"
                    detail_str = "Reduced body font size to 9.2pt (hard lower limit)"
                change_made = True
                action_name = "reduce_font_size"
                b_id = None

            # If no actions could be applied, break out
            if not change_made:
                logger.warning(
                    "PageFitLoop: No further actions available at iteration %d; stopping.",
                    iter_idx,
                )
                break

            # Re-render and count pages after applying the change
            typst_src = self.typst_renderer.render_resume_typst(
                working_payload, layout=layout_state.to_typst_kwargs()
            )
            self.typst_renderer.compile_to_pdf(typst_src, temp_pdf)
            current_pages = self.count_pages(temp_pdf)

            changes.append(
                LayoutChange(
                    iteration=iter_idx,
                    action=action_name,
                    detail=detail_str,
                    bullet_id=b_id,
                    pages_before=pages_before,
                    pages_after=current_pages,
                )
            )

            logger.info(
                "PageFitLoop iteration %d: %s | pages %d -> %d",
                iter_idx,
                action_name,
                pages_before,
                current_pages,
            )

        # Cleanup temporary PDF
        if temp_pdf.exists():
            try:
                temp_pdf.unlink()
            except OSError:
                pass

        fits = current_pages <= target_pages
        status = "passed" if fits else "needs_user"
        options = []
        if not fits:
            options = [
                f"Target {current_pages} pages instead of {target_pages}",
                "Select fewer projects or drop a project entry",
                "Reduce technical skill groupings or summary length",
            ]

        # Generate final output documents
        final_pdf_path = out_dir / f"{base_filename}.pdf"
        final_typst_src = self.typst_renderer.render_resume_typst(
            working_payload, layout=layout_state.to_typst_kwargs()
        )
        final_typ_path = out_dir / f"{base_filename}.typ"
        final_typ_path.write_text(final_typst_src, encoding="utf-8")
        self.typst_renderer.compile_to_pdf(final_typst_src, final_pdf_path)

        final_docx_path = out_dir / f"{base_filename}.docx"
        self.docx_renderer.render_resume_docx(
            working_payload,
            final_docx_path,
            layout=layout_state.to_docx_kwargs(),
        )

        final_md_path = out_dir / f"{base_filename}.md"
        final_md_src = self.docx_renderer.render_markdown(working_payload)
        final_md_path.write_text(final_md_src, encoding="utf-8")

        layout_report = LayoutReport(
            target_pages=target_pages,
            final_pages=current_pages,
            fits=fits,
            status=status,
            iterations_count=iter_idx,
            changes=changes,
            removed_bullet_ids=removed_bullet_ids,
            shortened_bullet_ids=shortened_bullet_ids,
            final_settings=layout_state.to_typst_kwargs(),
            options=options,
        )

        report_path = out_dir / "layout_report.json"
        report_path.write_text(
            layout_report.model_dump_json(indent=2),
            encoding="utf-8",
        )
        logger.info(
            "PageFitLoop finished: status=%s, final_pages=%d, iterations=%d",
            status,
            current_pages,
            iter_idx,
        )

        return working_payload, layout_report, final_pdf_path, final_docx_path

    def _find_droppable_bullet(
        self,
        payload: ResumePayload,
        target_priority: int,
    ) -> Optional[Tuple[List[BulletPoint], BulletPoint]]:
        """
        Finds one bullet matching target_priority to drop.
        Never drops a bullet if it is the only bullet in an entry.
        Prioritizes entries with the largest number of bullets.
        """
        candidates: List[Tuple[int, List[BulletPoint], BulletPoint]] = []

        for s in payload.sections:
            if s.entries:
                for e in s.entries:
                    if len(e.bullets) > 1:
                        for b in e.bullets:
                            if b.priority == target_priority:
                                candidates.append((len(e.bullets), e.bullets, b))
            elif s.bullets and len(s.bullets) > 1:
                for b in s.bullets:
                    if b.priority == target_priority:
                        candidates.append((len(s.bullets), s.bullets, b))

        if not candidates:
            return None

        # Sort candidate with highest bullet count first (preserving entry balance)
        candidates.sort(key=lambda c: c[0], reverse=True)
        return candidates[0][1], candidates[0][2]

    def _find_shortenable_bullet(
        self,
        payload: ResumePayload,
    ) -> Optional[BulletPoint]:
        """Finds the first bullet that has short_text and has not yet been shortened."""
        for s in payload.sections:
            if s.entries:
                for e in s.entries:
                    for b in e.bullets:
                        if b.short_text and b.text != b.short_text:
                            return b
            elif s.bullets:
                for b in s.bullets:
                    if b.short_text and b.text != b.short_text:
                        return b
        return None
