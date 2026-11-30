"""
agent3_builder.py — CVents.AI Factory Agent-3 (Word DOCX Builder)
Assembles ResumePayload from IngestedJD + RetrievedContext (+ optional Agent-4
user-approved updates), renders {First_Last}_Resume.docx atomically with
locked-file fallback (_v2.docx), and verifies 0-table / 0-textbox XML integrity.
"""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

from backend.core.logging import get_logger
from backend.factory.contracts import (
    AgentResult,
    BuildArtifact,
    FactorySession,
    FactoryState,
    IngestedJD,
    RetrievedContext,
)
from backend.generation.docx_renderer import DocxRenderer
from backend.generation.page_fit_optimizer import LayoutState, PageFitOptimizer
from backend.generation.typst_renderer import TypstRenderer
from backend.generation.verifier import IndependentVerifier
from backend.schemas.generation import (
    ApprovalStatus,
    BulletPoint,
    ResumeEntry,
    ResumePayload,
    ResumeSection,
    ResumeTemplate,
    VerificationFinding,
)

logger = get_logger("cvents.factory.agent3_builder")


class Agent3DocxBuilder:
    """
    Agent-3: ATS-Safe Word (.docx) Resume Builder.
    """

    def __init__(
        self,
        docx_renderer: Optional[DocxRenderer] = None,
        typst_renderer: Optional[TypstRenderer] = None,
        verifier: Optional[IndependentVerifier] = None,
    ) -> None:
        self.docx_renderer = docx_renderer or DocxRenderer()
        self.typst_renderer = typst_renderer or TypstRenderer()
        self.verifier = verifier or IndependentVerifier()

    @staticmethod
    def _build_resume_payload(session: FactorySession) -> ResumePayload:
        jd: IngestedJD = session.ingested_jd  # type: ignore[assignment]
        ctx: RetrievedContext = session.retrieved_context  # type: ignore[assignment]

        # 1. Education entries
        edu_entries: List[ResumeEntry] = []
        for ed in ctx.education:
            deg = ed.get("degree") or "Degree"
            field = ed.get("field_of_study") or ""
            title = f"{deg} in {field}".strip() if field else deg
            sub = f"CGPA: {ed['gpa']}" if ed.get("gpa") else None
            edu_entries.append(
                ResumeEntry(
                    title=title,
                    organization=ed.get("institution") or "",
                    date_range=ed.get("date_range"),
                    sub_details=sub,
                )
            )

        # 2. Technical Skills block (vault skills + user-approved skills from Agent-4)
        combined_skills = list(
            dict.fromkeys(
                ctx.matched_skills
                + session.user_approved_skills
                + ctx.all_vault_skills
            )
        )
        core_list = [s for s in combined_skills if s in set(ctx.matched_skills + session.user_approved_skills)]
        other_list = [s for s in combined_skills if s not in set(core_list)]

        skill_lines: List[str] = []
        if core_list:
            skill_lines.append(f"• Target & Core Stack: {', '.join(core_list[:14])}")
        if other_list:
            skill_lines.append(f"• Additional Technologies: {', '.join(other_list[:14])}")
        technical_skills_text = "\n".join(skill_lines) if skill_lines else "• Core Engineering Stack: Python, FastAPI, Docker"

        # 3. Project entries & grounded bullets
        project_entries: List[ResumeEntry] = []
        all_bullets: List[BulletPoint] = []
        blt_counter = 1

        for idx, proj in enumerate(ctx.matched_projects[:4], start=1):
            proj_bullets: List[BulletPoint] = []
            raw_bullets = list(proj.bullets[:4])
            # If user supplied a project note during Agent-4 loop-back, attach to top project
            if idx == 1 and session.user_notes:
                for skill_key, note_val in session.user_notes.items():
                    clean_note = note_val.strip().lstrip("•-* ").strip()
                    if clean_note:
                        raw_bullets.append(clean_note)

            for b_text in raw_bullets:
                clean_b = re.sub(r"^[•\-\*]\s*", "", b_text.strip())
                if len(clean_b) < 10:
                    continue
                if len(clean_b) > 250:
                    clean_b = clean_b[:247].rstrip() + "..."
                has_num = bool(re.search(r"\d+(?:\.\d+)?[%xX+KkMm]?", clean_b))
                ev_id = f"EVD-{idx:04d}-{blt_counter:04d}"
                first_word = re.sub(r"[^A-Za-z]", "", clean_b.split()[0]) if clean_b.split() else ""
                action_verb = first_word if len(first_word) >= 2 else "Built"
                bp = BulletPoint(
                    id=f"BLT-2026-{blt_counter:04d}",
                    text=clean_b,
                    action_verb=action_verb,
                    primary_evidence_id=ev_id,
                    contains_metric=has_num,
                    metric_evidence_id=ev_id if has_num else None,
                    priority=1 if idx <= 2 else 3,
                )
                proj_bullets.append(bp)
                all_bullets.append(bp)
                blt_counter += 1

            project_entries.append(
                ResumeEntry(
                    title=proj.title,
                    organization=proj.role or "Lead Developer",
                    tech_stack=", ".join(proj.technologies[:5]) if proj.technologies else None,
                    date_range=proj.date_range,
                    bullets=proj_bullets,
                )
            )

        # 4. Professional Summary (concise, grounded, action-oriented)
        top_proj_names = ", ".join(p.title for p in ctx.matched_projects[:2])
        top_skills_str = ", ".join((core_list or combined_skills)[:5])
        summary_text = (
            f"{jd.seniority} {jd.role_title} candidate with hands-on experience in {top_skills_str}. "
            f"Built and shipped production systems including {top_proj_names or 'end-to-end AI and backend platforms'}."
        )[:390].strip()

        sections = [
            ResumeSection(section_name="Summary", display_order=1, free_text=summary_text),
            ResumeSection(section_name="Skills", display_order=2, free_text=technical_skills_text),
            ResumeSection(section_name="Projects", display_order=3, entries=project_entries, bullets=all_bullets),
            ResumeSection(section_name="Education", display_order=4, entries=edu_entries),
        ]

        return ResumePayload(
            id="RSM-2026-0001",
            job_id=f"JOB-{session.session_id[:8]}",
            profile_id="PRF-2026-0001",
            profile_revision=1,
            match_result_id=f"MAT-{session.session_id[:8]}",
            template=ResumeTemplate.STUDENT_TECHNICAL,
            candidate_name=ctx.candidate_name,
            candidate_role_subtitle=f"{jd.role_title} | {' • '.join((core_list or combined_skills)[:4])}",
            candidate_email=ctx.candidate_email,
            candidate_phone=ctx.candidate_phone,
            candidate_location=ctx.candidate_location,
            candidate_github=ctx.github_url,
            candidate_linkedin=ctx.linkedin_url,
            candidate_portfolio=ctx.portfolio_url,
            candidate_orcid=ctx.orcid_url,
            professional_summary=summary_text,
            sections=sections,
            targeted_keywords=jd.must_have_skills,
            keywords_covered=core_list[:6],
            generation_model="factory-agent3-v1",
            generation_temperature=0.0,
            generated_at=datetime.now(timezone.utc),
            approval_status=ApprovalStatus.PENDING,
        )

    def _write_docx_atomic(
        self,
        payload: ResumePayload,
        target_docx: Path,
        docx_kwargs: Dict[str, Any],
    ) -> tuple[Path, List[str]]:
        """
        Renders DOCX to a temp file and atomically swaps it into target_docx.
        If target_docx is locked (PermissionError), falls back to _v2.docx, _v3.docx, etc.
        """
        warnings: List[str] = []
        tmp_docx = target_docx.with_name(f".{target_docx.stem}.tmp.docx")
        self.docx_renderer.render_resume_docx(payload, tmp_docx, layout=docx_kwargs)

        try:
            os.replace(tmp_docx, target_docx)
            return target_docx, warnings
        except PermissionError:
            # Target is locked (e.g. open in Microsoft Word / OneDrive sync)
            version = 2
            while version <= 20:
                candidate = target_docx.with_name(f"{target_docx.stem}_v{version}.docx")
                try:
                    os.replace(tmp_docx, candidate)
                    warnings.append(
                        f"Target file '{target_docx.name}' was locked; saved as '{candidate.name}' instead."
                    )
                    return candidate, warnings
                except PermissionError:
                    version += 1
            if tmp_docx.exists():
                tmp_docx.unlink(missing_ok=True)
            raise

    def build(
        self,
        session: FactorySession,
        output_dir: Optional[Path] = None,
        target_pages: int = 2,
    ) -> AgentResult[FactorySession]:
        """
        Builds the Word (.docx) resume (plus optional PDF/Markdown) and verifies
        its XML structure is 100% free of tables and text boxes.
        Transitions session BUILDING_DOCX -> SCORING_ATS on success.
        """
        if (
            session.state != FactoryState.BUILDING_DOCX
            or not session.ingested_jd
            or not session.retrieved_context
        ):
            return AgentResult.failure(
                error_code="INVALID_STATE",
                user_message="Session is not in BUILDING_DOCX state or lacks retrieved context.",
                recoverable=False,
            )

        out_dir = (output_dir or Path("./output")).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        warnings: List[str] = []

        payload = self._build_resume_payload(session)
        clean_name = re.sub(r"[^\w\-]", "_", payload.candidate_name.strip().title()).strip("_") or "Candidate"
        base_fn = f"{clean_name}_Resume"
        target_docx = out_dir / f"{base_fn}.docx"
        target_md = out_dir / f"{base_fn}.md"
        pdf_path_str: Optional[str] = None

        # 1. Run PageFitOptimizer if Typst is available; fall back to direct DOCX if Typst fails
        docx_kwargs = LayoutState().to_docx_kwargs()
        try:
            optimizer = PageFitOptimizer(
                typst_renderer=self.typst_renderer,
                docx_renderer=self.docx_renderer,
            )
            optimized_payload, layout_report, pdf_path, _ = optimizer.optimize_fit(
                payload=payload,
                target_pages=target_pages,
                output_dir=out_dir,
                base_filename=base_fn,
            )
            payload = optimized_payload
            docx_kwargs = layout_report.final_layout.to_docx_kwargs() if hasattr(layout_report, "final_layout") else docx_kwargs
            if pdf_path and Path(pdf_path).exists():
                pdf_path_str = str(pdf_path)
        except Exception as exc:
            logger.warning("agent3_typst_pagefit_skipped", error=str(exc))
            warnings.append(f"PDF page-fit optimizer skipped ({exc}); generated DOCX directly.")

        # 2. Atomic DOCX write with locked-file fallback
        try:
            final_docx, lock_warnings = self._write_docx_atomic(payload, target_docx, docx_kwargs)
            warnings.extend(lock_warnings)
        except Exception as exc:
            msg = f"Failed to write Word document '{target_docx.name}': {exc}"
            session.error_code = "DOCX_WRITE_FAILED"
            session.error_message = msg
            session.transition_to(FactoryState.FAILED)
            return AgentResult.failure(
                error_code="DOCX_WRITE_FAILED",
                user_message=msg,
                recoverable=True,
                warnings=warnings,
            )

        # 3. Markdown export
        try:
            md_text = self.docx_renderer.render_markdown(payload)
            target_md.write_text(md_text, encoding="utf-8")
        except Exception as exc:
            warnings.append(f"Markdown export warning: {exc}")

        # 4. Verify DOCX XML structure (0 tables, 0 text boxes)
        xml_findings: List[VerificationFinding] = []
        idx = 1

        def _collect_finding(check: str, severity: str, location: str, detail: str, route_to: str = "S7") -> None:
            nonlocal idx
            xml_findings.append(
                VerificationFinding(
                    id=f"V{idx:02d}",
                    check=check,
                    severity=severity,
                    location=location,
                    detail=detail,
                    route_to=route_to,
                )
            )
            idx += 1

        self.verifier._check_docx_structure(final_docx, _collect_finding)
        xml_clean = not any(f.severity == "blocker" for f in xml_findings)
        if not xml_clean:
            msg = "Generated DOCX failed ATS XML structure check: " + "; ".join(f.detail for f in xml_findings)
            session.error_code = "DOCX_XML_INVALID"
            session.error_message = msg
            session.transition_to(FactoryState.FAILED)
            return AgentResult.failure(
                error_code="DOCX_XML_INVALID",
                user_message=msg,
                recoverable=False,
                warnings=warnings,
            )

        artifact = BuildArtifact(
            docx_path=str(final_docx),
            pdf_path=pdf_path_str,
            markdown_path=str(target_md) if target_md.exists() else None,
            iteration=session.loop_count + 1,
            xml_clean=xml_clean,
            warnings=warnings,
        )
        session.build_artifact = artifact
        session.transition_to(FactoryState.SCORING_ATS)
        return AgentResult.success(
            session,
            user_message=f"Agent-3 built '{final_docx.name}' (XML clean, iteration {artifact.iteration}).",
            warnings=warnings,
        )
