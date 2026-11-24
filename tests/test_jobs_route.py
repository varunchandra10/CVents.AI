"""
test_jobs_route.py — CVents.AI
Integration Tests for /jobs FastAPI Endpoints.
Verifies:
- POST /jobs/analyze
- GET /jobs (list summaries)
- GET /jobs/{job_id} (get full details)
- Authentication gate (401 without session token)
- 404 for missing job ID
"""

from pathlib import Path
import tempfile
import uuid
import pytest
from starlette.testclient import TestClient

from backend.api.app import create_app
from backend.api.routes.jobs import set_jd_analyzer
from backend.core.config import Settings
from backend.database.connection import get_engine, init_db
from backend.intelligence.jd_analyzer import (
    ExtractedRequirement,
    JDAnalysisPayload,
    JobDescriptionAnalyzer,
)
from backend.llm.base import LLMProvider
from backend.schemas.jobs import RequirementType


class MockJDLLMProvider(LLMProvider):
    def __init__(self) -> None:
        self.payload = JDAnalysisPayload(
            company_name="Stripe",
            role_title="Backend Staff Engineer",
            domain="Fintech",
            seniority_level="Staff",
            location="Seattle, WA",
            is_remote=True,
            experience_years_required=7.0,
            education_requirements=["BS/MS in CS"],
            ats_keywords=["Python", "PostgreSQL", "Kafka", "Distributed Systems"],
            requirements=[
                ExtractedRequirement(
                    raw_text="7+ years of building large-scale distributed payment systems",
                    requirement_type=RequirementType.MANDATORY,
                    category="experience",
                    keywords=["Distributed Systems"],
                    years_required=7.0,
                ),
                ExtractedRequirement(
                    raw_text="Deep expertise in Python and relational databases",
                    requirement_type=RequirementType.MANDATORY,
                    category="skill",
                    keywords=["Python", "PostgreSQL"],
                    years_required=None,
                ),
            ],
        )

    async def generate_text(self, prompt: str, **kwargs) -> str:
        return ""

    async def generate_structured(self, prompt: str, schema: Any, **kwargs) -> Any:
        return self.payload

    async def embed(self, texts: list[str], **kwargs) -> list[list[float]]:
        return [[0.1] * 768 for _ in texts]


@pytest.fixture
def jobs_test_env():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        root = Path(tmp_dir)
        db_file = root / f"test_api_jobs_{uuid.uuid4().hex[:8]}.db"
        engine = get_engine(db_file)
        init_db(engine)

        settings = Settings(
            db_path=db_file,
            session_token="test-jobs-secret-token",
            app_env="test",
            log_level="WARNING",
        )

        analyzer = JobDescriptionAnalyzer(provider=MockJDLLMProvider(), engine=engine)
        set_jd_analyzer(analyzer)

        app = create_app(settings)
        client = TestClient(app)

        yield client, settings, analyzer

        set_jd_analyzer(None)
        engine.dispose()


def test_jobs_auth_required(jobs_test_env) -> None:
    """Verifies that accessing /jobs without session token returns 401."""
    client, _, _ = jobs_test_env
    res = client.get("/jobs")
    assert res.status_code == 401


def test_post_analyze_job(jobs_test_env) -> None:
    """Verifies POST /jobs/analyze parses JD and returns JobDescription."""
    client, settings, _ = jobs_test_env
    headers = {"X-Session-Token": settings.session_token}

    payload = {
        "raw_text": """
        Stripe is hiring a Backend Staff Engineer to scale global payment infrastructure.
        Requires 7+ years building large-scale distributed systems with Python and PostgreSQL.
        Location: Seattle, WA (Remote friendly).
        """,
        "company_name": "Stripe",
        "role_title": "Backend Staff Engineer",
    }

    res = client.post("/jobs/analyze", json=payload, headers=headers)
    assert res.status_code == 200

    job_data = res.json()
    assert job_data["company_name"] == "Stripe"
    assert job_data["role_title"] == "Backend Staff Engineer"
    assert len(job_data["mandatory_requirements"]) == 2
    assert "Python" in job_data["extracted_ats_keywords"]

    # Verify listing /jobs
    list_res = client.get("/jobs", headers=headers)
    assert list_res.status_code == 200
    jobs_list = list_res.json()
    assert len(jobs_list) == 1
    assert jobs_list[0]["company_name"] == "Stripe"
    assert jobs_list[0]["mandatory_count"] == 2

    # Verify get specific job
    job_id = job_data["id"]
    detail_res = client.get(f"/jobs/{job_id}", headers=headers)
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["id"] == job_id
    assert len(detail["requirements"]) == 2


def test_get_nonexistent_job_returns_404(jobs_test_env) -> None:
    """Verifies GET /jobs/{job_id} with invalid ID returns 404."""
    client, settings, _ = jobs_test_env
    headers = {"X-Session-Token": settings.session_token}

    res = client.get("/jobs/JOB-9999-9999", headers=headers)
    assert res.status_code == 404
