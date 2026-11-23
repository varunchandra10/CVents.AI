"""
main.py — CVents.AI
FastAPI Application Entry Point.
Delegates to backend.api.app factory for modular routing and middleware registration.
"""

from backend.api.app import create_app

app = create_app()

if __name__ == "__main__":
    import uvicorn
    from backend.core.config import get_settings

    settings = get_settings()
    uvicorn.run(
        "backend.main:app",
        host=settings.host,
        port=settings.port,
        reload=(settings.app_env == "development"),
        log_level=settings.log_level.lower(),
    )
