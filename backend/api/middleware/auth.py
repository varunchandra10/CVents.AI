"""
auth.py — CVents.AI
Session Authentication Middleware for Local IPC.
Enforces that every incoming request from Tauri contains a valid
X-Session-Token header matching the server's session secret.
"""

from typing import Any, Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from backend.core.config import Settings, get_settings
from backend.core.security import verify_session_token

EXEMPT_PREFIXES = (
    "/docs",
    "/openapi.json",
    "/redoc",
)


class SessionTokenMiddleware(BaseHTTPMiddleware):
    """
    Intercepts every HTTP request and validates the X-Session-Token header.
    Rejects unauthorized access with 401 Unauthorized immediately.
    """

    def __init__(self, app: Any, settings: Settings | None = None) -> None:
        super().__init__(app)
        self.settings = settings

    async def dispatch(self, request: Request, call_next: Callable[[Request], Response]) -> Response:
        # Allow documentation endpoints in development
        if any(request.url.path.startswith(prefix) for prefix in EXEMPT_PREFIXES):
            return await call_next(request)

        # Allow WebSocket handshake requests through HTTP middleware;
        # WebSockets validate authentication during the protocol handshake
        if request.headers.get("upgrade", "").lower() == "websocket":
            return await call_next(request)

        settings = self.settings or getattr(request.app.state, "settings", None) or get_settings()
        expected_token = settings.session_token

        # If no session token is configured, system operates in open-local mode (development only)
        if not expected_token:
            return await call_next(request)

        token = request.headers.get("X-Session-Token")
        if not token or not verify_session_token(token, expected_token):
            return JSONResponse(
                status_code=401,
                content={
                    "error": "UNAUTHORIZED",
                    "message": "Missing or invalid session authentication token. Provide X-Session-Token header.",
                },
            )

        return await call_next(request)
