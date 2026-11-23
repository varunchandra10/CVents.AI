"""
cli.py — CVents.AI (CareerForge)
Unified Command-Line Interface for System Diagnostics and Status Inspection.
Provides `cvents status` / `careerforge status` and `doctor` commands.
Verifies Phase 1 Acceptance Gate: returns healthy from CLI and GUI.
"""

import asyncio
import sys
from backend.core.config import get_settings
from backend.database.connection import get_engine
from backend.database.health import check_db_health
from backend.api.routes.health import get_disk_health
from backend.llm.ollama_provider import OllamaProvider


async def run_status() -> int:
    """Executes full stack health check from the CLI."""
    settings = get_settings()
    print("=" * 60)
    print(" CVents.AI (CareerForge) — Local System Status")
    print("=" * 60)

    # 1. Database Check
    print("\n[1/3] Checking SQLite Database...")
    try:
        engine = get_engine(settings.db_path)
        from backend.database.connection import init_db
        init_db(engine)
        db_health = check_db_health(engine)
        if db_health.is_healthy:
            print(f"  [OK] Database: {db_health.status}")
            print(f"       Tables: {len(db_health.tables_present)}/12 core tables present")
            print(f"       Journal: {db_health.journal_mode.upper()} | Foreign Keys: ENFORCED")
            db_ok = True
        else:
            print(f"  [FAIL] Database missing tables: {db_health.missing_tables}")
            db_ok = False
    except Exception as exc:
        print(f"  [ERROR] Database check failed: {exc}")
        db_ok = False

    # 2. Ollama Runtime Check
    print("\n[2/3] Checking Local Ollama Inference Runtime...")
    try:
        provider = OllamaProvider(
            base_url=settings.ollama_base_url,
            default_model=settings.primary_model,
            timeout_seconds=3.0,
        )
        llm_health = await provider.health_check(required_models=[settings.primary_model])
        await provider.close()

        if llm_health.is_healthy:
            print(f"  [OK] Ollama Runtime: {llm_health.status}")
            print(f"       Endpoint: {llm_health.base_url}")
            print(f"       Models Available: {', '.join(llm_health.models_available)}")
            llm_ok = True
        elif llm_health.status == "DEGRADED":
            print(f"  [WARN] Ollama Running but Missing Target Model: {llm_health.missing_models}")
            llm_ok = False
        else:
            print(f"  [OFFLINE] Ollama Daemon Unreachable at {llm_health.base_url}")
            llm_ok = False
    except Exception as exc:
        print(f"  [ERROR] Ollama check failed: {exc}")
        llm_ok = False

    # 3. Storage Disk Check
    print("\n[3/3] Checking Local Disk Storage...")
    try:
        disk = get_disk_health(settings.db_path)
        if disk["is_healthy"]:
            print(f"  [OK] Disk Storage: {disk['status']}")
            print(f"       Free: {disk['free_gb']} GB ({disk['free_percent']}%) of {disk['total_gb']} GB")
            print(f"       Path: {disk['path']}")
            disk_ok = True
        else:
            print(f"  [LOW DISK] Insufficient disk space: {disk['free_gb']} GB free")
            disk_ok = False
    except Exception as exc:
        print(f"  [ERROR] Disk check failed: {exc}")
        disk_ok = False

    print("\n" + "=" * 60)
    if db_ok and disk_ok:
        print(" RESULT: Local Stack Operational.")
        if not llm_ok:
            print(" Note: Local Ollama is offline or missing model weights.")
        return 0
    else:
        print(" RESULT: Local Stack Needs Attention.")
        return 1


def main() -> None:
    command = sys.argv[1].lower() if len(sys.argv) > 1 else "status"
    if command in ("status", "doctor", "health"):
        code = asyncio.run(run_status())
        sys.exit(code)
    else:
        print(f"Unknown command: '{command}'. Available commands: status, doctor")
        sys.exit(1)


if __name__ == "__main__":
    main()
