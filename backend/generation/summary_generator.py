"""
summary_generator.py — CVents.AI
Resume Professional Summary Generator (Prompt 4 of the ATS pipeline).

Generates a dense, authoritative 3–4 sentence professional summary placed at the
very top of the resume (the primary ATS scan zone and recruiter hook).

Incorporate:
  - Role identity & seniority aligned with target JD
  - 2 to 4 must-have ATS technical keywords
  - Grounded claims from candidate's top ranked projects
  - Zero AI clichés or corporate fluff

Includes deterministic rule-based fallback when the local LLM is degraded.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import jinja2
from pydantic import BaseModel, ConfigDict, Field

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.generation.anti_ai_linter import AntiAILinter
from backend.generation.jd_parser import ParsedJD
from backend.ingestion.injection_scrubber import InjectionScrubber
from backend.llm.base import LLMProvider
from backend.llm.ollama_provider import OllamaProvider

logger = get_logger("cvents.generation.summary_generator")

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

SUMMARY_BANNED_FLUFF: set[str] = {
    "results-driven",
    "passionate developer",
    "passionate engineer",
    "proven track record",
    "motivated self-starter",
    "dynamic engineer",
    "spearheaded",
    "synergy",
    "pivotal role",
    "testament to",
    "delve",
    "leverage",
    "transformative",
    "beacon",
    "tapestry",
    "fast-paced environment",
    "hit the ground running",
    "team player",
    "detail-oriented",
}


# ==============================================================================
# Input & Output Models
# ==============================================================================


class ProjectSummaryContext(BaseModel):
    """Minimal project context for summary synthesis."""

    model_config = ConfigDict(strict=False)

    title: str
    technologies: List[str] = Field(default_factory=list)
    summary_claim: str = ""


# ==============================================================================
# Summary Generator
# ==============================================================================


class ResumeSummaryGenerator:
    """
    Synthesizes an ATS-tailored professional profile statement grounded in verified evidence.
    """

    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        scrubber: Optional[InjectionScrubber] = None,
        jinja_env: Optional[jinja2.Environment] = None,
    ) -> None:
        self.settings = get_settings()
        self.provider = provider or OllamaProvider(
            base_url=self.settings.ollama_base_url,
            default_model=self.settings.primary_model,
        )
        self.scrubber = scrubber or InjectionScrubber()
        self.linter = AntiAILinter()

        if jinja_env:
            self.jinja_env = jinja_env
        else:
            self.jinja_env = jinja2.Environment(
                loader=jinja2.FileSystemLoader(str(PROMPTS_DIR)),
                autoescape=False,
            )

    def _render_prompt(
        self,
        target_role: str,
        seniority: str,
        jd_domain: str,
        must_have_skills: List[str],
        ats_keyword_phrases: List[str],
        top_projects: List[ProjectSummaryContext],
        candidate_name: str = "Candidate",
        years_experience: str = "4+",
    ) -> str:
        """Renders draft_resume_summary.j2."""
        template = self.jinja_env.get_template("draft_resume_summary.j2")
        return template.render(
            target_role=target_role,
            seniority=seniority,
            jd_domain=jd_domain,
            must_have_skills=must_have_skills,
            ats_keyword_phrases=ats_keyword_phrases,
            top_projects=[p.model_dump() for p in top_projects],
            candidate_name=candidate_name,
            years_experience=years_experience,
        )

    async def generate_summary(
        self,
        target_role: str,
        seniority: str,
        jd_domain: str,
        must_have_skills: List[str],
        ats_keyword_phrases: List[str],
        top_projects: List[ProjectSummaryContext],
        candidate_name: str = "Candidate",
        years_experience: str = "4+",
    ) -> str:
        """
        Generates the 3-4 sentence professional summary.
        Attempts LLM completion first with anti-fluff validation, then falls back to rule-based synthesis.
        """
        prompt = self._render_prompt(
            target_role=target_role,
            seniority=seniority,
            jd_domain=jd_domain,
            must_have_skills=must_have_skills,
            ats_keyword_phrases=ats_keyword_phrases,
            top_projects=top_projects,
            candidate_name=candidate_name,
            years_experience=years_experience,
        )

        try:
            response = await self.provider.generate(
                prompt=prompt,
                temperature=0.0,
                num_predict=350,
            )
            raw = response.content.strip()
            cleaned = self._clean_summary(raw)

            # Sanity check length & fluff
            if len(cleaned) >= 80 and not self._contains_banned_fluff(cleaned):
                logger.info("resume_summary_generated_by_llm", char_count=len(cleaned))
                return cleaned
            else:
                logger.warning("resume_summary_llm_fluff_or_too_short", raw_snippet=cleaned[:100])
        except Exception as exc:
            logger.warning("resume_summary_llm_failed", error=str(exc))

        # Fallback to deterministic summary
        logger.info("using_deterministic_summary_fallback")
        return self._deterministic_fallback(
            target_role=target_role,
            seniority=seniority,
            jd_domain=jd_domain,
            must_have_skills=must_have_skills,
            ats_keyword_phrases=ats_keyword_phrases,
            top_projects=top_projects,
            years_experience=years_experience,
        )

    # --------------------------------------------------------------------------
    # Sanitization & Fluff Checks
    # --------------------------------------------------------------------------

    def _clean_summary(self, text: str) -> str:
        """Strips markdown quotes, code fences, or leading labels."""
        clean = re.sub(r"^```(?:markdown|text)?\s*", "", text, flags=re.MULTILINE)
        clean = re.sub(r"\s*```$", "", clean, flags=re.MULTILINE).strip()
        # Remove leading "Professional Summary:" or similar
        clean = re.sub(r"^(?:Professional\s+Summary|Summary|Profile|Overview)\s*[:\-]\s*", "", clean, flags=re.IGNORECASE)
        # Remove surrounding quotes
        clean = clean.strip("\"' ")
        # Ensure single line or single paragraph
        lines = [line.strip() for line in clean.splitlines() if line.strip()]
        clean = " ".join(lines)
        if len(clean) > 390:
            truncated = clean[:390].rsplit(".", 1)
            if len(truncated) > 1 and len(truncated[0]) > 80:
                clean = truncated[0] + "."
            else:
                clean = clean[:390].strip()
        return clean

    def _contains_banned_fluff(self, text: str) -> bool:
        lower = text.lower()
        for trope in SUMMARY_BANNED_FLUFF:
            if re.search(r"\b" + re.escape(trope) + r"\b", lower):
                return True
        return False

    # --------------------------------------------------------------------------
    # Deterministic Rule-Based Fallback
    # --------------------------------------------------------------------------

    def _deterministic_fallback(
        self,
        target_role: str,
        seniority: str,
        jd_domain: str,
        must_have_skills: List[str],
        ats_keyword_phrases: List[str],
        top_projects: List[ProjectSummaryContext],
        years_experience: str = "4+",
    ) -> str:
        """
        Creates a high-signal, fluff-free 3-sentence summary tailored to the target role.
        """
        skills_str = ", ".join(must_have_skills[:3]) if must_have_skills else "distributed systems and cloud architectures"
        lead_project = top_projects[0].title if top_projects else "high-scale platforms"
        lead_techs = ", ".join(top_projects[0].technologies[:2]) if top_projects and top_projects[0].technologies else ""

        # Sentence 1: Role identity & seniority
        role_label = target_role if target_role.lower().startswith(seniority.lower()) else f"{seniority} {target_role}"
        s1 = f"{role_label} specializing in {jd_domain.lower()} architectures with a proven background in {skills_str}."

        # Sentence 2: Concrete technical depth from top project
        if lead_techs:
            s2 = f"Engineered production services utilizing {lead_techs}, prioritizing architectural stability, deterministic performance, and strict interface contracts."
        else:
            s2 = f"Extensive experience engineering resilient backend systems with strong emphasis on concurrency models, latency optimization, and fault tolerance."

        # Sentence 3: ATS domain phrase or closing engineering focus
        phrase = ats_keyword_phrases[0] if ats_keyword_phrases else "high-throughput distributed computing"
        s3 = f"Focused on delivering scalable solutions in {phrase} with rigorous testing and production observability."

        candidate = f"{s1} {s2} {s3}"
        if len(candidate) > 390:
            candidate = f"{s1} {s2}"
        if len(candidate) > 390:
            candidate = candidate[:390].rsplit(".", 1)[0] + "."
        return candidate
