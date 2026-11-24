"""
test_terminal.py — CVents.AI
Unit and integration tests for local terminal execution and endpoint security.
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
    """Provides isolated test settings with local test DB and session token."""
    db_file = Path(__file__).resolve().parent / f"_test_terminal_{uuid.uuid4().hex[:8]}.db"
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


def test_terminal_exec_echo(client: TestClient) -> None:
    """Tests executing a simple echo command through the terminal endpoint."""
    token = "test-session-secret-key-1234567890"
    cmd = "python -c \"print('HELLO_TERMINAL_TEST')\""
    resp = client.post(
        "/api/terminal/exec",
        json={"command": cmd},
        headers={"X-Session-Token": token},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["exit_code"] == 0
    assert "HELLO_TERMINAL_TEST" in data["stdout"]
    assert data["duration_ms"] > 0


def test_terminal_exec_auth_required(client: TestClient) -> None:
    """Tests that unauthorized requests are rejected."""
    resp = client.post(
        "/api/terminal/exec",
        json={"command": "python -V"},
        headers={"X-Session-Token": "invalid-token"},
    )
    assert resp.status_code == 401


def test_terminal_websocket_auth(client: TestClient) -> None:
    """Tests that terminal WebSocket validates session tokens."""
    # Invalid token rejected with policy violation
    with pytest.raises(Exception):
        with client.websocket_connect("/ws/terminal?token=bad-token") as ws:
            ws.receive_text()

    # Valid token accepted and sends banner
    token = "test-session-secret-key-1234567890"
    with client.websocket_connect(f"/ws/terminal?token={token}") as ws:
        banner = ws.receive_text()
        assert "CVents.AI In-App Terminal" in banner
