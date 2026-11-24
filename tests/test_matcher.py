"""
test_matcher.py — CVents.AI
Unit and Integration Tests for EvidenceMatcher and GapDetector (Phase 3.2).
Verifies:
- Exact skill match -> DIRECT_MATCH with linked EvidenceNode IDs
- Transferable skill match -> PARTIAL_MATCH with related EvidenceNode IDs & explanation
- Missing skill -> GAP with empty evidence_ids (anti-hallucination enforced)
- Preferred missing skill -> PREFERRED_GAP with empty evidence_ids
- Mandatory coverage percentage & ATS keyword coverage percentage
- SQLite database persistence of MatchResult
- API endpoints POST /jobs/{job_id}/match and GET /jobs/{job_id}/match
"""

from datetime import datetime, timezone
from pathlib import Path
import tempfile
import uuid
import pytest
from sqlalchemy import text
from starlette.testclient import TestClient

from backend.api.app import create_app
from backend.api.routes.jobs import set_jd_analyzer
from backend.api.routes.vault import set_vault_store
from backend.core.config import Settings
from backend.database.connection import get_engine, init_db
from backend.ingestion.markdown_store import MarkdownProjectStore
from backend.intelligence.gap_detector import GapDetector
from backend.intelligence.jd_analyzer import (
    ExtractedRequirement,
    JDAnalysisPayload,
    JobDescriptionAnalyzer,
)
from backend.intelligence.matcher import EvidenceMatcher
from backend.llm.base import LLMProvider
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.jobs import (
    JobAnalysisStatus,
    JobDescription,
    JobRequirement,
    MatchType,
    RequirementType,
    RetrievalMethod,
)


@pytest.fixture
def sample_evidence_nodes() -> list[EvidenceNode]:
    """Candidate evidence from local project files."""
    now = datetime.now(timezone.utc)
    return [
        EvidenceNode(
            id="EVI-2026-0001",
            source_doc_id="SRC-2026-0001",
            page_number=None,
            raw_excerpt="Architected microservices with Go and Docker",
            claim_type=ClaimType.TOOL,
            confidence_score=1.0,
            verification_status=VerificationStatus.USER_CONFIRMED,
            created_at=now,
        ),
        EvidenceNode(
            id="EVI-2026-0002",
            source_doc_id="SRC-2026-0001",
            page_number=None,
            raw_excerpt="Built REST APIs using FastAPI and PostgreSQL",
            claim_type=ClaimType.TOOL,
            confidence_score=1.0,
            verification_status=VerificationStatus.USER_CONFIRMED,
            created_at=now,
        ),
        EvidenceNode(
            id="EVI-2026-0003",
            source_doc_id="SRC-2026-0002",
            page_number=None,
            raw_excerpt="Implemented Raft consensus algorithm for replication",
            claim_type=ClaimType.TOOL,
            confidence_score=1.0,
            verification_status=VerificationStatus.USER_CONFIRMED,
            created_at=now,
        ),
    ]


@pytest.fixture
def sample_job_description() -> JobDescription:
    """Target job with direct match (Docker), transferable match (Flask), and gap (Rust)."""
    now = datetime.now(timezone.utc)
    return JobDescription(
        id="JOB-2026-0001",
        company_name="CloudCorp",
        role_title="Senior Platform Engineer",
        location="Remote",
        is_remote=True,
        raw_text="CloudCorp is hiring a Senior Platform Engineer for Docker, Flask, and Rust systems.",
        sha256_hash="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
        analysis_status=JobAnalysisStatus.COMPLETED,
        mandatory_requirements=[
            JobRequirement(
                id="REQ-2026-0001",
                raw_text="Production experience with Docker containers",
                normalized_text="production experience with docker containers",
                requirement_type=RequirementType.MANDATORY,
                category="tool",
                keywords=["Docker"],
            ),
            JobRequirement(
                id="REQ-2026-0002",
                raw_text="Proficiency in Python web development (Flask or similar)",
                normalized_text="proficiency in python web development flask or similar",
                requirement_type=RequirementType.MANDATORY,
                category="skill",
                keywords=["Flask"],
            ),
            JobRequirement(
                id="REQ-2026-0003",
                raw_text="Expertise in low-level Rust systems programming",
                normalized_text="expertise in lowlevel rust systems programming",
                requirement_type=RequirementType.MANDATORY,
                category="skill",
                keywords=["Rust"],
            ),
        ],
        preferred_requirements=[
            JobRequirement(
                id="REQ-2026-0004",
                raw_text="Familiarity with Swift iOS development",
                normalized_text="familiarity with swift ios development",
                requirement_type=RequirementType.PREFERRED,
                category="tool",
                keywords=["Swift"],
            ),
        ],
        extracted_ats_keywords=["Docker", "Flask", "Rust", "Swift", "Go"],
        imported_at=now,
        analysis_completed_at=now,
        injection_scan_passed=True,
    )


# ==============================================================================
# 1. Evidence Matcher Unit Tests
# ==============================================================================

def test_evidence_matching_classifications(
    sample_job_description: JobDescription,
    sample_evidence_nodes: list[EvidenceNode],
) -> None:
    """
    Verifies that:
    1. Docker -> DIRECT_MATCH (backed by EVI-2026-0001)
    2. Flask -> PARTIAL_MATCH (transferable from candidate's FastAPI in EVI-2026-0002)
    3. Rust -> GAP (empty evidence_ids)
    4. Kubernetes -> PREFERRED_GAP (empty evidence_ids)
    """
    matcher = EvidenceMatcher()
    report = matcher.match(
        job=sample_job_description,
        evidence_nodes=sample_evidence_nodes,
    )

    # 1. Direct match verification
    assert len(report.direct_matches) == 1
    d1 = report.direct_matches[0]
    assert d1.requirement_id == "REQ-2026-0001"
    assert d1.match_type == MatchType.DIRECT_MATCH
    assert "EVI-2026-0001" in d1.evidence_ids

    # 2. Partial match verification (Transferable: Flask <-> FastAPI)
    assert len(report.partial_matches) == 1
    p1 = report.partial_matches[0]
    assert p1.requirement_id == "REQ-2026-0002"
    assert p1.match_type == MatchType.PARTIAL_MATCH
    assert p1.matched_profile_entity == "FastAPI"
    assert "EVI-2026-0002" in p1.evidence_ids
    assert p1.gap_explanation is not None

    # 3. Mandatory Gap verification (Rust)
    assert len(report.mandatory_gaps) == 1
    g1 = report.mandatory_gaps[0]
    assert g1.requirement_id == "REQ-2026-0003"
    assert g1.match_type == MatchType.GAP
    assert len(g1.evidence_ids) == 0  # Strictly empty
    assert "not currently evidenced" in (g1.gap_explanation or "")

    # 4. Preferred Gap verification (Kubernetes)
    assert len(report.preferred_gaps) == 1
    pg1 = report.preferred_gaps[0]
    assert pg1.requirement_id == "REQ-2026-0004"
    assert pg1.match_type == MatchType.PREFERRED_GAP
    assert len(pg1.evidence_ids) == 0

    # Coverage metrics
    # 1 of 3 mandatory is direct -> 33.3%
    assert report.mandatory_coverage_pct == pytest.approx(33.3, 0.1)
    # 2 of 5 keywords present (Docker, Go) -> 40.0%
    assert report.keyword_coverage_pct == pytest.approx(40.0, 0.1)


def test_matcher_sqlite_persistence(
    sample_job_description: JobDescription,
    sample_evidence_nodes: list[EvidenceNode],
) -> None:
    """Verifies that MatchResult persists to SQLite match_results table."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        root = Path(tmp_dir)
        db_file = root / "test_match.db"
        engine = get_engine(db_file)
        init_db(engine)

        # First insert the required parent records (job_description and career_profile)
        with engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO career_profiles (
                        id, profile_revision, career_level, full_name, email,
                        created_at, last_modified_at
                    ) VALUES (
                        'PRF-2026-0001', 1, 'mid_career', 'Dev Candidate', 'dev@example.com',
                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                    )
                """)
            )

            conn.execute(
                text("""
                    INSERT INTO job_descriptions (
                        id, company_name, role_title, raw_text, sha256_hash,
                        analysis_status, imported_at, injection_scan_passed
                    ) VALUES (
                        :id, :company, :role, :raw_text, :hash, 'completed', CURRENT_TIMESTAMP, 1
                    )
                """),
                {
                    "id": sample_job_description.id,
                    "company": sample_job_description.company_name,
                    "role": sample_job_description.role_title,
                    "raw_text": sample_job_description.raw_text,
                    "hash": sample_job_description.sha256_hash,
                },
            )

        matcher = EvidenceMatcher(engine=engine)
        report = matcher.match(
            job=sample_job_description,
            evidence_nodes=sample_evidence_nodes,
        )

        # Query SQLite to verify persistence
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT id, mandatory_coverage_pct, direct_matches FROM match_results WHERE id = :id"),
                {"id": report.id},
            ).mappings().first()

            assert row is not None
            assert row["id"] == report.id
            assert float(row["mandatory_coverage_pct"]) == report.mandatory_coverage_pct

        engine.dispose()


# ==============================================================================
# 2. Matching API Integration Tests
# ==============================================================================

def test_api_match_job_endpoints(
    sample_job_description: JobDescription,
    sample_evidence_nodes: list[EvidenceNode],
) -> None:
    """Verifies POST /jobs/{job_id}/match and GET /jobs/{job_id}/match."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        root = Path(tmp_dir)
        db_file = root / f"test_api_match_{uuid.uuid4().hex[:8]}.db"
        engine = get_engine(db_file)
        init_db(engine)

        with engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO career_profiles (
                        id, profile_revision, career_level, full_name, email,
                        created_at, last_modified_at
                    ) VALUES (
                        'PRF-2026-0001', 1, 'mid_career', 'Dev Candidate', 'dev@example.com',
                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                    )
                """)
            )

            conn.execute(
                text("""
                    INSERT INTO job_descriptions (
                        id, company_name, role_title, raw_text, sha256_hash,
                        analysis_status, mandatory_skills, preferred_skills,
                        extracted_ats_keywords, education_requirements, imported_at, injection_scan_passed
                    ) VALUES (
                        :id, :company, :role, :raw_text, :hash, 'completed', '[]', '[]', '[]', '[]', CURRENT_TIMESTAMP, 1
                    )
                """),
                {
                    "id": sample_job_description.id,
                    "company": sample_job_description.company_name,
                    "role": sample_job_description.role_title,
                    "raw_text": sample_job_description.raw_text,
                    "hash": sample_job_description.sha256_hash,
                },
            )

            for req in sample_job_description.mandatory_requirements + sample_job_description.preferred_requirements:
                conn.execute(
                    text("""
                        INSERT INTO job_requirements (
                            id, job_id, raw_text, normalized_text, requirement_type, category, keywords
                        ) VALUES (
                            :id, :job_id, :raw_text, :normalized_text, :requirement_type, :category, '[]'
                        )
                    """),
                    {
                        "id": req.id,
                        "job_id": sample_job_description.id,
                        "raw_text": req.raw_text,
                        "normalized_text": req.normalized_text,
                        "requirement_type": req.requirement_type.value,
                        "category": req.category,
                    },
                )

        settings = Settings(
            db_path=db_file,
            session_token="test-match-token-1234",
            app_env="test",
            log_level="WARNING",
        )

        store = MarkdownProjectStore(engine=engine)
        for node in sample_evidence_nodes:
            store._evidence_nodes[node.id] = node
        set_vault_store(store)

        app = create_app(settings)
        client = TestClient(app)

        headers = {"X-Session-Token": settings.session_token}

        # 1. Trigger Match
        match_res = client.post(f"/jobs/{sample_job_description.id}/match", headers=headers)
        assert match_res.status_code == 200
        match_data = match_res.json()
        assert match_data["job_id"] == sample_job_description.id
        assert len(match_data["direct_matches"]) == 1

        # 2. Get Match
        get_res = client.get(f"/jobs/{sample_job_description.id}/match", headers=headers)
        assert get_res.status_code == 200
        get_data = get_res.json()
        assert get_data["id"] == match_data["id"]

        set_vault_store(None)
        engine.dispose()
