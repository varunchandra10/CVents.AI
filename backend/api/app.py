"""
app.py — CVents.AI
FastAPI Application Factory.
Registers CORS, Session Authentication Middleware, Health Routes,
WebSocket Handlers, and Global Exception Handlers.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.middleware.auth import SessionTokenMiddleware
from backend.api.routes.factory import router as factory_router
from backend.api.routes.generation import router as generation_router
from backend.api.routes.health import router as health_router
from backend.api.routes.jobs import router as jobs_router
from backend.api.routes.profile_review import router as profile_review_router
from backend.api.routes.terminal import router as terminal_router
from backend.api.routes.vault import router as vault_router
from backend.api.websocket.handler import router as websocket_router
from backend.core.config import Settings, get_settings
from backend.core.exceptions import AppError
from backend.core.logging import get_logger, setup_logging
from backend.database.connection import get_engine, init_db
from backend.database.health import check_db_health

logger = get_logger("cvents.api")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Creates and configures a production-ready CVents FastAPI application."""
    active_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        # Startup phase
        setup_logging(
            level=active_settings.log_level,
            json_format=(active_settings.log_format == "json"),
            scrub_pii_enabled=active_settings.scrub_pii_logs,
        )
        logger.info(
            "app_starting",
            host=active_settings.host,
            port=active_settings.port,
            app_env=active_settings.app_env,
        )

        # Initialize SQLite database and run pending migrations
        try:
            engine = get_engine(active_settings.db_path)
            init_db(engine)
            health = check_db_health(engine)
            logger.info("db_initialized", status=health.status, tables=len(health.tables_present))
        except Exception as exc:
            logger.error("db_init_failed", error=str(exc))

        yield

        # Shutdown phase
        logger.info("app_shutting_down")

    app = FastAPI(
        title="CVents.AI Local Core",
        description="Event-Driven Verifiable Career Intelligence Agent Core API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.settings = active_settings
    if settings is not None:
        app.dependency_overrides[get_settings] = lambda: active_settings

    # 1. CORS Middleware — strictly restricted to local loopback origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:1420",     # Tauri dev server
            "http://127.0.0.1:1420",
            "http://localhost:3000",     # Web dev fallback
            "http://127.0.0.1:3000",
            "http://tauri.localhost",    # Tauri v2 Windows production WebView2
            "https://tauri.localhost",
            "tauri://localhost",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 2. Session Authentication Middleware
    app.add_middleware(SessionTokenMiddleware, settings=active_settings)

    # 3. Register Routers
    app.include_router(health_router)
    app.include_router(websocket_router)
    app.include_router(vault_router)
    app.include_router(profile_review_router)
    app.include_router(jobs_router)
    app.include_router(terminal_router)
    app.include_router(generation_router)
    app.include_router(factory_router)

    # 4. Global Exception Handlers
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.error("app_error", code=exc.code, message=exc.message, status_code=exc.status_code)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    return app
