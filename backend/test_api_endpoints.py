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

if __name__ == "__main__":
    test_api_generation_flow()
