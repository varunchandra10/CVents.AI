"""
test_anti_ai_linter.py — CVents.AI
Unit and Integration Tests for Anti-AI Tone & Trope Scrubber (Phase 4.2).
"""

import pytest

from backend.core.exceptions import GuardrailError
from backend.generation.anti_ai_linter import (
    AntiAILinter,
    LintReport,
    ViolationCategory,
    ViolationSeverity,
)
from backend.schemas.generation import BulletPoint


@pytest.fixture
def linter() -> AntiAILinter:
    return AntiAILinter()


# ==============================================================================
# Banned AI Word Tests
# ==============================================================================

def test_detects_banned_ai_single_words(linter: AntiAILinter) -> None:
    """Verifies that classic single-word AI tells are flagged as ERROR."""
    test_cases = [
        "Spearheaded the development of the event-driven microservices architecture",
        "Leveraged cross-functional team synergies to maximize system throughput",
        "Delved into the memory management profiling for Kafka consumers",
        "Constructed a tapestry of modern serverless functions across cloud regions",
        "Created a game-changer analytics engine for financial risk calculations",
        "Delivered a transformative overhaul of the PostgreSQL database cluster",
    ]

    for sentence in test_cases:
        report = linter.lint_text(sentence)
        assert not report.passed
        assert report.error_count >= 1
        assert any(v.category == ViolationCategory.BANNED_AI_WORD for v in report.violations)


# ==============================================================================
# Banned AI Phrase & Cliché Tests
# ==============================================================================

def test_detects_banned_ai_phrases(linter: AntiAILinter) -> None:
    """Verifies that cliché AI phrases and corporate platitudes are flagged."""
    phrases = [
        "This project is a testament to the robust architecture designed by our team.",
        "Played a pivotal role in maintaining 99.99% uptime for the distributed cluster.",
        "Results-driven professional with 5 years experience building scalable backends.",
        "Passionate developer excited about modern cloud-native architectures.",
        "In today's fast-paced world, low latency microservices are essential.",
        "Ready to hit the ground running with cutting-edge technology.",
    ]

    for text in phrases:
        report = linter.lint_text(text)
        assert not report.passed
        assert report.error_count >= 1
        assert any(v.category == ViolationCategory.BANNED_AI_PHRASE for v in report.violations)


# ==============================================================================
# Weak Phrasing & Fluff Tests
# ==============================================================================

def test_detects_weak_and_fluffy_phrases(linter: AntiAILinter) -> None:
    """Verifies that passive and non-committal phrasing is flagged."""
    weak_texts = [
        "Assisted the team with migrating legacy workloads to Kubernetes.",
        "Helped develop the REST API documentation and frontend endpoints.",
        "Worked on backend database performance and query optimization.",
        "Responsible for running integration test suites and deployments.",
        "Handled various tasks across multiple sprints and production cycles.",
    ]

    for text in weak_texts:
        report = linter.lint_text(text)
        assert not report.passed
        assert report.error_count >= 1
        assert any(v.category == ViolationCategory.WEAK_PHRASE for v in report.violations)


# ==============================================================================
# Structural Rule Tests: Repetitive Opening Verbs & Monotony
# ==============================================================================

def test_detects_consecutive_identical_opening_verbs(linter: AntiAILinter) -> None:
    """Verifies that 2 consecutive bullets starting with the same verb are flagged."""
    bullets = [
        "Architected distributed task queue using Celery and Redis to handle 10k QPS",
        "Architected high-throughput ingestion pipeline using Apache Kafka and Go",
        "Benchmarked system latency across 5 regional nodes achieving 180ms p99",
    ]

    report = linter.lint_bullets(bullets)
    assert not report.passed
    assert any(v.category == ViolationCategory.REPETITIVE_STRUCTURE for v in report.violations)
    assert "consecutive" in report.violations[0].message.lower()


def test_detects_verb_monotony(linter: AntiAILinter) -> None:
    """Verifies that using the same verb for >35% of bullets raises a warning."""
    bullets = [
        "Implemented distributed task queue using Celery and Redis to handle 10k QPS",
        "Implemented high-throughput ingestion pipeline using Apache Kafka and Go",
        "Implemented OAuth2 token validation middleware reducing latency by 20%",
        "Benchmarked system latency across 5 regional nodes achieving 180ms p99",
    ]

    report = linter.lint_bullets(bullets)
    # Monotony is a warning, so report may still pass if no errors
    assert report.warning_count >= 1
    assert any(v.category == ViolationCategory.VERB_MONOTONY for v in report.violations)


# ==============================================================================
# Bullet Length Bounds Tests
# ==============================================================================

def test_detects_bullet_length_violations(linter: AntiAILinter) -> None:
    """Verifies that bullets that are too short (<20) or too long (>250) are flagged."""
    too_short = "Fixed slow query"
    too_long = "Architected " + ("very long system details " * 20)

    report = linter.lint_bullets([too_short, too_long])
    assert not report.passed
    assert report.error_count >= 2
    assert any(v.category == ViolationCategory.LENGTH_VIOLATION for v in report.violations)


# ==============================================================================
# Clean Engineering Content Tests
# ==============================================================================

def test_passes_clean_authentic_engineering_bullets(linter: AntiAILinter) -> None:
    """Verifies authentic engineering bullets pass with a high score and 0 errors."""
    clean_bullets = [
        "Architected distributed WAL replication engine in Go, reducing replica recovery time by 40%",
        "Benchmarked PostgreSQL query execution under 10k concurrent clients to isolate lock contention",
        "Containerized legacy monolith using Docker and orchestrated multi-region deployments via Kubernetes",
        "Optimized Redis cache eviction policy from LRU to LFU, increasing cache hit ratio by 18%",
    ]

    report = linter.lint_bullets(clean_bullets)
    assert report.passed is True
    assert report.error_count == 0
    assert report.score >= 95.0


def test_works_with_bulletpoint_schema_instances(linter: AntiAILinter) -> None:
    """Verifies that BulletPoint Pydantic instances are linted seamlessly."""
    bp1 = BulletPoint(
        id="BLT-2026-0001",
        text="Architected distributed task queue using Celery and Redis to handle 10k QPS",
        primary_evidence_id="EVI-2026-0001",
        action_verb="Architected",
    )
    bp2 = BulletPoint(
        id="BLT-2026-0002",
        text="Refactored database schema eliminating 12 redundant foreign key lookups",
        primary_evidence_id="EVI-2026-0002",
        action_verb="Refactored",
    )

    report = linter.lint_bullets([bp1, bp2])
    assert report.passed is True
    assert report.error_count == 0


# ==============================================================================
# assert_clean Guardrail & Text Scrubbing Tests
# ==============================================================================

def test_assert_clean_raises_guardrail_error_on_violations(linter: AntiAILinter) -> None:
    """Verifies that assert_clean raises GuardrailError with status 422."""
    fluff = "Spearheaded development while collaborating with team on various tasks."

    with pytest.raises(GuardrailError) as exc_info:
        linter.assert_clean(fluff)

    assert exc_info.value.code == "ANTI_AI_LINT_ERROR"
    assert exc_info.value.status_code == 422


def test_scrub_text_replaces_tropes_with_engineering_alternatives(linter: AntiAILinter) -> None:
    """Verifies that scrub_text replaces known AI buzzwords with authentic alternatives."""
    raw = "Spearheaded the integration to leverage modern synergies."
    scrubbed, count = linter.scrub_text(raw)

    assert count >= 3
    assert "spearheaded" not in scrubbed.lower()
    assert "leverage" not in scrubbed.lower()
    assert "synergies" not in scrubbed.lower()
    assert "Architected" in scrubbed or "Engineered" in scrubbed
