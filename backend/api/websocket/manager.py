"""
manager.py — CVents.AI
WebSocket Connection Manager.
Manages active WebSocket client connections grouped by workflow run_id.
"""

from typing import Any, Dict, Set
from fastapi import WebSocket
from backend.core.logging import get_logger

logger = get_logger("cvents.api.websocket.manager")


class ConnectionManager:
    """Tracks active WebSocket connections per workflow run."""

    def __init__(self) -> None:
        self._active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, run_id: str, websocket: WebSocket) -> None:
        """Accepts and registers a new WebSocket connection for a given run_id."""
        await websocket.accept()
        if run_id not in self._active_connections:
            self._active_connections[run_id] = set()
        self._active_connections[run_id].add(websocket)
        logger.info("websocket_connected", run_id=run_id, count=len(self._active_connections[run_id]))

    def disconnect(self, run_id: str, websocket: WebSocket) -> None:
        """Removes a disconnected WebSocket from active registry."""
        if run_id in self._active_connections:
            self._active_connections[run_id].discard(websocket)
            if not self._active_connections[run_id]:
                del self._active_connections[run_id]
        logger.info("websocket_disconnected", run_id=run_id)

    async def broadcast_to_run(self, run_id: str, message: Dict[str, Any]) -> int:
        """Sends a JSON message to all WebSocket connections active on run_id."""
        connections = list(self._active_connections.get(run_id, set()))
        delivered = 0
        for ws in connections:
            try:
                await ws.send_json(message)
                delivered += 1
            except Exception as exc:
                logger.warning("websocket_send_failed", run_id=run_id, error=str(exc))
                self.disconnect(run_id, ws)
        return delivered

    async def broadcast_all(self, message: Dict[str, Any]) -> int:
        """Broadcasts a JSON message to every active WebSocket client."""
        delivered = 0
        for run_id in list(self._active_connections.keys()):
            delivered += await self.broadcast_to_run(run_id, message)
        return delivered


_CONNECTION_MANAGER = ConnectionManager()


def get_connection_manager() -> ConnectionManager:
    """Returns singleton ConnectionManager."""
    return _CONNECTION_MANAGER
