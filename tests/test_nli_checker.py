"""
test_nli_checker.py — CVents.AI
Unit and Integration Tests for NLI Fact Entailment Checker (Phase 5.1).
Verifies Acceptance Gate Phase 5:
- Zero hallucinated claims pass NLI verification.
- Entailment probabilities >= 0.85 pass; < 0.85 are quarantined.
- Contradictory claims are strictly rejected.
"""

from datetime import datetime, timezone
import pytest

from backend.guardrails.nli_checker import NLIFactChecker
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.generation import BulletPoint
from backend.schemas.guardrails import EntailmentLabel, EntailmentResult, GroundednessReport


@pytest.fixture
def checker() -> NLIFactChecker:
    return NLIFactChecker(threshold=0.85)


@pytest.fixture
def verified_evidence() -> EvidenceNode:
    return EvidenceNode(
        id="EVI-2026-0001",
        source_doc_id="SRC-2026-0001",
        page_number=1,
        raw_excerpt="Architected a multi-region Raft replication cluster in Go, achieving failover in under 200ms across 5 nodes.",
        claim_type=ClaimType.TOOL,
        confidence_score=1.0,
        verification_status=VerificationStatus.USER_CONFIRMED,
        created_at=datetime.now(timezone.utc),
    )


def test_entailment_verified_claim_passes_threshold(
    checker: NLIFactChecker, verified_evidence: EvidenceNode
) -> None:
    """Verifies that a well-grounded claim passes with P(entailment) >= 0.85."""
    bullet = BulletPoint(
        id="BLT-2026-0001",
        text="Architected multi-region Raft replication cluster in Go, achieving failover in under 200ms across 5 nodes",
        primary_evidence_id=verified_evidence.id,
        action_verb="Architected",
        contains_metric=True,
        metric_value="200ms",
        metric_evidence_id=verified_evidence.id,
    )

    result = checker.check_bullet(bullet, verified_evidence)

    assert isinstance(result, EntailmentResult)
    assert result.passed_threshold is True
    assert result.entailment_probability >= 0.85
    assert result.label == EntailmentLabel.ENTAILMENT
    assert bullet.entailment_passed is True
    assert bullet.quarantined is False


def test_hallucinated_unverified_claim_is_quarantined(
    checker: NLIFactChecker, verified_evidence: EvidenceNode
) -> None:
    """
    Acceptance Gate Phase 5:
    Zero hallucinated claims pass NLI verification.
    """
    # Bullet claims Apache Spark and AWS EMR which are not in the Raft Go evidence
    hallucinated_bullet = BulletPoint(
        id="BLT-2026-0002",
        text="Engineered big data ETL pipelines utilizing Apache Spark and AWS EMR to process 100TB daily",
        primary_evidence_id=verified_evidence.id,
        action_verb="Engineered",
        contains_metric=True,
        metric_value="100TB",
        metric_evidence_id=verified_evidence.id,
    )

    result = checker.check_bullet(hallucinated_bullet, verified_evidence)

    assert result.passed_threshold is False
    assert result.entailment_probability < 0.85
    assert hallucinated_bullet.quarantined is True
    assert hallucinated_bullet.entailment_passed is False


def test_contradictory_metric_claim_triggers_rejection(
    checker: NLIFactChecker, verified_evidence: EvidenceNode
) -> None:
    """Verifies that an exaggerated or contradictory metric assertion is rejected."""
    # Premise says failover under 200ms across 5 nodes; bullet claims 99.999% and 1000 nodes
    fabricated_bullet = BulletPoint(
        id="BLT-2026-0003",
        text="Architected distributed cluster achieving 99.999% uptime across 1000 nodes with 50000 QPS",
        primary_evidence_id=verified_evidence.id,
        action_verb="Architected",
        contains_metric=True,
        metric_value="99.999%",
        metric_evidence_id=verified_evidence.id,
    )

    result = checker.check_bullet(fabricated_bullet, verified_evidence)

    assert result.passed_threshold is False
    assert result.label in {EntailmentLabel.CONTRADICTION, EntailmentLabel.NEUTRAL}
    assert fabricated_bullet.quarantined is True


def test_probabilities_strictly_sum_to_one(checker: NLIFactChecker) -> None:
    """Verifies invariant: P(entailment) + P(neutral) + P(contradiction) == 1.0."""
    result = checker.check_pair(
        premise="Engineered high-throughput event processing engine in Rust.",
        hypothesis="Implemented asynchronous event ingestion service using Rust.",
    )

    total_prob = (
        result.entailment_probability
        + result.neutral_probability
        + result.contradiction_probability
    )
    assert abs(total_prob - 1.0) < 0.01


def test_check_document_groundedness_report(
    checker: NLIFactChecker, verified_evidence: EvidenceNode
) -> None:
    """Verifies that check_document aggregates results into a valid GroundednessReport."""
    b_pass = BulletPoint(
        id="BLT-2026-0001",
        text="Architected multi-region Raft replication cluster in Go, achieving failover in under 200ms across 5 nodes",
        primary_evidence_id=verified_evidence.id,
        action_verb="Architected",
        contains_metric=True,
        metric_value="200ms",
        metric_evidence_id=verified_evidence.id,
    )
    b_fail = BulletPoint(
        id="BLT-2026-0002",
        text="Engineered deep learning vision model in PyTorch detecting anomalies with 98% accuracy",
        primary_evidence_id=verified_evidence.id,
        action_verb="Engineered",
        contains_metric=True,
        metric_value="98%",
        metric_evidence_id=verified_evidence.id,
    )

    pairs = [(b_pass, verified_evidence), (b_fail, verified_evidence)]
    report = checker.check_document("DOC-2026-0001", pairs)

    assert isinstance(report, GroundednessReport)
    assert report.total_claims_checked == 2
    assert report.claims_passed == 1
    assert report.claims_quarantined == 1
    assert report.overall_passed is False
    assert report.retry_triggered is True
