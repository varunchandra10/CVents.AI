"""
test_generation_route.py — CVents.AI
Tests for showcase-data and export routes.
"""

from pathlib import Path
from typing import Generator
import uuid
import pytest
from starlette.testclient import TestClient

from backend.api.app import create_app
from backend.core.config import Settings
from backend.database.connection import get_engine, init_db


@pytest.fixture
def test_settings() -> Generator[Settings, None, None]:
    db_file = Path(__file__).resolve().parent / f"_test_gen_{uuid.uuid4().hex[:8]}.db"
    settings = Settings(
        db_path=db_file,
        session_token="test-session-secret-key-1234567890",
        app_env="test",
        log_level="WARNING",
    )
    engine = get_engine(db_file)
    init_db(engine)
    engine.dispose()

    yield settings

    for f in [db_file, db_file.with_name(db_file.name + "-wal"), db_file.with_name(db_file.name + "-shm")]:
        if f.exists():
            try:
                f.unlink()
            except OSError:
                pass


@pytest.fixture
def client(test_settings: Settings) -> TestClient:
    app = create_app(test_settings)
    return TestClient(app)


def test_get_showcase_data(client: TestClient) -> None:
    token = "test-session-secret-key-1234567890"
    resp = client.get("/generation/showcase-data", headers={"X-Session-Token": token})
    assert resp.status_code == 200
    data = resp.json()
    assert "resume" in data
    assert "cover_letter" in data
    assert "evidence_map" in data
    assert "EVD-2026-0001" in data["evidence_map"]
    assert data["anti_ai_linter"]["banned_tropes_found"] == 0
    assert data["nli_entailment"]["average_confidence"] > 0.90
