"""
vault.py — CVents.AI
API Router for Local Markdown Portfolio Vault.
Exposes endpoints to inspect, synchronize, and query candidate project files (projects/*.md)
and the core profile (about_me.md).
"""

from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from backend.core.config import Settings, get_settings
from backend.core.logging import get_logger
from backend.database.connection import get_engine
from backend.ingestion.markdown_store import (
    MarkdownProjectStore,
    ParsedProfile,
    ParsedProject,
    VaultSyncResult,
)

logger = get_logger("cvents.api.routes.vault")

router = APIRouter(prefix="/vault", tags=["Markdown Vault"])

# Global shared store instance (cached across requests)
_VAULT_STORE: Optional[MarkdownProjectStore] = None


def get_vault_store(settings: Settings = Depends(get_settings)) -> MarkdownProjectStore:
    """Dependency provider for the shared MarkdownProjectStore."""
    global _VAULT_STORE
    if _VAULT_STORE is None:
        try:
            engine = get_engine(settings.db_path)
        except Exception:
            engine = None

        _VAULT_STORE = MarkdownProjectStore(engine=engine)
        # Attempt initial load if paths exist
        p_dir = Path(settings.projects_dir)
        about_path = Path(settings.about_me_path)
        if p_dir.is_dir() or about_path.is_file():
            try:
                _VAULT_STORE.load_all(
                    projects_dir=p_dir,
                    about_me_path=about_path if about_path.is_file() else None,
                )
            except Exception as e:
                logger.warning("initial_vault_load_warning", error=str(e))
    return _VAULT_STORE


def set_vault_store(store: Optional[MarkdownProjectStore]) -> None:
    """Explicitly override store (useful for testing)."""
    global _VAULT_STORE
    _VAULT_STORE = store


class VaultStatusResponse(BaseModel):
    projects_dir: Optional[str]
    about_me_path: Optional[str]
    total_projects: int
    total_evidence_nodes: int
    total_source_documents: int
    last_synced_at: Optional[str]


@router.get("/status", response_model=VaultStatusResponse)
async def get_status(
    store: MarkdownProjectStore = Depends(get_vault_store),
) -> VaultStatusResponse:
    """Returns current status and counts of the Markdown Project Vault."""
    status_dict = store.get_status()
    return VaultStatusResponse(**status_dict)


@router.get("/projects", response_model=List[ParsedProject])
async def list_projects(
    store: MarkdownProjectStore = Depends(get_vault_store),
) -> List[ParsedProject]:
    """Returns all parsed projects with their bullets, tech stack, and evidence links."""
    return store.get_projects()


@router.get("/profile", response_model=Optional[ParsedProfile])
async def get_profile(
    store: MarkdownProjectStore = Depends(get_vault_store),
) -> Optional[ParsedProfile]:
    """Returns parsed candidate profile from about_me.md."""
    profile = store.get_profile()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile has not been loaded from about_me.md.",
        )
    return profile


class VaultSyncRequest(BaseModel):
    projects_dir: Optional[str] = None
    about_me_path: Optional[str] = None


@router.post("/sync", response_model=VaultSyncResult)
async def sync_vault(
    payload: Optional[VaultSyncRequest] = None,
    store: MarkdownProjectStore = Depends(get_vault_store),
    settings: Settings = Depends(get_settings),
) -> VaultSyncResult:
    """
    Synchronizes vault against files on disk.
    If not yet initialized or if new paths provided, runs load_all.
    """
    p_dir = (
        payload.projects_dir
        if (payload and payload.projects_dir)
        else (str(store.projects_dir) if store.projects_dir else str(settings.projects_dir))
    )
    about_path = (
        payload.about_me_path
        if (payload and payload.about_me_path)
        else (str(store.about_me_path) if store.about_me_path else str(settings.about_me_path))
    )

    p_path = Path(p_dir).resolve() if p_dir else None
    current_p_path = Path(store.projects_dir).resolve() if store.projects_dir else None

    # If vault is not initialized or user provided a new/different directory path, do load_all
    if store.projects_dir is None or (p_path and current_p_path and p_path != current_p_path):
        return store.load_all(projects_dir=p_dir, about_me_path=about_path)

    return store.sync()


@router.post("/reload", response_model=VaultSyncResult)
async def reload_vault(
    payload: Optional[VaultSyncRequest] = None,
    store: MarkdownProjectStore = Depends(get_vault_store),
    settings: Settings = Depends(get_settings),
) -> VaultSyncResult:
    """Forces a complete reload and re-parse of all markdown files in the vault."""
    p_dir = (
        payload.projects_dir
        if (payload and payload.projects_dir)
        else (str(store.projects_dir) if store.projects_dir else str(settings.projects_dir))
    )
    about_path = (
        payload.about_me_path
        if (payload and payload.about_me_path)
        else (str(store.about_me_path) if store.about_me_path else str(settings.about_me_path))
    )
    return store.load_all(projects_dir=p_dir, about_me_path=about_path)
