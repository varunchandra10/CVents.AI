"""
ingest.py — CVents.AI Factory Agent-1 (JD Intake & Clarifier)
Single entry point for raw Job Description ingestion.
Validates, sanitizes, parses, and detects missing/ambiguous JD fields
before passing an immutable IngestedJD contract to Agent-2, Agent-3, and Agent-4.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from backend.core.logging import get_logger
from backend.factory.contracts import (
    AgentResult,
    ClarificationQuestion,
    FactorySession,
    FactoryState,
    IngestedJD,
)
from backend.generation.jd_parser import JDParser, ParsedJD
from backend.ingestion.injection_scrubber import InjectionScrubber

logger = get_logger("cvents.factory.ingest")

MIN_JD_CHARS = 40
MAX_JD_CHARS = 50_000
MIN_DISTINCT_WORDS = 5


class Agent1Ingestor:
    """
    Agent-1: JD Intake & Clarifier.
    Validates raw JD text, scrubs indirect prompt injections, parses structured
    requirements, and pauses for user clarification if critical fields are missing.
    """

    def __init__(
        self,
        jd_parser: Optional[JDParser] = None,
        scrubber: Optional[InjectionScrubber] = None,
    ) -> None:
        self.jd_parser = jd_parser or JDParser()
        self.scrubber = scrubber or InjectionScrubber()

    @staticmethod
    def _is_gibberish(text: str) -> bool:
        """Detects repetitive or non-lexical input that cannot be a real JD."""
        alpha_words = re.findall(r"[A-Za-z]{2,}", text)
        distinct_words = {w.lower() for w in alpha_words}
        if len(distinct_words) < MIN_DISTINCT_WORDS:
            return True
        # Check for single-character spam (e.g. 'aaaaaa...')
        non_ws = re.sub(r"\s+", "", text)
        if non_ws and len(set(non_ws.lower())) < 6:
            return True
        return False

    @staticmethod
    def _extract_explicit_company(raw_text: str, parsed_company: Optional[str]) -> Optional[str]:
        """Refines company extraction when LLM or regex fallback leaves it blank."""
        if parsed_company and parsed_company.strip().lower() not in {"", "company", "unknown", "n/a", "none"}:
            return parsed_company.strip()

        patterns = [
            r"(?im)^company\s*[:\-]\s*([A-Z][A-Za-z0-9&\.\-\s]{1,40})$",
            r"(?im)^organization\s*[:\-]\s*([A-Z][A-Za-z0-9&\.\-\s]{1,40})$",
            r"\b(?:at|join)\s+([A-Z][A-Za-z0-9&\.\-]{2,30}(?:\s+[A-Z][A-Za-z0-9&\.\-]{1,20})?)\b",
        ]
        for pat in patterns:
            m = re.search(pat, raw_text)
            if m:
                candidate = m.group(1).strip(" .,-")
                if candidate.lower() not in {"our", "the", "a", "an", "this", "company"}:
                    return candidate
        return None

    @staticmethod
    def _is_role_ambiguous(raw_text: str, role_title: str) -> bool:
        """Checks whether role_title was a generic fallback rather than stated in the JD."""
        clean_role = (role_title or "").strip()
        if not clean_role or clean_role.lower() in {"unknown", "n/a", "none", "role"}:
            return True
        if clean_role.lower() == "software engineer" and "software engineer" not in raw_text.lower():
            return True
        return False

    async def ingest(
        self,
        raw_jd: str,
        source_filename: Optional[str] = None,
        include_cover_letter: bool = False,
        session: Optional[FactorySession] = None,
    ) -> AgentResult[FactorySession]:
        """
        Ingests and validates a raw Job Description into a FactorySession.
        Transitions to AWAITING_JD_CLARIFICATION if critical info is missing,
        or RETRIEVING if ready for Agent-2.
        """
        active_session = session or FactorySession(include_cover_letter=include_cover_letter)
        warnings: List[str] = []

        if raw_jd is None or not isinstance(raw_jd, str) or not raw_jd.strip():
            active_session.error_code = "JD_INVALID_INPUT"
            active_session.error_message = "Job description is empty. Paste a valid JD to continue."
            active_session.transition_to(FactoryState.FAILED)
            return AgentResult.failure(
                error_code="JD_INVALID_INPUT",
                user_message=active_session.error_message,
                recoverable=True,
            )

        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw_jd).strip()

        if len(cleaned) < MIN_JD_CHARS:
            active_session.error_code = "JD_INVALID_INPUT"
            active_session.error_message = (
                f"Job description is too short ({len(cleaned)} chars; minimum {MIN_JD_CHARS}). "
                "Please paste the full job description."
            )
            active_session.transition_to(FactoryState.FAILED)
            return AgentResult.failure(
                error_code="JD_INVALID_INPUT",
                user_message=active_session.error_message,
                recoverable=True,
            )

        if self._is_gibberish(cleaned):
            active_session.error_code = "JD_INVALID_INPUT"
            active_session.error_message = (
                "Job description does not contain enough recognizable words. "
                "Please paste a valid job description."
            )
            active_session.transition_to(FactoryState.FAILED)
            return AgentResult.failure(
                error_code="JD_INVALID_INPUT",
                user_message=active_session.error_message,
                recoverable=True,
            )

        if len(cleaned) > MAX_JD_CHARS:
            warnings.append(
                f"Job description exceeded {MAX_JD_CHARS:,} characters and was safely truncated."
            )
            cleaned = cleaned[:MAX_JD_CHARS]

        # Prompt-injection guard
        scrub_result = self.scrubber.scrub(
            cleaned,
            payload_id=f"jd-{active_session.session_id[:8]}",
            payload_type="job_description",
        )
        if not scrub_result.passed:
            active_session.error_code = "JD_INJECTION_DETECTED"
            active_session.error_message = (
                "Potential prompt-injection instructions were detected in the JD text "
                f"({', '.join(scrub_result.patterns_matched)}). Remove those lines and retry."
            )
            active_session.transition_to(FactoryState.FAILED)
            return AgentResult.failure(
                error_code="JD_INJECTION_DETECTED",
                user_message=active_session.error_message,
                recoverable=True,
                warnings=warnings,
            )

        # Parse structured JD (LLM with automatic deterministic fallback)
        try:
            parsed: ParsedJD = await self.jd_parser.parse(cleaned)
        except Exception as exc:
            logger.warning("agent1_parse_exception_using_fallback", error=str(exc))
            warnings.append("LLM JD parser unavailable; used deterministic regex parser.")
            parsed = self.jd_parser._regex_fallback(cleaned)

        normalized_must = JDParser.expand_acronym_pairs(parsed.must_have_skills)
        normalized_nice = JDParser.expand_acronym_pairs(parsed.nice_to_have_skills)
        company_name = self._extract_explicit_company(cleaned, parsed.company_name)
        role_ambiguous = self._is_role_ambiguous(cleaned, parsed.role_title)

        questions: List[ClarificationQuestion] = []
        if role_ambiguous:
            questions.append(
                ClarificationQuestion(
                    id="jd_role_title",
                    agent="agent-1",
                    field="role_title",
                    prompt="The exact job title was not clear in the JD. What role title are you applying for?",
                    required=True,
                    suggested_default=parsed.role_title or "AI / Software Engineer",
                )
            )
        if not company_name:
            questions.append(
                ClarificationQuestion(
                    id="jd_company_name",
                    agent="agent-1",
                    field="company_name",
                    prompt="The company name was not found in the JD. Which company is this application for?",
                    required=True,
                    suggested_default="Target Company",
                )
            )
        if not normalized_must:
            questions.append(
                ClarificationQuestion(
                    id="jd_must_have_skills",
                    agent="agent-1",
                    field="must_have_skills",
                    prompt="No specific technical skills were detected in the JD. List 2–6 key skills or technologies required (comma-separated).",
                    required=True,
                    suggested_default="Python, FastAPI, Docker",
                )
            )

        ingested = IngestedJD(
            raw_text=raw_jd,
            sanitized_text=cleaned,
            role_title=parsed.role_title.strip() if not role_ambiguous else "",
            company_name=company_name or "",
            seniority=parsed.seniority,
            engineering_domain=parsed.engineering_domain,
            must_have_skills=normalized_must,
            nice_to_have_skills=normalized_nice,
            ats_keyword_phrases=parsed.ats_keyword_phrases,
            inferred_team_context=parsed.inferred_team_context,
            source_filename=source_filename,
            clarified=len(questions) == 0,
            warnings=warnings,
        )
        active_session.ingested_jd = ingested

        if questions:
            active_session.clarification_questions = questions
            active_session.transition_to(FactoryState.AWAITING_JD_CLARIFICATION)
            return AgentResult.success(
                active_session,
                user_message="Agent-1 needs clarification on missing JD details before proceeding.",
                warnings=warnings,
            )

        active_session.clarification_questions = []
        active_session.transition_to(FactoryState.RETRIEVING)
        return AgentResult.success(
            active_session,
            user_message="JD ingested cleanly by Agent-1 and ready for Agent-2.",
            warnings=warnings,
        )

    def apply_clarifications(
        self,
        session: FactorySession,
        answers: Dict[str, Any],
    ) -> AgentResult[FactorySession]:
        """
        Applies user answers to Agent-1's clarification questions and finalizes IngestedJD.
        """
        if session.state != FactoryState.AWAITING_JD_CLARIFICATION or not session.ingested_jd:
            return AgentResult.failure(
                error_code="INVALID_STATE",
                user_message="Session is not awaiting JD clarification.",
                recoverable=False,
            )

        jd = session.ingested_jd
        updated_role = str(answers.get("role_title") or answers.get("jd_role_title") or jd.role_title).strip()
        updated_company = str(answers.get("company_name") or answers.get("jd_company_name") or jd.company_name).strip()

        raw_skills = answers.get("must_have_skills") or answers.get("jd_must_have_skills")
        if isinstance(raw_skills, str):
            skill_list = [s.strip() for s in raw_skills.split(",") if s.strip()]
        elif isinstance(raw_skills, list):
            skill_list = [str(s).strip() for s in raw_skills if str(s).strip()]
        else:
            skill_list = jd.must_have_skills

        normalized_skills = JDParser.expand_acronym_pairs(skill_list)

        if not updated_role:
            return AgentResult.failure(
                error_code="CLARIFICATION_INCOMPLETE",
                user_message="Please provide a role title to continue.",
                recoverable=True,
            )
        if not updated_company:
            return AgentResult.failure(
                error_code="CLARIFICATION_INCOMPLETE",
                user_message="Please provide a company name to continue.",
                recoverable=True,
            )
        if not normalized_skills:
            return AgentResult.failure(
                error_code="CLARIFICATION_INCOMPLETE",
                user_message="Please provide at least one required skill to continue.",
                recoverable=True,
            )

        session.ingested_jd = jd.model_copy(
            update={
                "role_title": updated_role,
                "company_name": updated_company,
                "must_have_skills": normalized_skills,
                "clarified": True,
            }
        )
        session.clarification_questions = []
        session.transition_to(FactoryState.RETRIEVING)
        return AgentResult.success(
            session,
            user_message="JD clarifications applied. Ready for Agent-2.",
            warnings=jd.warnings,
        )
