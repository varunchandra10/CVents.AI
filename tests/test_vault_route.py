"""
test_vault_route.py — CVents.AI
Integration Tests for /vault FastAPI Endpoints.
Verifies:
- GET /vault/status
- GET /vault/projects
- GET /vault/profile
- POST /vault/sync
- POST /vault/reload
- Authentication gate (401 without session token)
"""

from pathlib import Path
import tempfile
import uuid
import pytest
from starlette.testclient import TestClient

from backend.api.app import create_app
from backend.api.routes.vault import set_vault_store
from backend.core.config import Settings
from backend.database.connection import get_engine, init_db
from backend.ingestion.markdown_store import MarkdownProjectStore


@pytest.fixture
def vault_test_env():
    """Sets up a test environment with a temporary vault directory and app client."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        root = Path(tmp_dir)
        projects_dir = root / "projects"
        projects_dir.mkdir(parents=True, exist_ok=True)

        about_file = root / "about_me.md"
        about_file.write_text(
            """---
name: Alex Developer
email: alex@example.com
---
## Education
BS Computer Science
Tech Institute
""",
            encoding="utf-8",
        )

        p1 = projects_dir / "redis_clone.md"
        p1.write_text(
            """---
title: Redis Clone
tech_stack: [C++, TCP]
---
- Built concurrent server handling 10k connections.
""",
            encoding="utf-8",
        )

        db_file = root / f"test_api_{uuid.uuid4().hex[:8]}.db"
        engine = get_engine(db_file)
        init_db(engine)

        settings = Settings(
            db_path=db_file,
            projects_dir=projects_dir,
            about_me_path=about_file,
            session_token="test-secret-vault-token",
            app_env="test",
            log_level="WARNING",
        )

        store = MarkdownProjectStore(engine=engine)
        store.load_all(projects_dir=projects_dir, about_me_path=about_file)
        set_vault_store(store)

        app = create_app(settings)
        client = TestClient(app)

        yield client, settings, root, store

        # Teardown
        set_vault_store(None)
        engine.dispose()


def test_vault_auth_required(vault_test_env) -> None:
    """Verifies that accessing /vault without session token returns 401."""
    client, _, _, _ = vault_test_env
    res = client.get("/vault/status")
    assert res.status_code == 401


def test_get_vault_status(vault_test_env) -> None:
    """Verifies GET /vault/status returns project and evidence counts."""
    client, settings, _, _ = vault_test_env
    headers = {"X-Session-Token": settings.session_token}
    res = client.get("/vault/status", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["total_projects"] == 1
    assert data["total_evidence_nodes"] > 0


def test_get_vault_projects(vault_test_env) -> None:
    """Verifies GET /vault/projects returns parsed projects list."""
    client, settings, _, _ = vault_test_env
    headers = {"X-Session-Token": settings.session_token}
    res = client.get("/vault/projects", headers=headers)
    assert res.status_code == 200
    projects = res.json()
    assert len(projects) == 1
    assert projects[0]["title"] == "Redis Clone"
    assert "C++" in projects[0]["technologies"]


def test_get_vault_profile(vault_test_env) -> None:
    """Verifies GET /vault/profile returns candidate profile."""
    client, settings, _, _ = vault_test_env
    headers = {"X-Session-Token": settings.session_token}
    res = client.get("/vault/profile", headers=headers)
    assert res.status_code == 200
    profile = res.json()
    assert profile["contact"]["full_name"] == "Alex Developer"
    assert profile["contact"]["email"] == "alex@example.com"


def test_post_vault_sync_and_reload(vault_test_env) -> None:
    """Verifies POST /vault/sync and POST /vault/reload endpoints."""
    client, settings, root, _ = vault_test_env
    headers = {"X-Session-Token": settings.session_token}

    # Add a new project file
    p2 = root / "projects" / "proxy.md"
    p2.write_text(
        """---
title: HTTP Proxy
tech_stack: [Go]
---
- Implemented caching reverse proxy with 2ms latency.
""",
        encoding="utf-8",
    )

    sync_res = client.post("/vault/sync", json={}, headers=headers)
    assert sync_res.status_code == 200
    sync_data = sync_res.json()
    assert sync_data["total_projects"] == 2
    assert str(p2.resolve()) in sync_data["added_files"]

    reload_res = client.post("/vault/reload", json={}, headers=headers)
    assert reload_res.status_code == 200
    reload_data = reload_res.json()
    assert reload_data["total_projects"] == 2
