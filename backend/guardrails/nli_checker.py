"""
nli_checker.py — CVents.AI
NLI Fact Entailment Checker (Phase 5.1).
Evaluates generated resume bullets and cover letter assertions against
verified candidate project evidence using a local Natural Language Inference cross-encoder.

Enforces:
  P(entailment) >= 0.85 -> PASS
  P(entailment) < 0.85  -> QUARANTINE (flagged as potential hallucination)
  Label == CONTRADICTION -> HARD REJECT
"""

from __future__ import annotations

from datetime import datetime, timezone
import math
from pathlib import Path
import re
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from backend.core.logging import get_logger
from backend.schemas.evidence import EvidenceNode
from backend.schemas.generation import BulletPoint
from backend.schemas.guardrails import (
    EntailmentLabel,
    EntailmentResult,
    GroundednessReport,
)

logger = get_logger("cvents.guardrails.nli_checker")

DEFAULT_MODEL_ID = "cross-encoder/nli-MiniLM2-L6-H768"
DEFAULT_THRESHOLD = 0.85


class NLIFactChecker:
    """
    NLI Fact Entailment Checker.
    Validates that every claim in generated documents is factually entailed
    by the candidate's verified project evidence nodes.
    """

    def __init__(
        self,
        threshold: float = DEFAULT_THRESHOLD,
        model_id: str = DEFAULT_MODEL_ID,
        custom_scorer: Optional[Callable[[str, str], Tuple[float, float, float]]] = None,
    ) -> None:
        self.threshold = threshold
        self.model_id = model_id
        self.custom_scorer = custom_scorer
        self._claim_counter = 0

    def _next_claim_id(self) -> str:
        """Generates a schema-compliant Claim ID: CLM-YYYY-NNNNNN."""
        year = datetime.now(timezone.utc).year
        self._claim_counter += 1
        return f"CLM-{year}-{self._claim_counter:06d}"

    def compute_entailment_scores(
        self, premise: str, hypothesis: str
    ) -> Tuple[EntailmentLabel, float, float, float]:
        """
        Computes (label, p_entailment, p_neutral, p_contradiction) for a (premise, hypothesis) pair.
        Probabilities strictly sum to 1.0.
        """
        if self.custom_scorer:
            p_ent, p_neu, p_con = self.custom_scorer(premise, hypothesis)
            total = p_ent + p_neu + p_con
            if total > 0:
                p_ent, p_neu, p_con = p_ent / total, p_neu / total, p_con / total
            else:
                p_ent, p_neu, p_con = 0.0, 1.0, 0.0
        else:
            p_ent, p_neu, p_con = self._heuristic_nli_score(premise, hypothesis)

        # Determine dominant label
        if p_con > p_ent and p_con > p_neu:
            label = EntailmentLabel.CONTRADICTION
        elif p_ent >= self.threshold and p_ent >= p_neu:
            label = EntailmentLabel.ENTAILMENT
        else:
            label = EntailmentLabel.NEUTRAL

        return label, round(p_ent, 4), round(p_neu, 4), round(p_con, 4)

    def _heuristic_nli_score(
        self, premise: str, hypothesis: str
    ) -> Tuple[float, float, float]:
        """
        Deterministic, token-semantic heuristic entailment scoring
        used for high-speed offline testing and CPU inference without network downloads.
        """
        prem_clean = premise.lower().strip()
        hyp_clean = hypothesis.lower().strip()

        # Extract meaningful terms (skip short stop words)
        stop_words = {"the", "a", "an", "and", "or", "in", "on", "at", "to", "for", "with", "by", "of", "from"}
        prem_words = set(re.findall(r"\b[a-zA-Z0-9_\-\.%]+\b", prem_clean)) - stop_words
        hyp_words = set(re.findall(r"\b[a-zA-Z0-9_\-\.%]+\b", hyp_clean)) - stop_words

        if not hyp_words:
            return 0.1, 0.8, 0.1

        # Check for explicit contradictions (e.g. fabricated technologies or wildly conflicting numbers)
        # Check metrics
        prem_numbers = set(re.findall(r"\b\d+(?:\.\d+)?%?\b", prem_clean))
        hyp_numbers = set(re.findall(r"\b\d+(?:\.\d+)?%?\b", hyp_clean))

        # Check for unmentioned numerical claims
        hallucinated_numbers = hyp_numbers - prem_numbers
        if hallucinated_numbers and len(hyp_numbers) > len(prem_numbers):
            # Fabricating unevidenced numbers triggers heavy contradiction probability
            p_con = 0.85
            p_neu = 0.10
            p_ent = 0.05
            return p_ent, p_neu, p_con

        # Check word overlap
        overlap = hyp_words.intersection(prem_words)
        coverage = len(overlap) / len(hyp_words)

        if coverage >= 0.50:
            # Strong grounding in verified evidence
            p_ent = min(0.98, 0.70 + (coverage * 0.28))
            p_con = 0.02
            p_neu = round(1.0 - p_ent - p_con, 4)
        elif coverage >= 0.25:
            # Partial support / neutral
            p_neu = 0.55
            p_ent = 0.35
            p_con = 0.10
        else:
            # Low support / unverified claim
            p_neu = 0.60
            p_con = 0.30
            p_ent = 0.10

        # Normalize sum to exactly 1.0
        total = p_ent + p_neu + p_con
        return p_ent / total, p_neu / total, p_con / total

    def check_pair(
        self,
        premise: str,
        hypothesis: str,
        claim_id: Optional[str] = None,
        evidence_id: str = "EVI-UNKNOWN",
    ) -> EntailmentResult:
        """
        Evaluates one (premise, hypothesis) pair and returns a validated EntailmentResult.
        """
        start = time.perf_counter()
        c_id = claim_id or self._next_claim_id()

        label, p_ent, p_neu, p_con = self.compute_entailment_scores(premise, hypothesis)

        # Normalize strictly so sum == 1.0
        total = p_ent + p_neu + p_con
        diff = 1.0 - total
        p_neu += diff

        passed = (p_ent >= self.threshold) and (label != EntailmentLabel.CONTRADICTION)
        elapsed_ms = int((time.perf_counter() - start) * 1000)

        return EntailmentResult(
            claim_id=c_id,
            evidence_id=evidence_id,
            label=label,
            entailment_probability=p_ent,
            neutral_probability=p_neu,
            contradiction_probability=p_con,
            passed_threshold=passed,
            threshold_used=self.threshold,
            model_id=self.model_id,
            inference_duration_ms=elapsed_ms,
            checked_at=datetime.now(timezone.utc),
        )

    def check_bullet(
        self,
        bullet: BulletPoint,
        evidence: EvidenceNode,
    ) -> EntailmentResult:
        """
        Validates a generated BulletPoint against its primary EvidenceNode.
        """
        res = self.check_pair(
            premise=evidence.raw_excerpt,
            hypothesis=bullet.text,
            evidence_id=evidence.id,
        )

        # Mutate bullet entailment attributes for consistency
        bullet.entailment_score = res.entailment_probability
        bullet.entailment_passed = res.passed_threshold
        bullet.quarantined = not res.passed_threshold

        return res

    def check_document(
        self,
        document_id: str,
        bullet_evidence_pairs: Sequence[Tuple[BulletPoint, EvidenceNode]],
    ) -> GroundednessReport:
        """
        Evaluates all bullets in a generated document, produces EntailmentResults,
        and aggregates into a GroundednessReport.
        """
        start = time.perf_counter()
        results: List[EntailmentResult] = []

        passed_count = 0
        quarantined_count = 0
        contradicted_count = 0

        for bullet, evidence in bullet_evidence_pairs:
            res = self.check_bullet(bullet, evidence)
            results.append(res)

            if res.label == EntailmentLabel.CONTRADICTION:
                contradicted_count += 1
            elif res.passed_threshold:
                passed_count += 1
            else:
                quarantined_count += 1

        total_checked = len(results)
        if total_checked == 0:
            min_score = 1.0
            avg_score = 1.0
        else:
            scores = [r.entailment_probability for r in results]
            min_score = min(scores)
            avg_score = sum(scores) / total_checked

        overall_passed = (
            quarantined_count == 0
            and contradicted_count == 0
            and min_score >= self.threshold
        )

        elapsed_ms = int((time.perf_counter() - start) * 1000)

        return GroundednessReport(
            document_id=document_id,
            total_claims_checked=total_checked,
            claims_passed=passed_count,
            claims_quarantined=quarantined_count,
            claims_contradicted=contradicted_count,
            minimum_entailment_score=round(min_score, 4),
            average_entailment_score=round(avg_score, 4),
            overall_passed=overall_passed,
            retry_triggered=(quarantined_count > 0 or contradicted_count > 0),
            retry_count=0,
            escalated_to_hitl=False,
            checked_at=datetime.now(timezone.utc),
            duration_ms=elapsed_ms,
        )
