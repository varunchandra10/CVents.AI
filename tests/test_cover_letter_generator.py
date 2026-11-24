"""
test_cover_letter_generator.py — CVents.AI
Unit and Integration Tests for Tailored Technical Cover Letter Generator (Phase 4.3).
"""

from datetime import datetime, timezone
from typing import Any, Sequence
import pytest
from pydantic import BaseModel

from backend.generation.cover_letter_generator import (
    CoverLetterGenerator,
    GeneratedCoverLetterDraft,
)
from backend.llm.base import LLMHealthStatus, LLMProvider, LLMResponse
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.generation import CoverLetterPayload
from backend.schemas.jobs import (
    JobAnalysisStatus,
    JobDescription,
    JobRequirement,
    RequirementType,
)


class MockCoverLetterProvider(LLMProvider):
    """Mock LLM returning a valid structured cover letter draft."""

    def __init__(self, draft: GeneratedCoverLetterDraft | None = None) -> None:
        self.draft = draft or GeneratedCoverLetterDraft(
            opening_paragraph=(
                "I am writing to express my strong technical interest in the Principal Systems Engineer "
                "position at Datadog. With extensive experience architecting distributed replication systems, "
                "concurrency runtimes, and high-throughput data processing pipelines, my background directly aligns "
                "with the operational and latency demands of your telemetry infrastructure."
            ),
            body_paragraph=(
                "In my recent project on a distributed Raft consensus engine, I architected a multi-region Raft "
                "replication cluster in Go, achieving failover in under 200ms across 5 geographically distributed nodes. "
                "Additionally, I refactored the database query layer to eliminate N+1 queries by leveraging batch "
                "preloading, reducing p99 latency by 35% under 10k QPS. These engineering decisions required balancing "
                "strict linearizable consistency against write latency while operating under tight memory constraints."
            ),
            closing_paragraph=(
                "I welcome the opportunity to discuss how my systems engineering skills and project experience can "
                "support the infrastructure scalability goals of Datadog. Thank you for your consideration."
            ),
            evidence_ids_cited=["EVI-2026-0001", "EVI-2026-0002"],
        )

    async def generate(self, prompt: str, **kwargs: Any) -> LLMResponse:
        return LLMResponse(content="ok", model="test-ollama")

    async def generate_structured(
        self, prompt: str, schema: type[BaseModel], **kwargs: Any
    ) -> Any:
        return self.draft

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


class FailingCoverLetterProvider(MockCoverLetterProvider):
    """Mock provider that simulates LLM timeout."""

    async def generate_structured(
        self, prompt: str, schema: type[BaseModel], **kwargs: Any
    ) -> Any:
        raise RuntimeError("LLM inference unavailable")


@pytest.fixture
def sample_job() -> JobDescription:
    now = datetime.now(timezone.utc)
    return JobDescription(
        id="JOB-2026-0001",
        company_name="Datadog",
        role_title="Principal Systems Engineer",
        raw_text="Datadog is looking for a Principal Systems Engineer to build high-scale distributed telemetry systems across global cloud infrastructure.",
        sha256_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        imported_at=now,
        analysis_status=JobAnalysisStatus.COMPLETED,
        injection_scan_passed=True,
        mandatory_requirements=[
            JobRequirement(
                id="REQ-2026-0001",
                job_id="JOB-2026-0001",
                raw_text="Experience building distributed systems in Go",
                normalized_text="Experience building distributed systems in Go",
                requirement_type=RequirementType.MANDATORY,
                category="skill",
                keywords=["Go", "Distributed Systems"],
            )
        ],
        preferred_requirements=[],
    )


@pytest.fixture
def sample_evidence_items() -> list[EvidenceNode]:
    now = datetime.now(timezone.utc)
    return [
        EvidenceNode(
            id="EVI-2026-0001",
            source_doc_id="SRC-2026-0001",
            page_number=1,
            raw_excerpt="Architected a multi-region Raft replication cluster in Go, achieving failover in under 200ms across 5 nodes.",
            claim_type=ClaimType.TOOL,
            confidence_score=1.0,
            verification_status=VerificationStatus.USER_CONFIRMED,
            created_at=now,
        ),
        EvidenceNode(
            id="EVI-2026-0002",
            source_doc_id="SRC-2026-0001",
            page_number=2,
            raw_excerpt="Refactored database query layer to eliminate N+1 queries by leveraging batch preloading, reducing p99 latency by 35%.",
            claim_type=ClaimType.METRIC,
            confidence_score=1.0,
            verification_status=VerificationStatus.USER_CONFIRMED,
            created_at=now,
        ),
    ]


# ==============================================================================
# Unit Tests
# ==============================================================================

@pytest.mark.anyio
async def test_generate_cover_letter_structure_and_evidence(
    sample_job: JobDescription, sample_evidence_items: list[EvidenceNode]
) -> None:
    """Verifies that generated cover letter conforms to schema and cites evidence properly."""
    provider = MockCoverLetterProvider()
    generator = CoverLetterGenerator(provider=provider)

    cover_letter = await generator.generate_cover_letter(
        job=sample_job,
        candidate_name="Alex Mercer",
        candidate_email="alex.mercer@example.com",
        evidence_items=sample_evidence_items,
        profile_id="PRF-2026-0001",
        profile_revision=1,
        primary_project_name="Raft Consensus Engine",
    )

    assert isinstance(cover_letter, CoverLetterPayload)
    assert cover_letter.id.startswith("CVL-")
    assert cover_letter.company_name == "Datadog"
    assert cover_letter.role_title == "Principal Systems Engineer"
    assert "Datadog" in cover_letter.opening_paragraph
    assert "Principal Systems Engineer" in cover_letter.opening_paragraph

    # Check evidence citation
    assert "EVI-2026-0001" in cover_letter.evidence_ids_used
    assert "EVI-2026-0002" in cover_letter.evidence_ids_used

    # Check schema lengths
    assert len(cover_letter.opening_paragraph) >= 100
    assert len(cover_letter.body_paragraph) >= 150
    assert len(cover_letter.closing_paragraph) >= 80


@pytest.mark.anyio
async def test_cover_letter_passes_anti_ai_linter(
    sample_job: JobDescription, sample_evidence_items: list[EvidenceNode]
) -> None:
    """Verifies that generated cover letter passes the AntiAILinter with 0 errors."""
    provider = MockCoverLetterProvider()
    generator = CoverLetterGenerator(provider=provider)

    cover_letter = await generator.generate_cover_letter(
        job=sample_job,
        candidate_name="Alex Mercer",
        candidate_email="alex.mercer@example.com",
        evidence_items=sample_evidence_items,
        profile_id="PRF-2026-0001",
        strict_anti_ai=True,
    )

    full_text = f"{cover_letter.opening_paragraph}\n\n{cover_letter.body_paragraph}\n\n{cover_letter.closing_paragraph}"
    report = generator.linter.lint_text(full_text)
    assert report.passed is True
    assert report.error_count == 0


@pytest.mark.anyio
async def test_fallback_cover_letter_on_llm_failure(
    sample_job: JobDescription, sample_evidence_items: list[EvidenceNode]
) -> None:
    """Verifies deterministic rule-based fallback when LLM is offline."""
    provider = FailingCoverLetterProvider()
    generator = CoverLetterGenerator(provider=provider)

    cover_letter = await generator.generate_cover_letter(
        job=sample_job,
        candidate_name="Alex Mercer",
        candidate_email="alex.mercer@example.com",
        evidence_items=sample_evidence_items,
        profile_id="PRF-2026-0001",
        primary_project_name="Raft Consensus Engine",
    )

    assert isinstance(cover_letter, CoverLetterPayload)
    assert cover_letter.company_name == "Datadog"
    assert "Raft Consensus Engine" in cover_letter.body_paragraph
    assert "EVI-2026-0001" in cover_letter.evidence_ids_used
