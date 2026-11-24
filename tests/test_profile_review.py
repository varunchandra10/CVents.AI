"""
test_profile_review.py — CVents.AI
Integration Tests for HITL Checkpoint 1: Profile & Evidence Review Endpoints.
Verifies Acceptance Gate 2.7:
- GET /profile/review/pending returns all items with NEEDS_REVIEW status
- POST /profile/review/{evidence_id}/confirm sets status to USER_CONFIRMED
- POST /profile/review/{evidence_id}/reject sets status to REJECTED
- Audit logging writes action and timestamp to agent_telemetry_logs without logging raw text
- Persistence verified directly against SQLite
- 404 on invalid evidence ID
- 401 without session token
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import uuid
import pytest
from sqlalchemy import text
from starlette.testclient import TestClient

from backend.api.app import create_app
from backend.core.config import Settings
from backend.database.connection import get_engine, init_db


@pytest.fixture
def review_test_env():
    """Initializes test database with seed evidence nodes and sets up TestClient."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        root = Path(tmp_dir)
        db_file = root / f"test_review_{uuid.uuid4().hex[:8]}.db"
        engine = get_engine(db_file)
        init_db(engine)

        now_iso = datetime.now(timezone.utc).isoformat()

        # Seed source documents and evidence nodes with NEEDS_REVIEW, VERIFIED, etc.
        with engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO source_documents (
                        id, file_name, file_path, file_type, file_size_bytes,
                        sha256_hash, ingestion_status, ingested_at
                    ) VALUES (
                        'SRC-2026-0001', 'resume.pdf', '/vault/resume.pdf', 'pdf', 1024,
                        'abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890',
                        'completed', :now
                    )
                """),
                {"now": now_iso},
            )

            conn.execute(
                text("""
                    INSERT INTO evidence_nodes (
                        id, source_doc_id, page_number, raw_excerpt,
                        claim_type, confidence_score, verification_status, created_at
                    ) VALUES 
                    (
                        'EVI-2026-0001', 'SRC-2026-0001', 1, 'Claimed 1M req/s throughput on single node',
                        'metric', 0.65, 'NEEDS_REVIEW', :now
                    ),
                    (
                        'EVI-2026-0002', 'SRC-2026-0001', 2, 'Graduated in 2024 vs 2025 discrepancy',
                        'date', 0.50, 'NEEDS_REVIEW', :now
                    ),
                    (
                        'EVI-2026-0003', 'SRC-2026-0001', 1, 'Proficient in Python',
                        'tool', 0.95, 'VERIFIED', :now
                    )
                """),
                {"now": now_iso},
            )

        settings = Settings(
            db_path=db_file,
            session_token="test-review-secret-token",
            app_env="test",
            log_level="WARNING",
        )

        app = create_app(settings)
        client = TestClient(app)

        yield client, settings, engine

        engine.dispose()


# ==============================================================================
# 1. Authentication & Pending Reviews Tests
# ==============================================================================

def test_review_auth_required(review_test_env) -> None:
    """Verifies that review endpoints reject unauthenticated requests."""
    client, _, _ = review_test_env
    res = client.get("/profile/review/pending")
    assert res.status_code == 401


def test_get_pending_review_items(review_test_env) -> None:
    """Verifies GET /profile/review/pending returns only items needing human review."""
    client, settings, _ = review_test_env
    headers = {"X-Session-Token": settings.session_token}

    res = client.get("/profile/review/pending", headers=headers)
    assert res.status_code == 200

    items = res.json()
    # 2 items have NEEDS_REVIEW, 1 has VERIFIED
    assert len(items) == 2
    ids = [it["id"] for it in items]
    assert "EVI-2026-0001" in ids
    assert "EVI-2026-0002" in ids
    assert "EVI-2026-0003" not in ids

    # Excerpt and file metadata returned
    item1 = next(it for it in items if it["id"] == "EVI-2026-0001")
    assert "Claimed 1M req/s" in item1["raw_excerpt"]
    assert item1["file_name"] == "resume.pdf"
    assert item1["verification_status"] == "NEEDS_REVIEW"


# ==============================================================================
# 2. Confirm & Reject Actions with Audit Telemetry
# ==============================================================================

def test_confirm_evidence_item(review_test_env) -> None:
    """
    Verifies confirming an item updates its status to USER_CONFIRMED,
    persists in SQLite, and writes a zero-leak telemetry audit log.
    """
    client, settings, engine = review_test_env
    headers = {"X-Session-Token": settings.session_token}

    res = client.post("/profile/review/EVI-2026-0001/confirm", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["evidence_id"] == "EVI-2026-0001"
    assert data["action"] == "USER_CONFIRMED"
    assert data["verification_status"] == "USER_CONFIRMED"

    # 1. Verify SQLite status persistence
    with engine.connect() as conn:
        status_val = conn.execute(
            text("SELECT verification_status FROM evidence_nodes WHERE id = 'EVI-2026-0001'")
        ).scalar()
        assert status_val == "USER_CONFIRMED"

        reviewed_at = conn.execute(
            text("SELECT reviewed_at FROM evidence_nodes WHERE id = 'EVI-2026-0001'")
        ).scalar()
        assert reviewed_at is not None

        # 2. Verify agent_telemetry_logs audit record
        telemetry = conn.execute(
            text("SELECT metadata_json FROM agent_telemetry_logs WHERE event_type = 'USER_AUDIT_ACTION'")
        ).mappings().all()

        assert len(telemetry) >= 1
        meta = json.loads(telemetry[-1]["metadata_json"])
        assert meta["action"] == "USER_CONFIRMED"
        assert meta["evidence_id"] == "EVI-2026-0001"
        assert "timestamp" in meta

        # Zero-leak assertion: raw excerpt must NOT be in telemetry metadata
        assert "Claimed 1M req/s" not in telemetry[-1]["metadata_json"]


def test_reject_evidence_item(review_test_env) -> None:
    """
    Verifies rejecting an item updates its status to REJECTED,
    persists in SQLite, and writes a zero-leak telemetry audit log.
    """
    client, settings, engine = review_test_env
    headers = {"X-Session-Token": settings.session_token}

    res = client.post("/profile/review/EVI-2026-0002/reject", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["evidence_id"] == "EVI-2026-0002"
    assert data["action"] == "REJECTED"
    assert data["verification_status"] == "REJECTED"

    # Verify SQLite persistence
    with engine.connect() as conn:
        status_val = conn.execute(
            text("SELECT verification_status FROM evidence_nodes WHERE id = 'EVI-2026-0002'")
        ).scalar()
        assert status_val == "REJECTED"

        # Verify telemetry
        telemetry = conn.execute(
            text("SELECT metadata_json FROM agent_telemetry_logs WHERE event_type = 'USER_AUDIT_ACTION'")
        ).mappings().all()

        meta = json.loads(telemetry[-1]["metadata_json"])
        assert meta["action"] == "REJECTED"
        assert meta["evidence_id"] == "EVI-2026-0002"
        # Zero-leak assertion
        assert "discrepancy" not in telemetry[-1]["metadata_json"]


def test_confirm_nonexistent_evidence_returns_404(review_test_env) -> None:
    """Verifies that confirming or rejecting a missing evidence ID returns 404."""
    client, settings, _ = review_test_env
    headers = {"X-Session-Token": settings.session_token}

    res = client.post("/profile/review/EVI-9999-9999/confirm", headers=headers)
    assert res.status_code == 404

    res2 = client.post("/profile/review/EVI-9999-9999/reject", headers=headers)
    assert res2.status_code == 404


def test_items_remain_needs_review_without_explicit_action(review_test_env) -> None:
    """
    Verifies Acceptance Gate rule:
    Uncertain facts do NOT auto-confirm on timeout — they remain NEEDS_REVIEW until explicit user action.
    """
    client, settings, engine = review_test_env
    headers = {"X-Session-Token": settings.session_token}

    # Query pending multiple times; status does not change
    res1 = client.get("/profile/review/pending", headers=headers)
    res2 = client.get("/profile/review/pending", headers=headers)
    assert len(res1.json()) == 2
    assert len(res2.json()) == 2

    with engine.connect() as conn:
        count = conn.execute(
            text("SELECT count(*) FROM evidence_nodes WHERE verification_status = 'NEEDS_REVIEW'")
        ).scalar()
        assert count == 2
