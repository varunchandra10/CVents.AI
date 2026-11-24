"""
test_resume_generator.py — CVents.AI
Unit and Integration Tests for Action-Context-Result Resume Bullet Generator (Phase 4.1).
"""

from datetime import datetime, timezone
from typing import Any, Sequence
import pytest
from pydantic import BaseModel

from backend.generation.resume_generator import (
    FluffRejectionError,
    GeneratedBulletDraft,
    ResumeBulletGenerator,
)
from backend.llm.base import LLMHealthStatus, LLMProvider, LLMResponse
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.generation import BulletPoint, ResumeSection


# ==============================================================================
# Mock LLM Providers
# ==============================================================================

class MockBulletProvider(LLMProvider):
    """Mock LLM Provider returning predictable GeneratedBulletDrafts."""

    def __init__(self, response_draft: GeneratedBulletDraft | None = None) -> None:
        self.response_draft = response_draft or GeneratedBulletDraft(
            action_verb="Architected",
            system_context="distributed task queue using Celery and Redis",
            result_or_tradeoff="reducing background processing latency by 45% under 12k QPS",
            full_bullet_text="Architected distributed task queue using Celery and Redis, reducing background processing latency by 45% under 12k QPS",
            contains_metric=True,
            metric_value="45%",
        )
        self.prompts_received: list[str] = []

    async def generate(self, prompt: str, **kwargs: Any) -> LLMResponse:
        self.prompts_received.append(prompt)
        return LLMResponse(content="ok", model="test-ollama")

    async def generate_structured(
        self, prompt: str, schema: type[BaseModel], **kwargs: Any
    ) -> Any:
        self.prompts_received.append(prompt)
        return self.response_draft

    async def health_check(
        self, required_models: Sequence[str] | None = None
    ) -> LLMHealthStatus:
        return LLMHealthStatus(status="OK", is_healthy=True, base_url="http://127.0.0.1:11434")

    async def embed(
        self, texts: Sequence[str], model: str | None = None
    ) -> list[list[float]]:
        return [[0.1] * 384 for _ in texts]

    async def close(self) -> None:
        pass


class FluffReturningProvider(MockBulletProvider):
    """Mock LLM that deliberately outputs generic fluff."""

    def __init__(self, fluff_text: str, verb: str = "Assisted") -> None:
        super().__init__(
            response_draft=GeneratedBulletDraft(
                action_verb=verb,
                system_context="team with development tasks and backend endpoints",
                result_or_tradeoff="improving overall system performance",
                full_bullet_text=fluff_text,
                contains_metric=False,
                metric_value=None,
            )
        )


class FailingProvider(MockBulletProvider):
    """Mock LLM that raises an exception to test fallback generation."""

    async def generate_structured(
        self, prompt: str, schema: type[BaseModel], **kwargs: Any
    ) -> Any:
        raise RuntimeError("Local LLM inference timeout")


# ==============================================================================
# Test Fixtures
# ==============================================================================

@pytest.fixture
def sample_evidence() -> EvidenceNode:
    return EvidenceNode(
        id="EVI-2026-0042",
        source_doc_id="SRC-2026-0001",
        page_number=1,
        raw_excerpt="Architected a multi-region Raft replication cluster in Go, achieving failover in under 200ms across 5 nodes.",
        claim_type=ClaimType.TOOL,
        confidence_score=1.0,
        verification_status=VerificationStatus.USER_CONFIRMED,
        created_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def evidence_without_metric() -> EvidenceNode:
    return EvidenceNode(
        id="EVI-2026-0043",
        source_doc_id="SRC-2026-0001",
        page_number=2,
        raw_excerpt="Refactored database query layer to eliminate N+1 queries by leveraging batch preloading.",
        claim_type=ClaimType.RESPONSIBILITY,
        confidence_score=0.95,
        verification_status=VerificationStatus.USER_CONFIRMED,
        created_at=datetime.now(timezone.utc),
    )


# ==============================================================================
# Unit & Integration Tests
# ==============================================================================

@pytest.mark.anyio
async def test_draft_bullet_acr_formula_and_evidence_linking(sample_evidence: EvidenceNode) -> None:
    """Verifies that generated bullets satisfy the ACR formula and link evidence properly."""
    provider = MockBulletProvider()
    generator = ResumeBulletGenerator(provider=provider)

    bullet = await generator.draft_bullet(
        evidence=sample_evidence,
        project_title="Distributed Consensus Engine",
        tech_stack=["Go", "Raft", "gRPC"],
        target_role="Distributed Systems Engineer",
    )

    # 1. Structural requirements
    assert isinstance(bullet, BulletPoint)
    assert bullet.id.startswith("BLT-")
    assert bullet.action_verb == "Architected"
    assert "Celery and Redis" in bullet.text or "Raft" in bullet.text

    # 2. Strict evidence linking
    assert bullet.primary_evidence_id == sample_evidence.id
    assert bullet.contains_metric is True
    assert bullet.metric_evidence_id == sample_evidence.id
    assert bullet.metric_value == "45%"

    # 3. Formatting checks
    assert not bullet.text.startswith(("-", "•", "*", "–"))
    assert not bullet.text.endswith(".")
    assert 20 <= len(bullet.text) <= 250


@pytest.mark.anyio
async def test_rejection_of_weak_action_verbs(sample_evidence: EvidenceNode) -> None:
    """Verifies that weak verbs like 'Assisted', 'Helped', 'Worked' raise FluffRejectionError."""
    weak_cases = [
        ("Assisted team with development of authentication service", "assisted"),
        ("Helped build the data ingestion pipeline", "helped"),
        ("Worked on fixing slow queries in PostgreSQL", "worked"),
        ("Participated in code reviews and sprint planning", "participated"),
    ]

    for fluff_text, verb in weak_cases:
        provider = FluffReturningProvider(fluff_text=fluff_text, verb=verb)
        generator = ResumeBulletGenerator(provider=provider)

        with pytest.raises(FluffRejectionError) as exc_info:
            await generator.draft_bullet(sample_evidence, strict_fluff_guard=True)

        assert "FLUFF_REJECTED" in exc_info.value.code
        assert "Weak action verb" in str(exc_info.value) or "fluff" in str(exc_info.value).lower()


@pytest.mark.anyio
async def test_rejection_of_banned_ai_tropes(sample_evidence: EvidenceNode) -> None:
    """Verifies that AI buzzwords like 'spearheaded', 'synergy', 'pivotal role' are rejected."""
    trope_cases = [
        "Spearheaded the development of a highly scalable microservice architecture",
        "Leveraged cross-team synergies to deliver transformative cloud platform",
        "Played a pivotal role as a results-driven professional delivering robust solutions",
    ]

    for trope_text in trope_cases:
        provider = FluffReturningProvider(fluff_text=trope_text, verb="Spearheaded")
        generator = ResumeBulletGenerator(provider=provider)

        with pytest.raises(FluffRejectionError) as exc_info:
            await generator.draft_bullet(sample_evidence, strict_fluff_guard=True)

        assert exc_info.value.status_code == 422
        assert "banned ai trope" in str(exc_info.value).lower() or "fluff" in str(exc_info.value).lower()


def test_sanitization_removes_leading_bullet_characters_and_trailing_periods() -> None:
    """Verifies leading bullets/hyphens and trailing periods are cleaned."""
    raw_bullet = "- • Architected high-throughput ingestion pipeline using Apache Kafka."
    clean = ResumeBulletGenerator.sanitize_bullet_text(raw_bullet)

    assert not clean.startswith(("-", "•", "*", " "))
    assert not clean.endswith(".")
    assert clean == "Architected high-throughput ingestion pipeline using Apache Kafka"


@pytest.mark.anyio
async def test_fallback_generation_on_llm_failure(sample_evidence: EvidenceNode) -> None:
    """Verifies that fallback synthesis produces valid ACR bullets when LLM is offline."""
    failing_provider = FailingProvider()
    generator = ResumeBulletGenerator(provider=failing_provider)

    bullet = await generator.draft_bullet(
        evidence=sample_evidence,
        project_title="Raft Engine",
        tech_stack=["Go", "Docker"],
    )

    assert isinstance(bullet, BulletPoint)
    assert bullet.primary_evidence_id == sample_evidence.id
    assert bullet.action_verb in {"Architected", "Engineered"}
    assert not bullet.text.startswith("-")
    assert 20 <= len(bullet.text) <= 250


@pytest.mark.anyio
async def test_draft_bullets_for_multiple_evidence_nodes(
    sample_evidence: EvidenceNode, evidence_without_metric: EvidenceNode
) -> None:
    """Verifies batch bullet generation across multiple project evidence nodes."""
    provider = MockBulletProvider()
    generator = ResumeBulletGenerator(provider=provider)

    evidence_nodes = [sample_evidence, evidence_without_metric]
    bullets = await generator.draft_bullets_for_evidence(
        evidence_list=evidence_nodes,
        project_title="Cloud Native Gateway",
        tech_stack=["Python", "FastAPI", "Redis"],
    )

    assert len(bullets) == 2
    assert bullets[0].id != bullets[1].id
    assert bullets[0].primary_evidence_id == sample_evidence.id
    assert bullets[1].primary_evidence_id == evidence_without_metric.id


@pytest.mark.anyio
async def test_generate_project_section(
    sample_evidence: EvidenceNode, evidence_without_metric: EvidenceNode
) -> None:
    """Verifies generation of a complete ResumeSection for a project."""
    provider = MockBulletProvider()
    generator = ResumeBulletGenerator(provider=provider)

    section = await generator.generate_project_section(
        project_name="High-Performance Gateway",
        evidence_list=[sample_evidence, evidence_without_metric],
        display_order=2,
        tech_stack=["Go", "PostgreSQL"],
    )

    assert isinstance(section, ResumeSection)
    assert section.section_name == "High-Performance Gateway"
    assert section.display_order == 2
    assert len(section.bullets) == 2
    assert section.free_text is None
