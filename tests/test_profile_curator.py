"""
test_profile_curator.py — CVents.AI
Unit and Contract Tests for Profile Curator, Skill Normalizer, and Conflict Detector.
Verifies Acceptance Gate 2.6:
- Two documents claiming 'Python' and 'Python 3.9' -> merged into one profile_skill with both EvidenceNode IDs linked.
- Two documents claiming graduation year 2024 and 2025 -> both flagged NEEDS_REVIEW and appear in the Human Review screen.
- Canonical dictionary normalization maps version variations (e.g. 'TensorFlow 2' -> 'TensorFlow').
- Evidence linking maintains strict traceability (no verified skill without supporting evidence_ids).
"""

from datetime import datetime, timezone
import pytest

from backend.profile.curator import ProfileCurator
from backend.profile.normalizer import SkillNormalizer
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.profile import SkillCategory


@pytest.fixture
def curator() -> ProfileCurator:
    return ProfileCurator()


@pytest.fixture
def normalizer() -> SkillNormalizer:
    return SkillNormalizer()


# ==============================================================================
# 1. Acceptance Gate 2.6: Skill Deduplication & Evidence Linking
# ==============================================================================

def test_skills_deduplication_and_evidence_merging(curator: ProfileCurator) -> None:
    """
    Acceptance Gate 2.6:
    Two documents claiming 'Python' and 'Python 3.9' -> merged into one profile_skill
    with both EvidenceNode IDs linked.
    """
    # Evidence from Document 1
    node_doc1 = EvidenceNode(
        id="EVI-2026-0001",
        source_doc_id="SRC-2026-0001",
        page_number=1,
        raw_excerpt="Python",
        claim_type=ClaimType.TOOL,
        confidence_score=0.95,
        verification_status=VerificationStatus.VERIFIED,
        created_at=datetime.now(timezone.utc),
    )

    # Evidence from Document 2
    node_doc2 = EvidenceNode(
        id="EVI-2026-0002",
        source_doc_id="SRC-2026-0002",
        page_number=2,
        raw_excerpt="Python 3.9",
        claim_type=ClaimType.TOOL,
        confidence_score=0.92,
        verification_status=VerificationStatus.VERIFIED,
        created_at=datetime.now(timezone.utc),
    )

    report = curator.curate([node_doc1, node_doc2])

    assert len(report.skills_curated) == 1
    curated_python = report.skills_curated[0]

    # Acceptance criteria verification:
    assert curated_python.canonical_name == "Python"
    assert curated_python.display_name == "Python"
    assert curated_python.category == SkillCategory.PROGRAMMING_LANGUAGE

    # Both EvidenceNode IDs MUST be linked
    assert len(curated_python.evidence_ids) == 2
    assert "EVI-2026-0001" in curated_python.evidence_ids
    assert "EVI-2026-0002" in curated_python.evidence_ids

    assert report.skills_merged_count == 1
    assert curated_python.verification_status == VerificationStatus.VERIFIED


# ==============================================================================
# 2. Acceptance Gate 2.6: Date Conflict Detection
# ==============================================================================

def test_graduation_year_conflict_flags_needs_review(curator: ProfileCurator) -> None:
    """
    Acceptance Gate 2.6:
    Two documents claiming graduation year 2024 and 2025 -> both flagged NEEDS_REVIEW
    and appear in the Human Review screen.
    """
    # Resume claims graduation in 2024
    node_doc1 = EvidenceNode(
        id="EVI-2026-0010",
        source_doc_id="SRC-2026-0001",
        page_number=1,
        raw_excerpt="Graduated with B.S. in Computer Science in May 2024",
        claim_type=ClaimType.DEGREE,
        confidence_score=0.95,
        verification_status=VerificationStatus.VERIFIED,
        created_at=datetime.now(timezone.utc),
    )

    # Transcript / Certificate claims graduation in 2025
    node_doc2 = EvidenceNode(
        id="EVI-2026-0020",
        source_doc_id="SRC-2026-0002",
        page_number=1,
        raw_excerpt="Degree of Bachelor of Science conferred in June 2025",
        claim_type=ClaimType.DEGREE,
        confidence_score=0.95,
        verification_status=VerificationStatus.VERIFIED,
        created_at=datetime.now(timezone.utc),
    )

    report = curator.curate([node_doc1, node_doc2])

    # Acceptance criteria verification:
    assert len(report.conflicts_detected) == 1
    conflict = report.conflicts_detected[0]

    assert conflict.entity_type == "education"
    assert "EVI-2026-0010" in conflict.conflicting_evidence_ids
    assert "EVI-2026-0020" in conflict.conflicting_evidence_ids
    assert "2024" in conflict.claimed_values
    assert "2025" in conflict.claimed_values
    assert conflict.resolution_required is True

    # Both nodes must now be flagged NEEDS_REVIEW
    assert node_doc1.verification_status == VerificationStatus.NEEDS_REVIEW
    assert node_doc2.verification_status == VerificationStatus.NEEDS_REVIEW
    assert report.needs_review_count >= 2


# ==============================================================================
# 3. Canonical Skill Normalization Tests
# ==============================================================================

@pytest.mark.parametrize(
    "raw_input,expected_canonical,expected_category",
    [
        ("tensorflow 2", "TensorFlow", SkillCategory.MACHINE_LEARNING),
        ("TensorFlow 2.x", "TensorFlow", SkillCategory.MACHINE_LEARNING),
        ("tf", "TensorFlow", SkillCategory.MACHINE_LEARNING),
        ("pytorch", "PyTorch", SkillCategory.MACHINE_LEARNING),
        ("k8s", "Kubernetes", SkillCategory.CLOUD_DEVOPS),
        ("react.js", "React", SkillCategory.FRAMEWORK_LIBRARY),
        ("postgres", "PostgreSQL", SkillCategory.DATABASE),
        ("node", "Node.js", SkillCategory.FRAMEWORK_LIBRARY),
        ("CustomTool v4.2", "Customtool", SkillCategory.TOOLS_PLATFORMS),
    ],
)
def test_skill_normalizer_mappings(
    normalizer: SkillNormalizer,
    raw_input: str,
    expected_canonical: str,
    expected_category: SkillCategory,
) -> None:
    """Verifies that diverse raw aliases map to correct canonical entities and categories."""
    canonical, display, category = normalizer.normalize(raw_input)
    assert canonical == expected_canonical
    assert category == expected_category
