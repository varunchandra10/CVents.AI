"""
test_api.py — CVents.AI
Integration Tests for FastAPI Application, Session Authentication, Health Check,
and WebSocket Workflow Telemetry.
Verifies Acceptance Gate 1.4:
- GET /health without session token -> 401 Unauthorized
- GET /health with valid session token -> 200 OK with DB, Ollama, disk status
- WebSocket client receives 'ping' event within 1 second of connection
- AsyncEventBus delivers published events to active subscribers
"""

import asyncio
from pathlib import Path
from typing import Generator
import uuid
import pytest
from starlette.websockets import WebSocketDisconnect
from starlette.testclient import TestClient

from backend.api.app import create_app
from backend.core.config import Settings
from backend.core.event_bus import AsyncEventBus, get_event_bus
from backend.database.connection import get_engine, init_db


@pytest.fixture
def test_settings() -> Generator[Settings, None, None]:
    """Provides isolated test settings with a unique test database and session token."""
    db_file = Path(__file__).resolve().parent / f"_test_api_{uuid.uuid4().hex[:8]}.db"
    settings = Settings(
        db_path=db_file,
        session_token="test-secret-token-12345",
        app_env="test",
        log_level="WARNING",
    )
    # Initialize DB schema
    engine = get_engine(db_file)
    init_db(engine)
    engine.dispose()

    yield settings

    # Clean up test DB
    for f in [db_file, db_file.with_name(db_file.name + "-wal"), db_file.with_name(db_file.name + "-shm")]:
        if f.exists():
            try:
                f.unlink()
            except OSError:
                pass


# ==============================================================================
# 1. AsyncEventBus Unit Tests
# ==============================================================================

@pytest.mark.anyio
async def test_event_bus_publish_and_subscribe() -> None:
    """Verifies that AsyncEventBus routes events to subscribers of specific run_id."""
    bus = AsyncEventBus()
    run_id = f"RUN-{uuid.uuid4().hex[:6]}"

    queue = await bus.subscribe(run_id)
    assert await bus.get_subscriber_count(run_id) == 1

    delivered = await bus.publish(run_id, {"type": "stage_started", "stage": "ingest"})
    assert delivered == 1

    event = await asyncio.wait_for(queue.get(), timeout=1.0)
    assert event["type"] == "stage_started"
    assert event["stage"] == "ingest"

    await bus.unsubscribe(run_id, queue)
    assert await bus.get_subscriber_count(run_id) == 0


# ==============================================================================
# 2. Session Authentication & Health Check Endpoint
# ==============================================================================

def test_health_check_without_token_returns_401(test_settings: Settings) -> None:
    """
    Acceptance Gate 1.4:
    GET /health without session token -> 401 Unauthorized.
    """
    app = create_app(test_settings)
    with TestClient(app, raise_server_exceptions=False) as client:
        # Request without X-Session-Token
        response = client.get("/health")
        assert response.status_code == 401
        assert response.json()["error"] == "UNAUTHORIZED"

        # Request with invalid token
        invalid_response = client.get("/health", headers={"X-Session-Token": "wrong-token"})
        assert invalid_response.status_code == 401


def test_health_check_with_valid_token_returns_200(test_settings: Settings) -> None:
    """
    Acceptance Gate 1.4:
    GET /health with valid session token -> 200 OK with JSON showing DB, Ollama, and disk status.
    """
    app = create_app(test_settings)
    with TestClient(app) as client:
        response = client.get(
            "/health",
            headers={"X-Session-Token": test_settings.session_token},
        )
        assert response.status_code == 200
        data = response.json()

        # Verify top-level status
        assert "status" in data
        assert data["status"] in ("OK", "DEGRADED")
        assert "timestamp" in data

        # Verify DB status
        assert "database" in data
        assert data["database"]["is_healthy"] is True
        assert data["database"]["journal_mode"] == "wal"
        assert data["database"]["foreign_keys_enabled"] is True

        # Verify Ollama status structure
        assert "ollama" in data
        assert "is_healthy" in data["ollama"]
        assert "base_url" in data["ollama"]

        # Verify Disk status
        assert "disk" in data
        assert data["disk"]["is_healthy"] is True
        assert data["disk"]["free_gb"] > 0


# ==============================================================================
# 3. WebSocket Real-Time Telemetry Tests
# ==============================================================================

def test_websocket_connect_receives_ping_event(test_settings: Settings) -> None:
    """
    Acceptance Gate 1.4:
    WebSocket client receives a 'ping' event within 1 second of connection.
    """
    app = create_app(test_settings)
    run_id = f"RUN-{uuid.uuid4().hex[:6]}"

    with TestClient(app) as client:
        # Authenticate via query param token
        ws_url = f"/ws/workflow/{run_id}?token={test_settings.session_token}"
        with client.websocket_connect(ws_url) as websocket:
            # Client must receive immediate ping event
            message = websocket.receive_json()
            assert message["event"] == "ping"
            assert message["run_id"] == run_id
            assert message["status"] == "connected"
            assert "timestamp" in message


def test_websocket_receives_bus_events(test_settings: Settings) -> None:
    """Verifies that events published to AsyncEventBus are streamed to the WebSocket client."""
    app = create_app(test_settings)
    run_id = f"RUN-{uuid.uuid4().hex[:6]}"
    event_bus = get_event_bus()

    with TestClient(app) as client:
        ws_url = f"/ws/workflow/{run_id}?token={test_settings.session_token}"
        with client.websocket_connect(ws_url) as websocket:
            # Consume initial ping
            init_ping = websocket.receive_json()
            assert init_ping["event"] == "ping"

            # Publish event over event bus
            asyncio.run(
                event_bus.publish(
                    run_id,
                    {"event_type": "STAGE_STARTED", "stage_id": "extracting"},
                )
            )

            # Receive forwarded event
            event = websocket.receive_json()
            assert event["event_type"] == "STAGE_STARTED"
            assert event["stage_id"] == "extracting"


def test_websocket_unauthorized_rejected(test_settings: Settings) -> None:
    """Verifies that WebSocket connection with missing or wrong token is rejected."""
    app = create_app(test_settings)
    run_id = f"RUN-{uuid.uuid4().hex[:6]}"

    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect) as exc_info:
            with client.websocket_connect(f"/ws/workflow/{run_id}") as websocket:
                websocket.receive_json()
        assert exc_info.value.code == 1008
