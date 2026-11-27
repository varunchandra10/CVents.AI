"""
main.py — CVents.AI
FastAPI Application Entry Point.
Delegates to backend.api.app factory for modular routing and middleware registration.
"""

import sys
from pathlib import Path

# Add project root to sys.path so 'import backend' works whether started from root or inside backend/
_root_dir = Path(__file__).resolve().parent.parent
if str(_root_dir) not in sys.path:
    sys.path.insert(0, str(_root_dir))

if sys.platform == "win32":
    import asyncio
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        pass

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
