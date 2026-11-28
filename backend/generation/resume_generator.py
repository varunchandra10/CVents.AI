"""
resume_generator.py — CVents.AI
Action-Context-Result Technical Resume Bullet Generator (Phase 4.1).
Transforms candidate project evidence into high-impact, authentic engineering resume bullets
following the formula:
  Strong Technical Action Verb + Technical System Context / Architecture + Quantified Result / Engineering Tradeoff

Strictly links every bullet to an EvidenceNode ID and rejects generic fluff and robotic AI tropes.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple
import jinja2
from pydantic import BaseModel, ConfigDict, Field

from backend.core.config import get_settings
from backend.core.exceptions import GuardrailError
from backend.core.logging import get_logger
from backend.ingestion.injection_scrubber import InjectionScrubber
from backend.llm.base import LLMProvider
from backend.llm.ollama_provider import OllamaProvider
from backend.schemas.evidence import ClaimType, EvidenceNode
from backend.schemas.generation import BulletPoint, ResumeSection

logger = get_logger("cvents.generation.resume_generator")

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


# ==============================================================================
# Exceptions
# ==============================================================================

class FluffRejectionError(GuardrailError):
    """Raised when a generated bullet contains generic fluff, weak verbs, or banned AI tropes."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message=message,
            code="FLUFF_REJECTED",
            details=details or {},
            status_code=422,
        )


# ==============================================================================
# Anti-Fluff & Anti-AI Dictionaries
# ==============================================================================

WEAK_ACTION_VERBS: set[str] = {
    "assisted",
    "helped",
    "worked",
    "participated",
    "contributed",
    "supported",
    "handled",
    "aided",
    "involved",
    "cooperated",
    "tried",
    "learned",
    "managed",
    "done",
    "used",
    "made",
}

FLUFF_PATTERNS: list[re.Pattern] = [
    re.compile(r"\bassisted (the )?team\b", re.IGNORECASE),
    re.compile(r"\bhelped (with|to|in|develop)\b", re.IGNORECASE),
    re.compile(r"\bworked on\b", re.IGNORECASE),
    re.compile(r"\bparticipated in\b", re.IGNORECASE),
    re.compile(r"\bresponsible for\b", re.IGNORECASE),
    re.compile(r"\bcollaborated (with|on)\b", re.IGNORECASE),
    re.compile(r"\bsupported (the )?team\b", re.IGNORECASE),
    re.compile(r"\bgeneral (development|bug fixes|maintenance)\b", re.IGNORECASE),
    re.compile(r"\bvarious tasks\b", re.IGNORECASE),
]

BANNED_AI_TROPES: set[str] = {
    "spearheaded",
    "synergy",
    "synergies",
    "testament to",
    "pivotal role",
    "results-driven",
    "passionate developer",
    "passionate about",
    "delve",
    "delved",
    "delving",
    "leverage",
    "leveraged",
    "beacon",
    "game-changer",
    "transformative",
    "tapestry",
}

STRONG_TECHNICAL_VERBS: set[str] = {
    "architected",
    "engineered",
    "benchmarked",
    "containerized",
    "designed",
    "refactored",
    "optimized",
    "migrated",
    "implemented",
    "automated",
    "parallelized",
    "configured",
    "profiled",
    "deployed",
    "instrumented",
    "streamlined",
    "constructed",
    "integrated",
    "provisioned",
    "scaled",
    "isolated",
    "synthesized",
    "decoupled",
    "partitioned",
    "orchestrated",
}

METRIC_REGEX = re.compile(
    r"(\b\d+(\.\d+)?%|\b\d+x\b|\b\d+(\.\d+)?\s*(ms|s|seconds|req/s|QPS|GB|MB|KB|rps|ops/sec)\b|\b\d+k\+?\b)",
    re.IGNORECASE,
)


# ==============================================================================
# GBNF-Enforced LLM Generation Schemas
# ==============================================================================

class GeneratedBulletDraft(BaseModel):
    """Structured LLM output constrained by GBNF grammar."""

    model_config = ConfigDict(strict=True)

    action_verb: str = Field(
        min_length=2,
        max_length=30,
        description="Strong past-tense technical action verb (e.g. Architected, Engineered, Optimized).",
    )
    system_context: str = Field(
        min_length=5,
        max_length=160,
        description="Technical system context and architecture details.",
    )
    result_or_tradeoff: str = Field(
        min_length=5,
        max_length=140,
        description="Quantified engineering result or architectural tradeoff.",
    )
    full_bullet_text: str = Field(
        min_length=20,
        max_length=250,
        description="Complete bullet text starting with action_verb, without leading bullet point or hyphen.",
    )
    contains_metric: bool = Field(
        default=False,
        description="True if full_bullet_text contains a quantified metric.",
    )
    metric_value: Optional[str] = Field(
        default=None,
        max_length=60,
        description="The metric string (e.g. '40%', '10k req/s') if contains_metric is True.",
    )
    priority: int = Field(
        default=2,
        ge=1,
        le=5,
        description="Priority rank from 1 (essential) to 5 (drop first when fitting page).",
    )
    short_text: Optional[str] = Field(
        default=None,
        max_length=200,
        description="Optional concise version for page-fit optimization.",
    )


# ==============================================================================
# Resume Bullet Generator
# ==============================================================================

class ResumeBulletGenerator:
    """
    Generates deeply technical, authentic engineering resume bullets following
    the Action-Context-Result (ACR) formula grounded in verified project evidence.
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
        self._bullet_counter = 0

        if jinja_env:
            self.jinja_env = jinja_env
        else:
            self.jinja_env = jinja2.Environment(
                loader=jinja2.FileSystemLoader(str(PROMPTS_DIR)),
                autoescape=False,
            )

    def _next_bullet_id(self) -> str:
        """Generates a schema-compliant bullet ID: BLT-YYYY-NNNN."""
        year = datetime.now(timezone.utc).year
        self._bullet_counter += 1
        return f"BLT-{year}-{self._bullet_counter:04d}"

    @staticmethod
    def detect_fluff_or_weakness(
        text: str, action_verb: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Inspects candidate bullet text for weak verbs, generic filler, or banned AI tropes.
        Returns (True, reason) if violation detected; otherwise (False, None).
        """
        lower_text = text.lower().strip()

        # 1. Check opening verb / action_verb
        first_word = lower_text.split()[0] if lower_text.split() else ""
        first_word_clean = re.sub(r"[^\w]", "", first_word)
        verb_to_check = (action_verb or first_word_clean).lower().strip()

        if verb_to_check in WEAK_ACTION_VERBS:
            return True, f"Weak action verb '{verb_to_check}' detected. Must use a strong technical verb."

        # 2. Check for banned AI tropes
        for trope in BANNED_AI_TROPES:
            if re.search(r"\b" + re.escape(trope) + r"\b", lower_text):
                return True, f"Banned AI trope '{trope}' detected in bullet text."

        # 3. Check for generic fluff patterns
        for pattern in FLUFF_PATTERNS:
            match = pattern.search(lower_text)
            if match:
                return True, f"Generic fluff phrase '{match.group(0)}' detected in bullet text."

        return False, None

    @staticmethod
    def sanitize_bullet_text(text: str) -> str:
        """
        Sanitizes bullet text: removes leading bullet characters/hyphens,
        removes trailing period, and trims whitespace.
        """
        # Remove leading bullet characters or hyphens (- , • , * , – , —)
        clean = re.sub(r"^[\s•\-*–—]+\s*", "", text).strip()
        # Remove trailing period (for clean bullet formatting)
        clean = clean.rstrip(". ")
        return clean

    def _render_prompt(
        self,
        evidence: EvidenceNode,
        project_title: Optional[str] = None,
        tech_stack: Optional[List[str]] = None,
        target_role: Optional[str] = None,
        seniority: Optional[str] = None,
        must_have_skills: Optional[List[str]] = None,
        ats_keyword_phrases: Optional[List[str]] = None,
        jd_domain: Optional[str] = None,
    ) -> str:
        """Renders the Jinja2 ACR technical bullet prompt with injection defense."""
        safe_excerpt = self.scrubber.guard_and_wrap(
            evidence.raw_excerpt,
            payload_id=evidence.id,
        )
        template = self.jinja_env.get_template("draft_technical_bullet.j2")
        return template.render(
            evidence_id=evidence.id,
            claim_type=evidence.claim_type.value,
            project_title=project_title or "Engineering Project",
            tech_stack=tech_stack or [],
            target_role=target_role or "Software Engineer",
            seniority=seniority or "Senior",
            must_have_skills=must_have_skills or [],
            ats_keyword_phrases=ats_keyword_phrases or [],
            jd_domain=jd_domain or "Backend",
            evidence_excerpt=safe_excerpt,
        )

    async def draft_bullet(
        self,
        evidence: EvidenceNode,
        project_title: Optional[str] = None,
        tech_stack: Optional[List[str]] = None,
        target_role: Optional[str] = None,
        seniority: Optional[str] = None,
        must_have_skills: Optional[List[str]] = None,
        ats_keyword_phrases: Optional[List[str]] = None,
        jd_domain: Optional[str] = None,
        strict_fluff_guard: bool = True,
    ) -> BulletPoint:
        """
        Generates a single Action-Context-Result bullet point grounded in the provided EvidenceNode.
        Enforces strict schema validation, evidence linking, and anti-fluff guardrails.
        """
        prompt = self._render_prompt(
            evidence=evidence,
            project_title=project_title,
            tech_stack=tech_stack,
            target_role=target_role,
            seniority=seniority,
            must_have_skills=must_have_skills,
            ats_keyword_phrases=ats_keyword_phrases,
            jd_domain=jd_domain,
        )

        try:
            draft = await self.provider.generate_structured(
                prompt=prompt,
                schema=GeneratedBulletDraft,
                temperature=0.0,
            )
        except Exception as exc:
            logger.warning(
                "Structured generation failed; attempting fallback rule-based generation: %s",
                exc,
            )
            draft = self._generate_fallback_draft(evidence, tech_stack)

        # Sanitize bullet text
        sanitized_text = self.sanitize_bullet_text(draft.full_bullet_text)

        # Ensure bullet length conforms to schema [20, 250]
        if len(sanitized_text) < 20:
            sanitized_text = (
                f"{draft.action_verb} {draft.system_context} {draft.result_or_tradeoff}".strip()
            )
            sanitized_text = self.sanitize_bullet_text(sanitized_text)
        if len(sanitized_text) > 250:
            sanitized_text = sanitized_text[:247].rstrip() + "..."

        # Anti-fluff & anti-trope validation
        is_fluff, reason = self.detect_fluff_or_weakness(
            sanitized_text, action_verb=draft.action_verb
        )
        if is_fluff and strict_fluff_guard:
            raise FluffRejectionError(
                message=f"Resume bullet rejected by Anti-Fluff guardrail: {reason}",
                details={
                    "evidence_id": evidence.id,
                    "rejected_text": sanitized_text,
                    "action_verb": draft.action_verb,
                    "reason": reason,
                },
            )

        # Detect metrics from text or draft
        contains_metric = draft.contains_metric
        metric_value = draft.metric_value

        if not contains_metric:
            metric_match = METRIC_REGEX.search(sanitized_text)
            if metric_match:
                contains_metric = True
                metric_value = metric_match.group(0)

        # Metric evidence ID is strictly required if contains_metric is True
        metric_evidence_id = evidence.id if contains_metric else None

        bullet_id = self._next_bullet_id()
        priority_val = getattr(draft, "priority", 1 if contains_metric else 2)
        short_text_val = getattr(draft, "short_text", None) or (sanitized_text[:140] if len(sanitized_text) > 140 else None)

        return BulletPoint(
            id=bullet_id,
            text=sanitized_text,
            primary_evidence_id=evidence.id,
            action_verb=draft.action_verb.strip(),
            contains_metric=contains_metric,
            metric_value=metric_value,
            metric_evidence_id=metric_evidence_id,
            priority=priority_val,
            short_text=short_text_val,
            entailment_score=None,
            entailment_passed=False,
            quarantined=False,
        )

    def _generate_fallback_draft(
        self,
        evidence: EvidenceNode,
        tech_stack: Optional[List[str]] = None,
    ) -> GeneratedBulletDraft:
        """
        Deterministic, rule-based fallback that synthesizes a high-impact ACR bullet
        directly from the evidence excerpt when LLM inference is degraded.
        """
        excerpt = evidence.raw_excerpt.strip()

        # Find or pick strong verb
        words = excerpt.split()
        first_word = re.sub(r"[^\w]", "", words[0]) if words else "Engineered"
        if first_word.lower() in STRONG_TECHNICAL_VERBS:
            action_verb = first_word.capitalize()
        else:
            action_verb = "Engineered"

        stack_str = f" using {', '.join(tech_stack[:3])}" if tech_stack else ""
        system_context = f"production architecture{stack_str} based on {excerpt[:80]}"
        result = "delivering verified technical stability and predictable performance"

        full_text = f"{action_verb} {excerpt.lower() if not excerpt.startswith(action_verb) else excerpt}"
        if len(full_text) < 30:
            full_text = f"{action_verb} system architecture based on {excerpt} {stack_str}"

        full_text = self.sanitize_bullet_text(full_text)
        if len(full_text) > 250:
            full_text = full_text[:247] + "..."

        metric_match = METRIC_REGEX.search(excerpt)
        contains_metric = bool(metric_match)
        metric_val = metric_match.group(0) if metric_match else None

        return GeneratedBulletDraft(
            action_verb=action_verb,
            system_context=system_context[:150],
            result_or_tradeoff=result[:130],
            full_bullet_text=full_text,
            contains_metric=contains_metric,
            metric_value=metric_val,
            priority=1 if contains_metric else 2,
            short_text=full_text[:140] if len(full_text) > 140 else None,
        )

    async def draft_bullets_for_evidence(
        self,
        evidence_list: Sequence[EvidenceNode],
        project_title: Optional[str] = None,
        tech_stack: Optional[List[str]] = None,
        target_role: Optional[str] = None,
        seniority: Optional[str] = None,
        must_have_skills: Optional[List[str]] = None,
        ats_keyword_phrases: Optional[List[str]] = None,
        jd_domain: Optional[str] = None,
        strict_fluff_guard: bool = True,
    ) -> List[BulletPoint]:
        """Generates multiple ACR bullets for an ordered sequence of EvidenceNodes."""
        bullets: List[BulletPoint] = []
        for evi in evidence_list:
            bullet = await self.draft_bullet(
                evidence=evi,
                project_title=project_title,
                tech_stack=tech_stack,
                target_role=target_role,
                seniority=seniority,
                must_have_skills=must_have_skills,
                ats_keyword_phrases=ats_keyword_phrases,
                jd_domain=jd_domain,
                strict_fluff_guard=strict_fluff_guard,
            )
            bullets.append(bullet)
        return bullets

    async def generate_project_section(
        self,
        project_name: str,
        evidence_list: Sequence[EvidenceNode],
        display_order: int = 1,
        tech_stack: Optional[List[str]] = None,
        target_role: Optional[str] = None,
        seniority: Optional[str] = None,
        must_have_skills: Optional[List[str]] = None,
        ats_keyword_phrases: Optional[List[str]] = None,
        jd_domain: Optional[str] = None,
    ) -> ResumeSection:
        """
        Creates a complete ResumeSection for a specific technical project,
        populating it with verified ACR bullets.
        """
        if not evidence_list:
            raise ValueError(
                f"Cannot generate project section '{project_name}' with empty evidence list."
            )

        bullets = await self.draft_bullets_for_evidence(
            evidence_list=evidence_list,
            project_title=project_name,
            tech_stack=tech_stack,
            target_role=target_role,
            seniority=seniority,
            must_have_skills=must_have_skills,
            ats_keyword_phrases=ats_keyword_phrases,
            jd_domain=jd_domain,
            strict_fluff_guard=True,
        )

        return ResumeSection(
            section_name=project_name,
            display_order=display_order,
            bullets=bullets,
            free_text=None,
            free_text_evidence_ids=[],
        )
