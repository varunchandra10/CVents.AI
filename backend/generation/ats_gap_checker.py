"""
ats_gap_checker.py — CVents.AI
ATS Keyword Gap Checker (Prompt 6 of the ATS pipeline).

Performs post-generation audit comparing:
  - Target JD requirements (Must-Have, Nice-to-Have, ATS Domain Phrases from Prompt 1)
  vs.
  - All text generated across Resume Summary (Prompt 4) + ACR Bullets (Prompt 3).

Outputs an itemized ATSGapReport:
  - Exact match percentage
  - Matched vs. Missing skills (categorized by severity)
  - Semantic synonym & keyword enrichment opportunities
  - Actionable recommendations for the candidate
"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Sequence, Set

import jinja2
from pydantic import BaseModel, ConfigDict, Field

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.generation.jd_parser import ParsedJD
from backend.ingestion.injection_scrubber import InjectionScrubber
from backend.llm.base import LLMProvider
from backend.llm.ollama_provider import OllamaProvider

logger = get_logger("cvents.generation.ats_gap_checker")

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

# Known exact aliases in technical hiring
TECH_ALIASES: Dict[str, Set[str]] = {
    "go": {"go", "golang"},
    "golang": {"go", "golang"},
    "k8s": {"k8s", "kubernetes"},
    "kubernetes": {"k8s", "kubernetes"},
    "postgres": {"postgres", "postgresql"},
    "postgresql": {"postgres", "postgresql"},
    "js": {"js", "javascript"},
    "javascript": {"js", "javascript"},
    "ts": {"ts", "typescript"},
    "typescript": {"ts", "typescript"},
    "py": {"py", "python"},
    "python": {"py", "python"},
    "fastapi": {"fastapi", "fast-api"},
    "react": {"react", "reactjs", "react.js"},
    "vue": {"vue", "vuejs", "vue.js"},
    "node": {"node", "nodejs", "node.js"},
    "mongo": {"mongo", "mongodb"},
    "mongodb": {"mongo", "mongodb"},
    "gcp": {"gcp", "google cloud", "google cloud platform"},
    "aws": {"aws", "amazon web services"},
}


# ==============================================================================
# Output Schemas
# ==============================================================================


class SynonymOpportunity(BaseModel):
    """Suggested keyword substitution or enrichment."""

    model_config = ConfigDict(strict=False)

    found_text: str = Field(description="Text found in generated bullet or summary.")
    recommended_ats_keyword: str = Field(description="Exact JD keyword to incorporate.")
    context_suggestion: str = Field(description="Actionable advice on incorporating the keyword.")


class ATSGapReport(BaseModel):
    """Comprehensive ATS Keyword Gap Analysis Report."""

    model_config = ConfigDict(strict=False)

    ats_match_percentage: float = Field(
        ge=0.0,
        le=100.0,
        description="Overall estimated ATS match percentage based on required and preferred skills.",
    )
    matched_skills: List[str] = Field(default_factory=list)
    missing_must_have: List[str] = Field(default_factory=list)
    missing_nice_to_have: List[str] = Field(default_factory=list)
    missing_domain_phrases: List[str] = Field(default_factory=list)
    synonym_opportunities: List[SynonymOpportunity] = Field(default_factory=list)
    summary_verdict: str = Field(default="Audit completed.")
    actionable_recommendations: List[str] = Field(default_factory=list)

    @property
    def is_passing(self) -> bool:
        """True if match score meets standard ATS threshold (75%+)."""
        return self.ats_match_percentage >= 75.0


# ==============================================================================
# ATS Gap Checker Engine
# ==============================================================================


class ATSGapChecker:
    """
    Evaluates resume keyword coverage against a parsed JD.
    Combines fast deterministic token matching with LLM semantic audit.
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

        if jinja_env:
            self.jinja_env = jinja_env
        else:
            self.jinja_env = jinja2.Environment(
                loader=jinja2.FileSystemLoader(str(PROMPTS_DIR)),
                autoescape=False,
            )

    # --------------------------------------------------------------------------
    # Public API
    # --------------------------------------------------------------------------

    async def check_gaps(
        self,
        parsed_jd: ParsedJD,
        generated_summary: str,
        generated_bullets: Sequence[str],
        candidate_tech_stack: Optional[Sequence[str]] = None,
    ) -> ATSGapReport:
        """
        Runs the full gap analysis against the generated resume content.
        Uses LLM with automatic deterministic fallback.
        """
        tech_stack = list(candidate_tech_stack or [])
        bullets_list = list(generated_bullets)

        prompt = self._render_prompt(
            parsed_jd=parsed_jd,
            generated_summary=generated_summary,
            generated_bullets=bullets_list,
            candidate_tech_stack=tech_stack,
        )

        try:
            response = await self.provider.generate(
                prompt=prompt,
                temperature=0.0,
                num_predict=700,
            )
            raw = response.content.strip()
            parsed_report = self._parse_json_response(raw)
            if parsed_report:
                logger.info(
                    "ats_gap_check_completed_by_llm",
                    score=parsed_report.ats_match_percentage,
                    missing_count=len(parsed_report.missing_must_have),
                )
                return parsed_report
        except Exception as exc:
            logger.warning("ats_gap_checker_llm_failed", error=str(exc))

        # Fallback to fast deterministic keyword audit
        logger.info("using_deterministic_ats_gap_checker")
        return self._deterministic_gap_check(
            parsed_jd=parsed_jd,
            generated_summary=generated_summary,
            generated_bullets=bullets_list,
            candidate_tech_stack=tech_stack,
        )

    # --------------------------------------------------------------------------
    # Prompt Rendering
    # --------------------------------------------------------------------------

    def _render_prompt(
        self,
        parsed_jd: ParsedJD,
        generated_summary: str,
        generated_bullets: List[str],
        candidate_tech_stack: List[str],
    ) -> str:
        safe_summary = self.scrubber.guard_and_wrap(generated_summary, payload_id="SUMMARY")
        safe_bullets = [
            self.scrubber.guard_and_wrap(b, payload_id=f"BLT-{idx}")
            for idx, b in enumerate(generated_bullets)
        ]
        template = self.jinja_env.get_template("check_ats_gaps.j2")
        return template.render(
            role_title=parsed_jd.role_title,
            seniority=parsed_jd.seniority,
            engineering_domain=parsed_jd.engineering_domain,
            must_have_skills=parsed_jd.must_have_skills,
            nice_to_have_skills=parsed_jd.nice_to_have_skills,
            ats_keyword_phrases=parsed_jd.ats_keyword_phrases,
            candidate_tech_stack=candidate_tech_stack,
            generated_summary=safe_summary,
            generated_bullets=safe_bullets,
        )

    # --------------------------------------------------------------------------
    # JSON Response Parsing
    # --------------------------------------------------------------------------

    def _parse_json_response(self, raw: str) -> Optional[ATSGapReport]:
        clean = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
        clean = re.sub(r"\s*```$", "", clean, flags=re.MULTILINE).strip()

        for attempt in (clean, (re.search(r"\{[\s\S]+\}", clean) or type("", (), {"group": lambda *_: ""})()).group(0)):
            if not attempt:
                continue
            try:
                data = json.loads(attempt)
                return ATSGapReport.model_validate(data)
            except Exception:
                continue
        return None

    # --------------------------------------------------------------------------
    # Fast Deterministic Keyword Matching
    # --------------------------------------------------------------------------

    def _deterministic_gap_check(
        self,
        parsed_jd: ParsedJD,
        generated_summary: str,
        generated_bullets: List[str],
        candidate_tech_stack: List[str],
    ) -> ATSGapReport:
        """
        Zero-LLM exact token and alias audit across resume text.
        Guarantees instant computation of match score and missing keywords.
        """
        corpus = f"{generated_summary}\n" + "\n".join(generated_bullets)
        corpus_lower = corpus.lower()

        def has_skill(skill: str) -> bool:
            s_low = skill.lower().strip()
            # Check exact skill
            if re.search(rf"\b{re.escape(s_low)}\b", corpus_lower):
                return True
            # Check known aliases
            aliases = TECH_ALIASES.get(s_low, set())
            for alias in aliases:
                if re.search(rf"\b{re.escape(alias)}\b", corpus_lower):
                    return True
            return False

        matched: List[str] = []
        missing_must: List[str] = []
        missing_nice: List[str] = []
        missing_phrases: List[str] = []

        # Audit Must-Have
        for s in parsed_jd.must_have_skills:
            if has_skill(s):
                matched.append(s)
            else:
                missing_must.append(s)

        # Audit Nice-To-Have
        for s in parsed_jd.nice_to_have_skills:
            if has_skill(s):
                matched.append(s)
            else:
                missing_nice.append(s)

        # Audit ATS domain phrases
        for phrase in parsed_jd.ats_keyword_phrases:
            p_low = phrase.lower().strip()
            if p_low in corpus_lower:
                matched.append(phrase)
            else:
                missing_phrases.append(phrase)

        # Compute weighted percentage
        total_must = len(parsed_jd.must_have_skills)
        matched_must = total_must - len(missing_must)
        must_ratio = (matched_must / max(total_must, 1))

        total_nice = len(parsed_jd.nice_to_have_skills)
        matched_nice = total_nice - len(missing_nice)
        nice_ratio = (matched_nice / max(total_nice, 1)) if total_nice > 0 else 1.0

        total_phrases = len(parsed_jd.ats_keyword_phrases)
        matched_phrases = total_phrases - len(missing_phrases)
        phrase_ratio = (matched_phrases / max(total_phrases, 1)) if total_phrases > 0 else 1.0

        score = round((must_ratio * 75.0) + (nice_ratio * 15.0) + (phrase_ratio * 10.0), 1)
        score = max(0.0, min(100.0, score))

        # Check for candidate tech stack synonym enrichment opportunities
        synonym_ops: List[SynonymOpportunity] = []
        stack_lower = {t.lower() for t in candidate_tech_stack}
        for missing in missing_must:
            if missing.lower() in stack_lower:
                synonym_ops.append(
                    SynonymOpportunity(
                        found_text="Candidate project stack",
                        recommended_ats_keyword=missing,
                        context_suggestion=(
                            f"'{missing}' is verified in your project stack but missing from the final text. "
                            f"Incorporate '{missing}' into a relevant bullet to capture this required keyword."
                        ),
                    )
                )

        # Recommendations
        recommendations: List[str] = []
        if missing_must:
            skills_joined = ", ".join(missing_must[:4])
            recommendations.append(f"Add critical missing required skills: {skills_joined}.")
        if missing_phrases:
            recommendations.append(f"Consider echoing domain concept phrase: '{missing_phrases[0]}' in summary.")
        if score >= 80.0:
            verdict = f"High ATS keyword alignment ({score}%). Resume is well-targeted for {parsed_jd.role_title}."
        elif score >= 65.0:
            verdict = f"Moderate ATS keyword alignment ({score}%). Addressing critical missing skills will boost ranking."
        else:
            verdict = f"Low ATS keyword alignment ({score}%). Significant keyword gaps detected against target JD."

        return ATSGapReport(
            ats_match_percentage=score,
            matched_skills=matched,
            missing_must_have=missing_must,
            missing_nice_to_have=missing_nice,
            missing_domain_phrases=missing_phrases,
            synonym_opportunities=synonym_ops,
            summary_verdict=verdict,
            actionable_recommendations=recommendations,
        )
