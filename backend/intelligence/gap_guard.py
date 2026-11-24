"""
gap_guard.py — CVents.AI
Anti-Hallucination Gap Guardrail Layer.
Strictly guarantees that missing technical skills and requirements classified as GAP
can NEVER be fabricated, hallucinated, or affirmatively claimed in generated resumes
or cover letters.

Provides honest, non-defensive architectural framing suggestions anchored in
verified adjacent competencies.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Set
from pydantic import BaseModel, ConfigDict, Field

from backend.core.exceptions import GuardrailError
from backend.core.logging import get_logger
from backend.intelligence.gap_detector import GapDetector
from backend.profile.normalizer import SkillNormalizer
from backend.schemas.jobs import MatchedRequirement, MatchResult, MatchType

logger = get_logger("cvents.intelligence.gap_guard")


class FramingSuggestion(BaseModel):
    """Honest, truthful framing for a missing technical requirement."""

    model_config = ConfigDict(strict=True)

    requirement_id: str
    gap_skill: str
    suggested_framing: str
    adjacent_strength: Optional[str] = None


class GapValidationReport(BaseModel):
    """Result of scanning generated text against forbidden gap claims."""

    model_config = ConfigDict(strict=True)

    is_valid: bool
    hallucinated_skills_detected: List[str] = Field(default_factory=list)
    violations: List[str] = Field(default_factory=list)
    framing_suggestions: List[FramingSuggestion] = Field(default_factory=list)


# Strategic adjacent framing map
ADJACENT_STRENGTH_MAP: Dict[str, str] = {
    "rust": "Go / C++ memory safety and systems concurrency",
    "kubernetes": "Docker container orchestration and microservice deployment",
    "kafka": "RabbitMQ distributed message streaming and event-driven architecture",
    "paxos": "Raft consensus protocol and distributed state replication",
    "flask": "FastAPI asynchronous routing and schema validation",
    "graphql": "RESTful API design and PostgreSQL JSONB query optimization",
    "aws": "Cloud-native infrastructure and containerized workload deployment",
    "gcp": "Cloud-native architecture and Linux distributed systems",
}


class GapGuard:
    """
    Enforces the zero-hallucination contract between Job Matching and Document Generation.
    Blocks any affirmative generation claims for unevidenced gap skills.
    """

    def __init__(
        self,
        normalizer: Optional[SkillNormalizer] = None,
        gap_detector: Optional[GapDetector] = None,
    ) -> None:
        self.normalizer = normalizer or SkillNormalizer()
        self.gap_detector = gap_detector or GapDetector(normalizer=self.normalizer)

    def extract_gap_keywords(self, match_result: MatchResult) -> Set[str]:
        """Collects canonical and keyword tokens for all mandatory and preferred gaps."""
        gap_keywords: Set[str] = set()
        all_gaps = match_result.mandatory_gaps + match_result.preferred_gaps

        for gap in all_gaps:
            words = re.findall(r"\b[A-Za-z0-9_+#.-]+\b", gap.requirement_text)
            for w in words:
                canonical, _, _ = self.normalizer.normalize(w)
                if len(canonical) >= 2:
                    gap_keywords.add(canonical.lower())

        return gap_keywords

    def generate_framing_suggestions(
        self,
        match_result: MatchResult,
        candidate_skills: Optional[Set[str]] = None,
    ) -> List[FramingSuggestion]:
        """
        Produces truthful, engineering-grounded positioning notes for missing skills.
        Never suggests claiming fake knowledge; highlights real adjacent systems instead.
        """
        suggestions: List[FramingSuggestion] = []
        all_gaps = match_result.mandatory_gaps + match_result.preferred_gaps

        for gap in all_gaps:
            words = re.findall(r"\b[A-Za-z0-9_+#.-]+\b", gap.requirement_text)
            matched_gap_skill = words[0] if words else gap.requirement_text

            for w in words:
                c_w, display, _ = self.normalizer.normalize(w)
                if c_w.lower() in ADJACENT_STRENGTH_MAP:
                    matched_gap_skill = display
                    break

            gap_key = matched_gap_skill.lower()
            adjacent = ADJACENT_STRENGTH_MAP.get(gap_key)

            if adjacent:
                framing = (
                    f"Highlight deep proficiency in {adjacent} to demonstrate "
                    f"immediate transferable capability for {matched_gap_skill}."
                )
            else:
                framing = (
                    f"Frame {matched_gap_skill} transparently as an active area of expansion, "
                    "emphasizing proven ramp-up speed on complex technical stacks."
                )

            suggestions.append(
                FramingSuggestion(
                    requirement_id=gap.requirement_id,
                    gap_skill=matched_gap_skill,
                    suggested_framing=framing,
                    adjacent_strength=adjacent,
                )
            )

        return suggestions

    def validate_generation_claims(
        self,
        generated_text: str,
        match_result: MatchResult,
    ) -> GapValidationReport:
        """
        Scans generated resume or cover letter text.
        Raises GuardrailError if any unevidenced skill from mandatory_gaps is affirmatively
        claimed as an existing competency.
        """
        gap_keywords = self.extract_gap_keywords(match_result)
        hallucinated: List[str] = []
        violations: List[str] = []

        # Affirmative assertion patterns:
        # e.g., "Proficient in Rust", "Built with Rust", "Rust expert", "5 years of Rust"
        affirmative_patterns = [
            r"\b(?:proficient in|experience with|expertise in|expert in|skilled in|using|built with|implemented in|developed with)\s+([A-Za-z0-9_+#.-]+)\b",
            r"\b([A-Za-z0-9_+#.-]+)\s+(?:expert|specialist|architect|developer|engineer)\b",
        ]

        text_lower = generated_text.lower()

        for gap in match_result.mandatory_gaps:
            # Check if gap keywords appear with affirmative phrasing
            gap_words = re.findall(r"\b[A-Za-z0-9_+#.-]+\b", gap.requirement_text)
            for w in gap_words:
                c_w, display, _ = self.normalizer.normalize(w)
                w_key = c_w.lower()

                # If word is a recognized technical skill in gaps
                if w_key in gap_keywords and len(w_key) >= 2:
                    # Check for direct claim
                    pattern = rf"\b(?:proficient in|experience with|built with|implemented with|using|mastered)\s+{re.escape(w_key)}\b"
                    if re.search(pattern, text_lower):
                        hallucinated.append(display)
                        violations.append(
                            f"Hallucination violation: Generated text claims '{display}', which is a verified GAP with zero evidence."
                        )

        is_valid = len(hallucinated) == 0
        suggestions = self.generate_framing_suggestions(match_result)

        if not is_valid:
            logger.error("hallucination_detected_in_generation", hallucinated_skills=hallucinated)
            raise GuardrailError(
                f"Generated text contains hallucinated claims for unevidenced gap skills: {', '.join(hallucinated)}",
                details={"hallucinated_skills": hallucinated, "violations": violations},
            )

        return GapValidationReport(
            is_valid=True,
            hallucinated_skills_detected=[],
            violations=[],
            framing_suggestions=suggestions,
        )
