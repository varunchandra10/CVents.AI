"""
handler.py — CVents.AI
WebSocket Endpoint for Real-Time Workflow Event Streaming.
Path: /ws/workflow/{run_id}
Streams events from the AsyncEventBus directly to frontend DAG/Voxel workspace.
"""

import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from backend.api.websocket.manager import get_connection_manager
from backend.core.config import Settings, get_settings
from backend.core.event_bus import get_event_bus
from backend.core.logging import get_logger
from backend.core.security import verify_session_token

router = APIRouter(tags=["websocket"])
logger = get_logger("cvents.api.websocket.handler")


@router.websocket("/ws/workflow/{run_id}")
async def workflow_websocket_endpoint(websocket: WebSocket, run_id: str) -> None:
    """
    Real-time telemetry stream for a workflow execution.
    - Validates session authentication via query param (?token=) or header
    - Immediately emits a 'ping' event within 1 second of connection
    - Bridges events from AsyncEventBus to WebSocket client
    """
    settings: Settings = getattr(websocket.app.state, "settings", None) or get_settings()
    expected_token = settings.session_token

    # Authenticate token if configured
    if expected_token:
        token = websocket.query_params.get("token") or websocket.headers.get("X-Session-Token")
        if not token or not verify_session_token(token, expected_token):
            logger.warning("websocket_auth_failed", run_id=run_id)
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    manager = get_connection_manager()
    event_bus = get_event_bus()

    await manager.connect(run_id, websocket)

    # Acceptance Gate 1.4: Client receives a ping event within 1 second of connection
    ping_payload = {
        "event": "ping",
        "run_id": run_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "connected",
    }
    await websocket.send_json(ping_payload)

    # Subscribe to event bus for this run_id
    subscriber_queue = await event_bus.subscribe(run_id)

    async def forward_events() -> None:
        """Forwards published events from AsyncEventBus to WebSocket."""
        try:
            while True:
                event_data = await subscriber_queue.get()
                await websocket.send_json(event_data)
        except asyncio.CancelledError:
            pass

    async def listen_client() -> None:
        """Listens for client messages (e.g., heartbeat pong or client requests)."""
        try:
            while True:
                data = await websocket.receive_text()
                logger.debug("websocket_client_message", run_id=run_id, message=data)
        except (WebSocketDisconnect, asyncio.CancelledError):
            pass

    forward_task = asyncio.create_task(forward_events())
    listen_task = asyncio.create_task(listen_client())

    try:
        # Wait until either the client disconnects or an error occurs
        done, pending = await asyncio.wait(
            [forward_task, listen_task],
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
    finally:
        forward_task.cancel()
        listen_task.cancel()
        await event_bus.unsubscribe(run_id, subscriber_queue)
        manager.disconnect(run_id, websocket)
