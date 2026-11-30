"""
test_api_endpoints.py
Unit tests verifying FastAPI endpoints for generation, showcase, and download artifacts.
"""

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from backend.main import app

def test_api_generation_flow():
    client = TestClient(app)

    # 1. Health check
    resp = client.get("/health")
    assert resp.status_code == 200, f"Health check failed: {resp.text}"
    health_data = resp.json()
    assert "status" in health_data

    # 2. Initial showcase-data
    resp = client.get("/generation/showcase-data")
    assert resp.status_code == 200, f"Showcase data failed: {resp.text}"
    showcase = resp.json()
    assert "resume" in showcase
    assert "sections" in showcase["resume"]

    # 3. Generate resume endpoint
    gen_req = {
        "job_id": "JOB-TEST-001",
        "role_title": "Senior Distributed Systems Engineer",
        "company_name": "CloudScale",
        "target_skills": ["Go", "Raft", "Kafka", "PostgreSQL", "Docker"],
        "target_pages": 1,
        "generate_cover_letter": True,
        "jd_text": "Role: Senior Distributed Systems Engineer\nCompany: CloudScale\nRequired: Go, Raft, Kafka, PostgreSQL, Docker.",
    }
    resp = client.post("/generation/generate-resume", json=gen_req)
    assert resp.status_code == 200, f"Generate resume failed: {resp.text}"
    gen_data = resp.json()
    assert gen_data["pdf_path"] is not None
    assert gen_data["docx_path"] is not None
    assert gen_data["delivery_report_path"] is not None
    assert gen_data["cover_letter_pdf_path"] is not None

    # 4. Latest resume endpoint
    resp = client.get("/generation/latest-resume")
    assert resp.status_code == 200
    latest = resp.json()
    assert latest is not None
    assert latest["job_id"] == "JOB-TEST-001"

    # 5. Live showcase-data reflects latest generation
    resp = client.get("/generation/showcase-data")
    assert resp.status_code == 200
    updated_showcase = resp.json()
    assert "resume" in updated_showcase
    assert len(updated_showcase["resume"]["sections"]) > 0

    # 6. Download artifact endpoint
    pdf_path = gen_data["pdf_path"]
    resp = client.get("/generation/download-artifact", params={"path": pdf_path})
    assert resp.status_code == 200, f"Download PDF failed: {resp.text}"
    assert len(resp.content) > 1000
    assert resp.headers.get("content-type") == "application/pdf"

    # Download DOCX artifact
    docx_path = gen_data["docx_path"]
    resp = client.get("/generation/download-artifact", params={"path": docx_path})
    assert resp.status_code == 200
    assert len(resp.content) > 1000

    # Download Report artifact
    report_path = gen_data["delivery_report_path"]
    resp = client.get("/generation/download-artifact", params={"path": report_path})
    assert resp.status_code == 200
    assert len(resp.content) > 100

    print("ALL API ENDPOINTS VERIFIED SUCCESSFULLY!")


def test_api_factory_flow():
    import shutil
    import tempfile
    from backend.api.routes.factory import set_factory_orchestrator
    from backend.factory import (
        Agent1Ingestor,
        Agent2Retriever,
        Agent3DocxBuilder,
        Agent4AtsReviewer,
        FactoryOrchestrator,
    )
    from backend.generation.jd_parser import JDParser
    from backend.ingestion.markdown_store import MarkdownProjectStore

    class _OfflineJDParser(JDParser):
        async def parse(self, jd_text: str):
            return self._regex_fallback(jd_text)

    tmp_dir = Path(tempfile.mkdtemp(prefix="cvents_p4_api_"))
    try:
        orch = FactoryOrchestrator(
            agent1=Agent1Ingestor(jd_parser=_OfflineJDParser()),
            agent2=Agent2Retriever(store=MarkdownProjectStore()),
            agent3=Agent3DocxBuilder(),
            agent4=Agent4AtsReviewer(),
            output_dir=tmp_dir,
            db_path=tmp_dir / "api_factory.db",
            target_pages=2,
        )
        set_factory_orchestrator(orch)
        client = TestClient(app)

        # 1. Invalid empty JD -> 400
        r_bad = client.post("/api/factory/ingest", json={"jd_text": "too short"})
        assert r_bad.status_code == 400, r_bad.text
        assert r_bad.json()["detail"]["error_code"] == "JD_INVALID_INPUT"

        # 2. Unknown session -> 404
        r_404 = client.get("/api/factory/does-not-exist")
        assert r_404.status_code == 404, r_404.text
        assert r_404.json()["detail"]["error_code"] == "SESSION_NOT_FOUND"

        # 3. Vague JD -> AWAITING_JD_CLARIFICATION
        vague_jd = (
            "We need an engineer experienced in Python, PyTorch, Kubernetes, and Terraform "
            "to build and scale backend ML infrastructure."
        )
        r_ingest = client.post("/api/factory/ingest", json={"jd_text": vague_jd})
        assert r_ingest.status_code == 200, r_ingest.text
        d1 = r_ingest.json()
        sid = d1["session_id"]
        assert d1["state"] == "AWAITING_JD_CLARIFICATION"
        assert len(d1["clarification_questions"]) >= 1

        # 4. Clarify JD -> Agent-2 -> Agent-3 -> Agent-4 (< 90% -> AWAITING_ATS_FEEDBACK)
        r_clarify = client.post(
            f"/api/factory/{sid}/clarify",
            json={"answers": {"role_title": "ML Platform Engineer", "company_name": "Datadog"}},
        )
        assert r_clarify.status_code == 200, r_clarify.text
        d2 = r_clarify.json()
        assert d2["state"] == "AWAITING_ATS_FEEDBACK"
        assert d2["ats_score"] < 90.0
        assert d2["docx_path"] is not None

        # 5. ATS feedback loop back to Agent-3 -> COMPLETED
        r_fb = client.post(
            f"/api/factory/{sid}/ats-feedback",
            json={
                "approved_skills": ["Kubernetes", "Terraform"],
                "notes": {
                    "Kubernetes": "Deployed ML inference services on Kubernetes with Terraform IaC."
                },
                "pass_as_is": False,
            },
        )
        assert r_fb.status_code == 200, r_fb.text
        d3 = r_fb.json()
        assert d3["state"] == "COMPLETED"
        assert d3["ats_score"] >= 90.0
        assert d3["loop_count"] == 1
        assert Path(d3["docx_path"]).exists()

        # 6. GET session status
        r_get = client.get(f"/api/factory/{sid}")
        assert r_get.status_code == 200, r_get.text
        assert r_get.json()["state"] == "COMPLETED"

        # 7. Invalid state transition on completed session -> 409
        r_409 = client.post(
            f"/api/factory/{sid}/clarify",
            json={"answers": {"role_title": "Other"}},
        )
        assert r_409.status_code == 409, r_409.text
        assert r_409.json()["detail"]["error_code"] == "INVALID_STATE_TRANSITION"

        print("ALL /api/factory ENDPOINTS VERIFIED SUCCESSFULLY!")
    finally:
        set_factory_orchestrator(None)
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    test_api_factory_flow()
    test_api_generation_flow()
