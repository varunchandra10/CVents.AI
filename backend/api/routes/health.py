"""
health.py — CVents.AI
System Health Check Route.
Path: GET /health
Reports holistic readiness across the local stack: SQLite database,
Ollama LLM runtime, and filesystem storage disk.
"""

from datetime import datetime, timezone
from pathlib import Path
import shutil
from typing import Any, Dict
from fastapi import APIRouter, Request
from sqlalchemy import Engine

from backend.core.config import Settings, get_settings
from backend.database.connection import get_engine
from backend.database.health import check_db_health
from backend.llm.ollama_provider import OllamaProvider

router = APIRouter(tags=["health"])


def get_disk_health(target_path: Path) -> Dict[str, Any]:
    """Inspects storage capacity and available disk space."""
    target_dir = target_path.resolve().parent if target_path.is_file() else target_path.resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    usage = shutil.disk_usage(str(target_dir))
    total_gb = round(usage.total / (1024**3), 2)
    free_gb = round(usage.free / (1024**3), 2)
    free_percent = round((usage.free / usage.total) * 100, 1)

    # Consider healthy if at least 500 MB free
    is_healthy = usage.free > (500 * 1024 * 1024)
    return {
        "status": "OK" if is_healthy else "LOW_DISK",
        "is_healthy": is_healthy,
        "path": str(target_dir),
        "total_gb": total_gb,
        "free_gb": free_gb,
        "free_percent": free_percent,
        "total_bytes": usage.total,
        "free_bytes": usage.free,
    }


@router.get("/health")
async def health_check(request: Request) -> Dict[str, Any]:
    """
    Acceptance Gate 1.4:
    Returns 200 OK with JSON showing DB, Ollama, and disk status.
    Protected by SessionTokenMiddleware.
    """
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()

    # 1. Database Health Check
    engine = get_engine(settings.db_path)
    db_health = check_db_health(engine)
    db_status = {
        "status": db_health.status,
        "is_healthy": db_health.is_healthy,
        "journal_mode": db_health.journal_mode,
        "foreign_keys_enabled": db_health.foreign_keys_enabled,
        "tables_present_count": len(db_health.tables_present),
        "missing_tables": db_health.missing_tables,
    }

    # 2. Ollama Runtime Health Check
    ollama_provider = OllamaProvider(
        base_url=settings.ollama_base_url,
        default_model=settings.primary_model,
        default_embed_model=settings.embedding_model,
        timeout_seconds=5.0,
    )
    try:
        llm_health = await ollama_provider.health_check(
            required_models=[settings.primary_model]
        )
        llm_status = {
            "status": llm_health.status,
            "is_healthy": llm_health.is_healthy,
            "base_url": llm_health.base_url,
            "models_available": llm_health.models_available,
            "missing_models": llm_health.missing_models,
            "error_message": llm_health.error_message,
        }
    finally:
        await ollama_provider.close()

    # 3. Storage / Disk Health Check
    disk_status = get_disk_health(settings.db_path)

    # Determine aggregated stack status
    overall_healthy = db_health.is_healthy and disk_status["is_healthy"]
    if not overall_healthy:
        overall_status = "UNHEALTHY"
    elif not llm_status["is_healthy"]:
        overall_status = "DEGRADED"  # DB and disk OK, LLM missing models or offline
    else:
        overall_status = "OK"

    return {
        "status": overall_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": db_status,
        "ollama": llm_status,
        "disk": disk_status,
    }
