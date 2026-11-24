"""
anti_ai_linter.py — CVents.AI
Anti-AI Tone & Trope Scrubber (The "Non-AI" Guardrail) (Phase 4.2).
Enforces authentic engineering voice, banning robotic LLM buzzwords, trite corporate clichés,
and repetitive sentence structures in generated resumes and cover letters.
"""

from __future__ import annotations

from collections import Counter
from enum import Enum
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union
from pydantic import BaseModel, ConfigDict, Field
import yaml

from backend.core.exceptions import GuardrailError
from backend.core.logging import get_logger
from backend.schemas.generation import BulletPoint

logger = get_logger("cvents.generation.anti_ai_linter")

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "config" / "banned_ai_tropes.yml"


# ==============================================================================
# Violation Models
# ==============================================================================

class ViolationSeverity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"


class ViolationCategory(str, Enum):
    BANNED_AI_WORD = "BANNED_AI_WORD"
    BANNED_AI_PHRASE = "BANNED_AI_PHRASE"
    WEAK_PHRASE = "WEAK_PHRASE"
    REPETITIVE_STRUCTURE = "REPETITIVE_STRUCTURE"
    VERB_MONOTONY = "VERB_MONOTONY"
    LENGTH_VIOLATION = "LENGTH_VIOLATION"


class LinterViolation(BaseModel):
    """An individual style or anti-AI tone violation."""

    model_config = ConfigDict(strict=True)

    category: ViolationCategory
    severity: ViolationSeverity
    message: str
    matched_text: str
    bullet_index: Optional[int] = None
    suggested_replacement: Optional[str] = None


class LintReport(BaseModel):
    """Aggregated linting evaluation report."""

    model_config = ConfigDict(strict=True)

    passed: bool = Field(description="True if zero ERROR-severity violations.")
    error_count: int = 0
    warning_count: int = 0
    score: float = Field(ge=0.0, le=100.0, description="Tone quality score [0.0, 100.0].")
    violations: List[LinterViolation] = Field(default_factory=list)
    total_bullets_analyzed: int = 0
    verbs_used: List[str] = Field(default_factory=list)
    summary: str = ""


# ==============================================================================
# Anti-AI Linter Service
# ==============================================================================

class AntiAILinter:
    """
    Scrutinizes generated text against the versioned `config/banned_ai_tropes.yml` rules.
    Detects AI buzzwords, repetitive opening verbs, weak non-committal phrasing,
    and returns actionable engineering replacements.
    """

    def __init__(self, config_path: Optional[Path] = None) -> None:
        self.config_path = config_path or DEFAULT_CONFIG_PATH
        self._load_config()

    def _load_config(self) -> None:
        """Loads and compiles regex rules from YAML, with robust in-memory fallbacks."""
        data: Dict[str, Any] = {}
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
            except Exception as exc:
                logger.warning("Failed to load %s: %s; falling back to built-ins", self.config_path, exc)

        # 1. Banned single words
        banned_words_raw = data.get("banned_words", [
            {"word": "spearheaded", "severity": "ERROR", "reason": "Overused AI cliché", "replacement": "Architected"},
            {"word": "synergy", "severity": "ERROR", "reason": "Vague corporate jargon", "replacement": "Integration"},
            {"word": "delve", "severity": "ERROR", "reason": "LLM tell", "replacement": "Investigated"},
            {"word": "leverage", "severity": "ERROR", "reason": "Overused buzzword", "replacement": "Utilized"},
            {"word": "tapestry", "severity": "ERROR", "reason": "AI metaphor", "replacement": "Architecture"},
            {"word": "beacon", "severity": "ERROR", "reason": "Hyperbolic AI flourish", "replacement": "Standard"},
            {"word": "game-changer", "severity": "ERROR", "reason": "Hyperbolic fluff", "replacement": "Measurable improvement"},
            {"word": "transformative", "severity": "ERROR", "reason": "Inflated claim", "replacement": "Architectural shift"},
        ])

        self.banned_words: List[Tuple[re.Pattern, ViolationSeverity, str, Optional[str]]] = []
        for item in banned_words_raw:
            pattern = re.compile(r"\b" + re.escape(item["word"]) + r"\b", re.IGNORECASE)
            sev = ViolationSeverity(item.get("severity", "ERROR"))
            self.banned_words.append((pattern, sev, item.get("reason", "Banned AI word"), item.get("replacement")))

        # 2. Banned phrases
        banned_phrases_raw = data.get("banned_phrases", [
            {"phrase": "testament to", "severity": "ERROR", "reason": "Pompous AI phrase", "replacement": "Demonstrating"},
            {"phrase": "pivotal role", "severity": "ERROR", "reason": "Inflated resume cliché", "replacement": "Led design of"},
            {"phrase": "results-driven professional", "severity": "ERROR", "reason": "AI summary cliché", "replacement": "Software engineer"},
            {"phrase": "results-driven", "severity": "ERROR", "reason": "Empty buzzword", "replacement": "Quantified focus"},
            {"phrase": "passionate about", "severity": "ERROR", "reason": "Emotional filler", "replacement": "Specializing in"},
            {"phrase": "passionate developer", "severity": "ERROR", "reason": "Cliche persona descriptor", "replacement": "Software engineer"},
            {"phrase": "in today's fast-paced world", "severity": "ERROR", "reason": "High school essay opening", "replacement": "In distributed environments"},
            {"phrase": "hit the ground running", "severity": "ERROR", "reason": "Trite idiom", "replacement": "Rapidly onboard"},
            {"phrase": "cutting-edge technology", "severity": "ERROR", "reason": "Generic buzzword", "replacement": "Specify exact technology"},
        ])

        self.banned_phrases: List[Tuple[re.Pattern, ViolationSeverity, str, Optional[str]]] = []
        for item in banned_phrases_raw:
            pattern = re.compile(r"\b" + re.escape(item["phrase"]) + r"\b", re.IGNORECASE)
            sev = ViolationSeverity(item.get("severity", "ERROR"))
            self.banned_phrases.append((pattern, sev, item.get("reason", "Banned AI phrase"), item.get("replacement")))

        # 3. Weak phrases
        weak_phrases_raw = data.get("weak_phrases", [
            {"phrase": "assisted the team", "severity": "ERROR", "reason": "Minimizes contribution", "replacement": "Co-developed"},
            {"phrase": "assisted with", "severity": "ERROR", "reason": "Weak ownership", "replacement": "Engineered"},
            {"phrase": "helped develop", "severity": "ERROR", "reason": "Weak verb phrasing", "replacement": "Developed"},
            {"phrase": "helped with", "severity": "ERROR", "reason": "Weak verb phrasing", "replacement": "Designed"},
            {"phrase": "worked on", "severity": "ERROR", "reason": "Passive and imprecise", "replacement": "Constructed"},
            {"phrase": "responsible for", "severity": "ERROR", "reason": "Job description language", "replacement": "Owned"},
            {"phrase": "various tasks", "severity": "ERROR", "reason": "Unacceptable vagueness", "replacement": "Specify concrete components"},
            {"phrase": "general bug fixes", "severity": "ERROR", "reason": "Generic fluff", "replacement": "Resolved specific defects"},
        ])

        self.weak_phrases: List[Tuple[re.Pattern, ViolationSeverity, str, Optional[str]]] = []
        for item in weak_phrases_raw:
            pattern = re.compile(r"\b" + re.escape(item["phrase"]) + r"\b", re.IGNORECASE)
            sev = ViolationSeverity(item.get("severity", "ERROR"))
            self.weak_phrases.append((pattern, sev, item.get("reason", "Weak phrase"), item.get("replacement")))

        # 4. Structural rules
        struct_rules = data.get("structural_rules", {})
        self.max_consecutive_same_verb: int = struct_rules.get("max_consecutive_same_verb", 1)
        self.max_verb_reuse_pct: float = struct_rules.get("max_verb_reuse_percentage", 35.0)
        self.min_bullet_length: int = struct_rules.get("min_bullet_length", 20)
        self.max_bullet_length: int = struct_rules.get("max_bullet_length", 250)

    def _extract_opening_verb(self, text: str) -> Optional[str]:
        """Extracts the first word of the bullet as the candidate opening verb."""
        clean = re.sub(r"^[\s•\-*–—]+\s*", "", text).strip()
        words = clean.split()
        if not words:
            return None
        verb = re.sub(r"[^\w]", "", words[0])
        return verb.capitalize() if verb else None

    def lint_text(self, text: str) -> LintReport:
        """
        Lints general free text (such as cover letters, professional summaries, or descriptions)
        for banned AI words, phrases, and weak expressions.
        """
        violations: List[LinterViolation] = []

        # Check banned words
        for pattern, severity, reason, replacement in self.banned_words:
            for match in pattern.finditer(text):
                violations.append(
                    LinterViolation(
                        category=ViolationCategory.BANNED_AI_WORD,
                        severity=severity,
                        message=f"{reason}: '{match.group(0)}'",
                        matched_text=match.group(0),
                        suggested_replacement=replacement,
                    )
                )

        # Check banned phrases
        for pattern, severity, reason, replacement in self.banned_phrases:
            for match in pattern.finditer(text):
                violations.append(
                    LinterViolation(
                        category=ViolationCategory.BANNED_AI_PHRASE,
                        severity=severity,
                        message=f"{reason}: '{match.group(0)}'",
                        matched_text=match.group(0),
                        suggested_replacement=replacement,
                    )
                )

        # Check weak phrases
        for pattern, severity, reason, replacement in self.weak_phrases:
            for match in pattern.finditer(text):
                violations.append(
                    LinterViolation(
                        category=ViolationCategory.WEAK_PHRASE,
                        severity=severity,
                        message=f"{reason}: '{match.group(0)}'",
                        matched_text=match.group(0),
                        suggested_replacement=replacement,
                    )
                )

        error_count = sum(1 for v in violations if v.severity == ViolationSeverity.ERROR)
        warning_count = sum(1 for v in violations if v.severity == ViolationSeverity.WARNING)
        score = max(0.0, 100.0 - (error_count * 15.0) - (warning_count * 5.0))

        return LintReport(
            passed=(error_count == 0),
            error_count=error_count,
            warning_count=warning_count,
            score=score,
            violations=violations,
            total_bullets_analyzed=0,
            verbs_used=[],
            summary=f"Found {error_count} errors and {warning_count} warnings in free text.",
        )

    def lint_bullets(
        self, bullets: Sequence[Union[str, BulletPoint]]
    ) -> LintReport:
        """
        Lints an ordered collection of resume bullets.
        Enforces word/phrase bans as well as structural rules:
        - Consecutive identical opening verbs (e.g. 2 consecutive bullets starting with 'Architected')
        - Verb monotony across the collection (>35% of all bullets starting with the same verb)
        - Bullet length boundaries [20, 250]
        """
        violations: List[LinterViolation] = []
        verbs_used: List[str] = []
        bullet_texts: List[str] = []

        for idx, item in enumerate(bullets):
            text = item.text if isinstance(item, BulletPoint) else str(item)
            bullet_texts.append(text)
            clean_text = re.sub(r"^[\s•\-*–—]+\s*", "", text).strip()

            # 1. Length checks
            if len(clean_text) < self.min_bullet_length:
                violations.append(
                    LinterViolation(
                        category=ViolationCategory.LENGTH_VIOLATION,
                        severity=ViolationSeverity.ERROR,
                        message=f"Bullet too short ({len(clean_text)} chars). Minimum is {self.min_bullet_length}.",
                        matched_text=clean_text,
                        bullet_index=idx,
                    )
                )
            elif len(clean_text) > self.max_bullet_length:
                violations.append(
                    LinterViolation(
                        category=ViolationCategory.LENGTH_VIOLATION,
                        severity=ViolationSeverity.ERROR,
                        message=f"Bullet exceeds maximum length ({len(clean_text)} chars). Maximum is {self.max_bullet_length}.",
                        matched_text=clean_text[:60] + "...",
                        bullet_index=idx,
                    )
                )

            # 2. Banned words in bullet
            for pattern, severity, reason, replacement in self.banned_words:
                for match in pattern.finditer(text):
                    violations.append(
                        LinterViolation(
                            category=ViolationCategory.BANNED_AI_WORD,
                            severity=severity,
                            message=f"{reason}: '{match.group(0)}'",
                            matched_text=match.group(0),
                            bullet_index=idx,
                            suggested_replacement=replacement,
                        )
                    )

            # 3. Banned phrases in bullet
            for pattern, severity, reason, replacement in self.banned_phrases:
                for match in pattern.finditer(text):
                    violations.append(
                        LinterViolation(
                            category=ViolationCategory.BANNED_AI_PHRASE,
                            severity=severity,
                            message=f"{reason}: '{match.group(0)}'",
                            matched_text=match.group(0),
                            bullet_index=idx,
                            suggested_replacement=replacement,
                        )
                    )

            # 4. Weak phrases in bullet
            for pattern, severity, reason, replacement in self.weak_phrases:
                for match in pattern.finditer(text):
                    violations.append(
                        LinterViolation(
                            category=ViolationCategory.WEAK_PHRASE,
                            severity=severity,
                            message=f"{reason}: '{match.group(0)}'",
                            matched_text=match.group(0),
                            bullet_index=idx,
                            suggested_replacement=replacement,
                        )
                    )

            # 5. Extract opening verb
            verb = self._extract_opening_verb(text)
            if verb:
                verbs_used.append(verb)

        # 6. Structural check: Consecutive identical opening verbs
        for i in range(1, len(verbs_used)):
            if verbs_used[i].lower() == verbs_used[i - 1].lower():
                violations.append(
                    LinterViolation(
                        category=ViolationCategory.REPETITIVE_STRUCTURE,
                        severity=ViolationSeverity.ERROR,
                        message=(
                            f"Repetitive structure: consecutive bullets {i} and {i+1} both open "
                            f"with '{verbs_used[i]}'. Vary opening action verbs."
                        ),
                        matched_text=verbs_used[i],
                        bullet_index=i,
                        suggested_replacement="Use a distinct technical action verb",
                    )
                )

        # 7. Structural check: Verb monotony (> max_verb_reuse_pct of total)
        total_bullets = len(bullets)
        if total_bullets >= 3:
            verb_counts = Counter(v.lower() for v in verbs_used)
            for verb_lower, count in verb_counts.items():
                pct = (count / total_bullets) * 100.0
                if pct > self.max_verb_reuse_pct:
                    violations.append(
                        LinterViolation(
                            category=ViolationCategory.VERB_MONOTONY,
                            severity=ViolationSeverity.WARNING,
                            message=(
                                f"Verb monotony: '{verb_lower.capitalize()}' starts {count}/{total_bullets} "
                                f"bullets ({pct:.1f}%). Exceeds recommended maximum of {self.max_verb_reuse_pct}%."
                            ),
                            matched_text=verb_lower.capitalize(),
                            suggested_replacement="Diversify opening verbs across achievements",
                        )
                    )

        error_count = sum(1 for v in violations if v.severity == ViolationSeverity.ERROR)
        warning_count = sum(1 for v in violations if v.severity == ViolationSeverity.WARNING)
        score = max(0.0, 100.0 - (error_count * 15.0) - (warning_count * 5.0))

        return LintReport(
            passed=(error_count == 0),
            error_count=error_count,
            warning_count=warning_count,
            score=score,
            violations=violations,
            total_bullets_analyzed=total_bullets,
            verbs_used=verbs_used,
            summary=f"Analyzed {total_bullets} bullets: {error_count} errors, {warning_count} warnings (Score: {score:.1f}/100).",
        )

    def assert_clean(
        self,
        content: Union[str, Sequence[Union[str, BulletPoint]]],
        allow_warnings: bool = True,
    ) -> LintReport:
        """
        Lints the target content and raises GuardrailError if any unpermitted violations exist.
        """
        if isinstance(content, str):
            report = self.lint_text(content)
        else:
            report = self.lint_bullets(content)

        if not report.passed:
            first_err = next((v for v in report.violations if v.severity == ViolationSeverity.ERROR), None)
            err_msg = first_err.message if first_err else "Violations detected"
            raise GuardrailError(
                message=f"Anti-AI Linter gate rejected content: {err_msg}",
                code="ANTI_AI_LINT_ERROR",
                details={
                    "error_count": report.error_count,
                    "warning_count": report.warning_count,
                    "score": report.score,
                    "violations": [v.model_dump() for v in report.violations],
                },
                status_code=422,
            )

        if not allow_warnings and report.warning_count > 0:
            first_warn = next((v for v in report.violations if v.severity == ViolationSeverity.WARNING), None)
            warn_msg = first_warn.message if first_warn else "Warnings detected"
            raise GuardrailError(
                message=f"Anti-AI Linter strict check rejected warnings: {warn_msg}",
                code="ANTI_AI_LINT_WARNING",
                details={
                    "warning_count": report.warning_count,
                    "violations": [v.model_dump() for v in report.violations],
                },
                status_code=422,
            )

        return report

    def scrub_text(self, text: str) -> Tuple[str, int]:
        """
        Scrubs known banned words and clichés from text, replacing them with
        authentic engineering alternatives. Returns (scrubbed_text, replacements_made).
        """
        scrubbed = text
        count = 0

        # Replace banned phrases
        for pattern, _, _, replacement in self.banned_phrases:
            if replacement:
                new_text, n = pattern.subn(replacement, scrubbed)
                if n > 0:
                    scrubbed = new_text
                    count += n

        # Replace weak phrases
        for pattern, _, _, replacement in self.weak_phrases:
            if replacement:
                new_text, n = pattern.subn(replacement, scrubbed)
                if n > 0:
                    scrubbed = new_text
                    count += n

        # Replace single banned words
        for pattern, _, _, replacement in self.banned_words:
            if replacement:
                # Handle multi-option replacements like "Architected / Engineered"
                clean_rep = replacement.split("/")[0].strip()
                new_text, n = pattern.subn(clean_rep, scrubbed)
                if n > 0:
                    scrubbed = new_text
                    count += n

        return scrubbed, count
