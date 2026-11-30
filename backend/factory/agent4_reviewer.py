"""
agent4_reviewer.py — CVents.AI Factory Agent-4 (ATS Scorer & Personalized Gap Reviewer)
Reads the generated .docx directly, computes weighted ATS match against IngestedJD,
and either passes the resume + itemized report (>= 90%) or generates personalized
questions grounded in the user's vault projects (< 90%).
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import List, Optional, Tuple
import docx

from backend.core.logging import get_logger
from backend.factory.agent2_retriever import _skill_in_text
from backend.factory.contracts import (
    AgentResult,
    AtsReviewResult,
    ClarificationQuestion,
    FactorySession,
    FactoryState,
    IngestedJD,
    RetrievedContext,
)

logger = get_logger("cvents.factory.agent4_reviewer")

ATS_PASS_THRESHOLD = 90.0


class Agent4AtsReviewer:
    """
    Agent-4: Direct DOCX ATS Scorer & Personalized Gap Reviewer.
    """

    @staticmethod
    def extract_docx_text(docx_path: Path) -> str:
        """
        Extracts all visible paragraph text (including hyperlink runs) directly
        from the generated .docx file, mirroring how an ATS parses a Word file.
        """
        document = docx.Document(str(docx_path))
        lines: List[str] = []
        for para in document.paragraphs:
            # Collect standard runs + hyperlink child text (<w:t>) in document order
            text_parts = [t.text for t in para._p.iter() if t.tag.endswith("}t") and t.text]
            line = "".join(text_parts).strip()
            if line:
                lines.append(line)
        return "\n".join(lines)

    @staticmethod
    def _score_bucket(items: List[str], corpus_lower: str) -> Tuple[List[str], List[str], float]:
        if not items:
            return [], [], 1.0
        matched: List[str] = []
        missing: List[str] = []
        for item in items:
            if _skill_in_text(item, corpus_lower):
                matched.append(item)
            else:
                missing.append(item)
        ratio = len(matched) / len(items)
        return matched, missing, ratio

    @staticmethod
    def _build_report_markdown(
        jd: IngestedJD,
        score: float,
        passed: bool,
        matched: List[str],
        missing_must: List[str],
        missing_nice: List[str],
        missing_phrases: List[str],
        docx_name: str,
    ) -> str:
        status_label = "PASSED (>= 90%)" if passed else "BELOW THRESHOLD (< 90%)"
        lines = [
            f"# ATS Match & Gap Report — {jd.role_title} at {jd.company_name}",
            "",
            f"- **Resume File:** `{docx_name}`",
            f"- **ATS Match Score:** **{score:.1f}%** ({status_label})",
            f"- **Matched Skills ({len(matched)}):** {', '.join(matched) if matched else 'None'}",
            f"- **Missing Must-Have Skills ({len(missing_must)}):** {', '.join(missing_must) if missing_must else 'None'}",
            f"- **Missing Nice-to-Have Skills ({len(missing_nice)}):** {', '.join(missing_nice) if missing_nice else 'None'}",
            f"- **Missing ATS Domain Phrases ({len(missing_phrases)}):** {', '.join(missing_phrases) if missing_phrases else 'None'}",
        ]
        return "\n".join(lines)

    @staticmethod
    def _build_personalized_questions(
        missing_must: List[str],
        missing_nice: List[str],
        missing_phrases: List[str],
        ctx: Optional[RetrievedContext],
        current_score: float,
    ) -> List[ClarificationQuestion]:
        top_proj_titles = [p.title for p in (ctx.matched_projects[:2] if ctx else [])]
        proj_ref = (
            f"your projects ({', '.join(top_proj_titles)})"
            if top_proj_titles
            else "your existing experience"
        )

        questions: List[ClarificationQuestion] = []
        priority_gaps = (missing_must + missing_nice + missing_phrases)[:4]
        for idx, gap in enumerate(priority_gaps, start=1):
            questions.append(
                ClarificationQuestion(
                    id=f"ats_gap_{idx}",
                    agent="agent-4",
                    field=gap,
                    prompt=(
                        f"ATS score is {current_score:.1f}% (< 90%). The JD asks for '{gap}', "
                        f"which was not found in your .docx relative to {proj_ref}. "
                        f"Have you worked with '{gap}' and want to add a truthful bullet/skill for it?"
                    ),
                    required=False,
                    suggested_default="SKIP",
                    options=["CONFIRM_ADD", "SKIP"],
                    context=f"Missing JD requirement: {gap}",
                )
            )
        return questions

    def review(self, session: FactorySession) -> AgentResult[FactorySession]:
        """
        Scores the generated .docx against IngestedJD.
        Transitions SCORING_ATS -> COMPLETED (if >= 90% or max_loops reached)
        or SCORING_ATS -> AWAITING_ATS_FEEDBACK (if < 90%).
        """
        if (
            session.state != FactoryState.SCORING_ATS
            or not session.ingested_jd
            or not session.build_artifact
        ):
            return AgentResult.failure(
                error_code="INVALID_STATE",
                user_message="Session is not in SCORING_ATS state or lacks build artifact.",
                recoverable=False,
            )

        docx_path = Path(session.build_artifact.docx_path)
        if not docx_path.exists():
            msg = f"Built DOCX not found at '{docx_path}'."
            session.error_code = "DOCX_MISSING"
            session.error_message = msg
            session.transition_to(FactoryState.FAILED)
            return AgentResult.failure(
                error_code="DOCX_MISSING",
                user_message=msg,
                recoverable=True,
            )

        try:
            docx_text = self.extract_docx_text(docx_path)
        except Exception as exc:
            msg = f"Failed to read DOCX '{docx_path.name}' for ATS scoring: {exc}"
            session.error_code = "DOCX_READ_FAILED"
            session.error_message = msg
            session.transition_to(FactoryState.FAILED)
            return AgentResult.failure(
                error_code="DOCX_READ_FAILED",
                user_message=msg,
                recoverable=True,
            )

        corpus_lower = docx_text.lower()
        jd = session.ingested_jd

        m_must, miss_must, r_must = self._score_bucket(jd.must_have_skills, corpus_lower)
        m_nice, miss_nice, r_nice = self._score_bucket(jd.nice_to_have_skills, corpus_lower)
        m_phr, miss_phr, r_phr = self._score_bucket(jd.ats_keyword_phrases, corpus_lower)

        # Weighted average across populated buckets (70% must_have, 15% nice, 15% phrases)
        weights: List[Tuple[float, float]] = []
        if jd.must_have_skills:
            weights.append((0.70, r_must))
        if jd.nice_to_have_skills:
            weights.append((0.15, r_nice))
        if jd.ats_keyword_phrases:
            weights.append((0.15, r_phr))

        if weights:
            total_w = sum(w for w, _ in weights)
            raw_score = sum(w * r for w, r in weights) / total_w * 100.0
        else:
            raw_score = 100.0

        ats_score = round(min(100.0, max(0.0, raw_score)), 1)
        passed = ats_score >= ATS_PASS_THRESHOLD
        matched_all = list(dict.fromkeys(m_must + m_nice + m_phr))

        report_md = self._build_report_markdown(
            jd=jd,
            score=ats_score,
            passed=passed,
            matched=matched_all,
            missing_must=miss_must,
            missing_nice=miss_nice,
            missing_phrases=miss_phr,
            docx_name=docx_path.name,
        )

        # Exit to COMPLETED if score >= 90% OR max_loops reached
        if passed or session.loop_count >= session.max_loops:
            warnings: List[str] = []
            if not passed and session.loop_count >= session.max_loops:
                warnings.append(
                    f"Reached maximum ATS refinement loops ({session.max_loops}); returning best resume ({ats_score:.1f}%)."
                )
            review = AtsReviewResult(
                ats_score=ats_score,
                passed_threshold=passed,
                matched_skills=matched_all,
                missing_must_have=miss_must,
                missing_nice_to_have=miss_nice,
                missing_ats_phrases=miss_phr,
                personalized_questions=[],
                report_markdown=report_md,
            )
            session.ats_review = review
            session.clarification_questions = []
            session.transition_to(FactoryState.COMPLETED)
            return AgentResult.success(
                session,
                user_message=f"Agent-4 ATS review complete: {ats_score:.1f}%.",
                warnings=warnings,
            )

        # Score < 90% -> generate personalized questions and pause for user feedback
        questions = self._build_personalized_questions(
            missing_must=miss_must,
            missing_nice=miss_nice,
            missing_phrases=miss_phr,
            ctx=session.retrieved_context,
            current_score=ats_score,
        )
        review = AtsReviewResult(
            ats_score=ats_score,
            passed_threshold=False,
            matched_skills=matched_all,
            missing_must_have=miss_must,
            missing_nice_to_have=miss_nice,
            missing_ats_phrases=miss_phr,
            personalized_questions=questions,
            report_markdown=report_md,
        )
        session.ats_review = review
        session.clarification_questions = questions
        session.transition_to(FactoryState.AWAITING_ATS_FEEDBACK)
        return AgentResult.success(
            session,
            user_message=f"Agent-4 ATS score is {ats_score:.1f}% (< 90%). Review personalized questions to improve or pass as-is.",
        )
