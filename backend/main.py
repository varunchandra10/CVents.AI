"""
main.py — CVents.AI
FastAPI Application Entry Point & Service Factory.

Local-first desktop backend service communicating strictly over localhost (127.0.0.1).
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import Settings, get_settings
from backend.core.exceptions import AppError, AuthenticationError
from backend.core.logging import get_logger, setup_logging
from backend.core.security import verify_session_token
from backend.database.connection import get_engine, init_db
from backend.database.health import check_db_health


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application startup and shutdown lifespan manager.
    Initializes structured logging and validates database connectivity.
    """
    settings = get_settings()
    logger = setup_logging(
        level=settings.log_level,
        json_format=(settings.log_format == "json"),
        scrub_pii_enabled=settings.scrub_pii_logs,
    )
    logger.info("CVents.AI backend service starting on %s:%d", settings.host, settings.port)

    # Initialize database & run pending migrations
    try:
        engine = get_engine(settings.db_path)
        init_db(engine)
        health = check_db_health(engine)
        logger.info("Database initialized successfully: %s", health)
    except Exception as exc:
        logger.error("Failed to connect to SQLite database: %s", exc)

    yield

    logger.info("CVents.AI backend service shutting down.")


def require_session_token(
    x_session_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> str:
    """
    FastAPI dependency that enforces session token authentication for IPC calls.
    If settings.session_token is configured, requests lacking a matching header receive 401.
    """
    if settings.session_token:
        if not verify_session_token(x_session_token, settings.session_token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unauthorized: Missing or invalid X-Session-Token header.",
            )
    return x_session_token or ""


def create_app() -> FastAPI:
    """
    Application factory for CVents.AI FastAPI service.
    """
    settings = get_settings()

    app = FastAPI(
        title="CVents.AI Backend",
        description="Local-First Career Intelligence & Event-Driven Resume Agents",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS strictly locked to local origins (Tauri & localhost)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "tauri://localhost",
            "https://tauri.localhost",
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["System"])
    async def health_check(
        settings: Settings = Depends(get_settings),
        _: str = Depends(require_session_token),
    ) -> dict[str, object]:
        """
        Stack health check endpoint verifying database and runtime status.
        """
        engine = get_engine(settings.db_path)
        db_status = check_db_health(engine)
        return {
            "status": "healthy",
            "service": "cvents-ai",
            "version": "0.1.0",
            "database": db_status,
            "environment": settings.app_env,
        }

    return app


app = create_app()
