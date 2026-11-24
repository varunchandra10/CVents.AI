"""
test_gap_guard.py — CVents.AI
Unit and Integration Tests for Anti-Hallucination Gap Guardrail (Phase 3.3).
Verifies Acceptance Gate Phase 3:
- A JD requiring "Rust" when projects only show "Python/Go" correctly marks Rust as a GAP.
- A JD requiring "Docker" when a project explicitly notes Docker containerization returns a DIRECT_MATCH linking the exact project file and line excerpt.
- All match results are serializable to MatchResult Pydantic models.
- Attempting to claim a GAP skill affirmatively raises GuardrailError.
- Truthful adjacent framing suggestions are generated without fabricating qualifications.
"""

from datetime import datetime, timezone
from pathlib import Path
import pytest

from backend.core.exceptions import GuardrailError
from backend.intelligence.gap_guard import GapGuard
from backend.intelligence.matcher import EvidenceMatcher
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.jobs import (
    JobAnalysisStatus,
    JobDescription,
    JobRequirement,
    MatchResult,
    MatchType,
    RequirementType,
)


@pytest.fixture
def python_go_candidate_evidence() -> list[EvidenceNode]:
    """Candidate profile with verified Python, Go, and Docker evidence from projects."""
    now = datetime.now(timezone.utc)
    return [
        EvidenceNode(
            id="EVI-2026-0001",
            source_doc_id="SRC-2026-0001",
            page_number=None,
            raw_excerpt="Architected containerized services using Docker and Go",
            claim_type=ClaimType.TOOL,
            confidence_score=1.0,
            verification_status=VerificationStatus.USER_CONFIRMED,
            created_at=now,
        ),
        EvidenceNode(
            id="EVI-2026-0002",
            source_doc_id="SRC-2026-0002",
            page_number=None,
            raw_excerpt="Developed high-throughput data processing engine in Python",
            claim_type=ClaimType.TOOL,
            confidence_score=1.0,
            verification_status=VerificationStatus.USER_CONFIRMED,
            created_at=now,
        ),
    ]


@pytest.fixture
def target_jd_with_rust_and_docker() -> JobDescription:
    """Target job requiring Docker (direct match) and Rust (mandatory gap)."""
    now = datetime.now(timezone.utc)
    return JobDescription(
        id="JOB-2026-0099",
        company_name="Anthropic",
        role_title="Systems Engineer",
        location="San Francisco, CA",
        is_remote=True,
        raw_text="Anthropic is seeking a Systems Engineer with deep expertise in Rust and Docker.",
        sha256_hash="abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
        analysis_status=JobAnalysisStatus.COMPLETED,
        mandatory_requirements=[
            JobRequirement(
                id="REQ-2026-0001",
                raw_text="Expertise in Docker containerization",
                normalized_text="expertise in docker containerization",
                requirement_type=RequirementType.MANDATORY,
                category="tool",
                keywords=["Docker"],
            ),
            JobRequirement(
                id="REQ-2026-0002",
                raw_text="5+ years of production experience in Rust",
                normalized_text="5 years of production experience in rust",
                requirement_type=RequirementType.MANDATORY,
                category="skill",
                keywords=["Rust"],
                years_required=5.0,
            ),
        ],
        preferred_requirements=[
            JobRequirement(
                id="REQ-2026-0003",
                raw_text="Experience with Kubernetes",
                normalized_text="experience with kubernetes",
                requirement_type=RequirementType.PREFERRED,
                category="tool",
                keywords=["Kubernetes"],
            ),
        ],
        extracted_ats_keywords=["Rust", "Docker", "Kubernetes"],
        imported_at=now,
        analysis_completed_at=now,
        injection_scan_passed=True,
    )


# ==============================================================================
# Acceptance Gate Phase 3 Verifications
# ==============================================================================

def test_acceptance_gate_rust_gap_docker_direct_match(
    target_jd_with_rust_and_docker: JobDescription,
    python_go_candidate_evidence: list[EvidenceNode],
) -> None:
    """
    Acceptance Gate Phase 3:
    1. A JD requiring "Rust" when projects only show "Python/Go" correctly marks Rust as a GAP.
    2. A JD requiring "Docker" when a project explicitly notes Docker containerization returns
       a DIRECT_MATCH linking the exact project file and line excerpt.
    3. All match results are serializable to MatchResult Pydantic models.
    """
    matcher = EvidenceMatcher()
    match_result = matcher.match(
        job=target_jd_with_rust_and_docker,
        evidence_nodes=python_go_candidate_evidence,
    )

    # 1. Rust is marked as GAP with empty evidence_ids
    rust_gap = next((g for g in match_result.mandatory_gaps if "Rust" in g.requirement_text), None)
    assert rust_gap is not None
    assert rust_gap.match_type == MatchType.GAP
    assert len(rust_gap.evidence_ids) == 0

    # 2. Docker is marked as DIRECT_MATCH linking EVI-2026-0001
    docker_match = next((d for d in match_result.direct_matches if "Docker" in d.requirement_text), None)
    assert docker_match is not None
    assert docker_match.match_type == MatchType.DIRECT_MATCH
    assert "EVI-2026-0001" in docker_match.evidence_ids

    # 3. MatchResult is serializable to JSON and rebuildable Pydantic model
    serialized_json = match_result.model_dump_json()
    assert isinstance(serialized_json, str)
    assert "JOB-2026-0099" in serialized_json

    reconstituted = MatchResult.model_validate_json(serialized_json)
    assert reconstituted.id == match_result.id
    assert len(reconstituted.direct_matches) == 1
    assert len(reconstituted.mandatory_gaps) == 1


# ==============================================================================
# Anti-Hallucination Guardrail Execution Tests
# ==============================================================================

def test_gap_guard_blocks_hallucinated_claim(
    target_jd_with_rust_and_docker: JobDescription,
    python_go_candidate_evidence: list[EvidenceNode],
) -> None:
    """
    Verifies that generated text claiming unevidenced gap skills (Rust)
    is caught and rejected with GuardrailError.
    """
    matcher = EvidenceMatcher()
    match_result = matcher.match(
        job=target_jd_with_rust_and_docker,
        evidence_nodes=python_go_candidate_evidence,
    )

    guard = GapGuard()

    # Hallucinated resume bullet claiming Rust proficiency
    fake_generated_resume = """
    Summary:
    Accomplished software engineer with deep expertise in Docker and Python.
    
    Technical Achievements:
    - Architected high-performance microservices using Rust with sub-millisecond latency.
    """

    with pytest.raises(GuardrailError, match="Generated text contains hallucinated claims"):
        guard.validate_generation_claims(fake_generated_resume, match_result)


def test_gap_guard_passes_truthful_generation_with_framing(
    target_jd_with_rust_and_docker: JobDescription,
    python_go_candidate_evidence: list[EvidenceNode],
) -> None:
    """
    Verifies that generated text adhering strictly to evidenced facts passes validation
    and produces honest adjacent framing suggestions.
    """
    matcher = EvidenceMatcher()
    match_result = matcher.match(
        job=target_jd_with_rust_and_docker,
        evidence_nodes=python_go_candidate_evidence,
    )

    guard = GapGuard()

    truthful_resume = """
    Technical Achievements:
    - Architected containerized services using Docker and Go supporting 50k req/s.
    - Developed high-throughput data processing engine in Python reducing latency by 40%.
    """

    report = guard.validate_generation_claims(truthful_resume, match_result)
    assert report.is_valid is True
    assert len(report.hallucinated_skills_detected) == 0

    # Verify framing suggestions for Rust
    rust_suggestion = next((s for s in report.framing_suggestions if "Rust" in s.gap_skill), None)
    assert rust_suggestion is not None
    assert "transferable" in rust_suggestion.suggested_framing or "adjacent" in rust_suggestion.suggested_framing.lower()
