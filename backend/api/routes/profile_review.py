"""
profile_review.py — CVents.AI
API Router for Human-in-the-Loop (HITL) Checkpoint 1: Profile & Evidence Review.
Allows the user to inspect unverified/conflicted claims (NEEDS_REVIEW),
and explicitly Confirm or Reject each fact.
Writes immutable audit records to agent_telemetry_logs without logging raw excerpts.
"""

from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.engine import Engine

from backend.api.routes.vault import get_vault_store
from backend.core.config import Settings, get_settings
from backend.core.logging import get_logger
from backend.database.connection import get_engine
from backend.ingestion.markdown_store import MarkdownProjectStore
from backend.schemas.evidence import VerificationStatus

logger = get_logger("cvents.api.routes.profile_review")

router = APIRouter(prefix="/profile/review", tags=["Profile Review"])


# ==============================================================================
# Request & Response Schemas
# ==============================================================================

class PendingReviewItem(BaseModel):
    """An unverified or conflicting factual claim needing human review."""

    model_config = ConfigDict(strict=True)

    id: str
    source_doc_id: str
    file_name: Optional[str] = None
    page_number: Optional[int] = None
    raw_excerpt: str
    claim_type: str
    confidence_score: float
    verification_status: str
    created_at: str


class ReviewActionResponse(BaseModel):
    """Result of human confirmation or rejection."""

    model_config = ConfigDict(strict=True)

    evidence_id: str
    action: str
    verification_status: str
    reviewed_at: str


# ==============================================================================
# Helper Functions for DB Queries & Telemetry
# ==============================================================================

def _get_engine(settings: Settings) -> Engine:
    return get_engine(settings.db_path)


def _ensure_workflow_run(conn: Any, run_id: Optional[str] = None) -> str:
    """Ensures a valid parent workflow_runs record exists for telemetry logging."""
    active_run_id = run_id or f"RUN-{datetime.now(timezone.utc).year}-0001"
    exists = conn.execute(
        text("SELECT 1 FROM workflow_runs WHERE id = :run_id"),
        {"run_id": active_run_id},
    ).scalar()

    if not exists:
        conn.execute(
            text("""
                INSERT INTO workflow_runs (
                    id, workflow_type, trigger_source, state, started_at
                ) VALUES (
                    :id, 'profile_build', 'gui', 'awaiting_review', CURRENT_TIMESTAMP
                )
            """),
            {"id": active_run_id},
        )
    return active_run_id


def _log_telemetry_decision(
    conn: Any,
    run_id: str,
    action: str,
    evidence_id: str,
    timestamp: str,
) -> None:
    """
    Logs user confirmation or rejection to agent_telemetry_logs.
    Privacy rule: The verbatim excerpt is NEVER included in metadata_json.
    """
    evt_id = f"EVT-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex[:6]}"
    seq_num = (
        conn.execute(
            text("SELECT COALESCE(MAX(sequence_number), 0) + 1 FROM agent_telemetry_logs WHERE run_id = :run_id"),
            {"run_id": run_id},
        ).scalar()
        or 1
    )

    metadata = {
        "action": action,
        "evidence_id": evidence_id,
        "timestamp": timestamp,
    }

    conn.execute(
        text("""
            INSERT INTO agent_telemetry_logs (
                id, run_id, event_type, stage_id, stage_status,
                sequence_number, metadata_json, emitted_at
            ) VALUES (
                :id, :run_id, 'USER_AUDIT_ACTION', 'STAGE_HITL_REVIEW', 'COMPLETED',
                :sequence_number, :metadata_json, CURRENT_TIMESTAMP
            )
        """),
        {
            "id": evt_id,
            "run_id": run_id,
            "sequence_number": seq_num,
            "metadata_json": json.dumps(metadata),
        },
    )


# ==============================================================================
# Endpoints
# ==============================================================================

@router.get("/pending", response_model=List[PendingReviewItem])
async def get_pending_review_items(
    settings: Settings = Depends(get_settings),
) -> List[PendingReviewItem]:
    """
    Fetches all extracted claims with 'NEEDS_REVIEW' status.
    Uncertain facts never auto-confirm — they remain pending until user action.
    """
    engine = _get_engine(settings)
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT 
                    e.id, e.source_doc_id, s.file_name, e.page_number,
                    e.raw_excerpt, e.claim_type, e.confidence_score,
                    e.verification_status, e.created_at
                FROM evidence_nodes e
                LEFT JOIN source_documents s ON e.source_doc_id = s.id
                WHERE e.verification_status = 'NEEDS_REVIEW'
                ORDER BY e.created_at DESC
            """)
        ).mappings().all()

        results: List[PendingReviewItem] = []
        for r in rows:
            created_str = (
                r["created_at"].isoformat()
                if isinstance(r["created_at"], datetime)
                else str(r["created_at"])
            )
            results.append(
                PendingReviewItem(
                    id=r["id"],
                    source_doc_id=r["source_doc_id"],
                    file_name=r["file_name"],
                    page_number=r["page_number"],
                    raw_excerpt=r["raw_excerpt"],
                    claim_type=r["claim_type"],
                    confidence_score=float(r["confidence_score"]),
                    verification_status=r["verification_status"],
                    created_at=created_str,
                )
            )
        return results


@router.post("/{evidence_id}/confirm", response_model=ReviewActionResponse)
async def confirm_evidence(
    evidence_id: str,
    x_run_id: Optional[str] = Header(None, alias="X-Run-ID"),
    settings: Settings = Depends(get_settings),
    vault_store: MarkdownProjectStore = Depends(get_vault_store),
) -> ReviewActionResponse:
    """
    Human confirmation: ratifies an uncertain or conflicting fact as USER_CONFIRMED.
    Logs audit telemetry without recording raw excerpt text.
    """
    engine = _get_engine(settings)
    now_iso = datetime.now(timezone.utc).isoformat()

    with engine.begin() as conn:
        # Check evidence node exists
        exists = conn.execute(
            text("SELECT id FROM evidence_nodes WHERE id = :id"),
            {"id": evidence_id},
        ).scalar()
        if not exists:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Evidence node '{evidence_id}' not found.",
            )

        # Update evidence node
        conn.execute(
            text("""
                UPDATE evidence_nodes
                SET verification_status = 'USER_CONFIRMED',
                    reviewed_at = CURRENT_TIMESTAMP
                WHERE id = :id
            """),
            {"id": evidence_id},
        )

        # Log telemetry audit record
        active_run_id = _ensure_workflow_run(conn, x_run_id)
        _log_telemetry_decision(
            conn=conn,
            run_id=active_run_id,
            action="USER_CONFIRMED",
            evidence_id=evidence_id,
            timestamp=now_iso,
        )

    # Sync in-memory store if cached
    if evidence_id in vault_store._evidence_nodes:
        vault_store._evidence_nodes[evidence_id].verification_status = VerificationStatus.USER_CONFIRMED

    logger.info("evidence_confirmed_by_user", evidence_id=evidence_id)
    return ReviewActionResponse(
        evidence_id=evidence_id,
        action="USER_CONFIRMED",
        verification_status="USER_CONFIRMED",
        reviewed_at=now_iso,
    )


@router.post("/{evidence_id}/reject", response_model=ReviewActionResponse)
async def reject_evidence(
    evidence_id: str,
    x_run_id: Optional[str] = Header(None, alias="X-Run-ID"),
    settings: Settings = Depends(get_settings),
    vault_store: MarkdownProjectStore = Depends(get_vault_store),
) -> ReviewActionResponse:
    """
    Human rejection: marks an uncertain or conflicting fact as REJECTED.
    Excluded from all downstream resume and cover letter generation.
    """
    engine = _get_engine(settings)
    now_iso = datetime.now(timezone.utc).isoformat()

    with engine.begin() as conn:
        # Check evidence node exists
        exists = conn.execute(
            text("SELECT id FROM evidence_nodes WHERE id = :id"),
            {"id": evidence_id},
        ).scalar()
        if not exists:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Evidence node '{evidence_id}' not found.",
            )

        # Update evidence node
        conn.execute(
            text("""
                UPDATE evidence_nodes
                SET verification_status = 'REJECTED',
                    reviewed_at = CURRENT_TIMESTAMP
                WHERE id = :id
            """),
            {"id": evidence_id},
        )

        # Log telemetry audit record
        active_run_id = _ensure_workflow_run(conn, x_run_id)
        _log_telemetry_decision(
            conn=conn,
            run_id=active_run_id,
            action="REJECTED",
            evidence_id=evidence_id,
            timestamp=now_iso,
        )

    # Sync in-memory store if cached
    if evidence_id in vault_store._evidence_nodes:
        vault_store._evidence_nodes[evidence_id].verification_status = VerificationStatus.REJECTED

    logger.info("evidence_rejected_by_user", evidence_id=evidence_id)
    return ReviewActionResponse(
        evidence_id=evidence_id,
        action="REJECTED",
        verification_status="REJECTED",
        reviewed_at=now_iso,
    )
