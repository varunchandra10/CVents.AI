"""
factory.py — CVents.AI FastAPI Factory Routes
Exposes stateful /api/factory endpoints for the 4-Agent Resume Factory:
  - POST /api/factory/ingest
  - POST /api/factory/{session_id}/clarify
  - POST /api/factory/{session_id}/ats-feedback
  - GET  /api/factory/{session_id}
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.api.routes.vault import get_vault_store
from backend.core.config import Settings, get_settings
from backend.core.logging import get_logger
from backend.factory.agent2_retriever import Agent2Retriever
from backend.factory.contracts import (
    AgentResult,
    AtsReviewResult,
    ClarificationQuestion,
    FactorySession,
    FactoryState,
    IngestedJD,
    InvalidTransitionError,
)
from backend.factory.orchestrator import FactoryOrchestrator

logger = get_logger("cvents.api.factory")

router = APIRouter(prefix="/api/factory", tags=["Factory"])

_ORCHESTRATOR: Optional[FactoryOrchestrator] = None


def get_factory_orchestrator(
    settings: Settings = Depends(get_settings),
) -> FactoryOrchestrator:
    """Dependency provider for the shared FactoryOrchestrator."""
    global _ORCHESTRATOR
    if _ORCHESTRATOR is None:
        vault_store = get_vault_store(settings)
        _ORCHESTRATOR = FactoryOrchestrator(
            agent2=Agent2Retriever(store=vault_store),
            output_dir=Path(settings.output_dir).resolve() if hasattr(settings, "output_dir") else Path("./output").resolve(),
            db_path=Path(settings.db_path),
            target_pages=2,
        )
    return _ORCHESTRATOR


def set_factory_orchestrator(orchestrator: Optional[FactoryOrchestrator]) -> None:
    """Allows tests to override or reset the shared FactoryOrchestrator."""
    global _ORCHESTRATOR
    _ORCHESTRATOR = orchestrator


# ==============================================================================
# Request & Response Schemas
# ==============================================================================


class FactoryIngestRequest(BaseModel):
    jd_text: str = Field(..., description="Raw Job Description text")
    source_filename: Optional[str] = None
    include_cover_letter: bool = False


class FactoryClarifyRequest(BaseModel):
    answers: Dict[str, Any] = Field(default_factory=dict)


class FactoryAtsFeedbackRequest(BaseModel):
    approved_skills: List[str] = Field(default_factory=list)
    notes: Dict[str, str] = Field(default_factory=dict)
    pass_as_is: bool = False


class FactorySessionResponse(BaseModel):
    session_id: str
    state: FactoryState
    ingested_jd: Optional[IngestedJD] = None
    clarification_questions: List[ClarificationQuestion] = Field(default_factory=list)
    ats_score: Optional[float] = None
    passed_threshold: Optional[bool] = None
    ats_review: Optional[AtsReviewResult] = None
    docx_path: Optional[str] = None
    pdf_path: Optional[str] = None
    markdown_path: Optional[str] = None
    loop_count: int = 0
    max_loops: int = 3
    warnings: List[str] = Field(default_factory=list)
    message: str = ""


def _to_response(
    session: FactorySession,
    message: str = "",
    warnings: Optional[List[str]] = None,
) -> FactorySessionResponse:
    merged_warnings: List[str] = []
    if session.ingested_jd:
        merged_warnings.extend(session.ingested_jd.warnings)
    if session.build_artifact:
        merged_warnings.extend(session.build_artifact.warnings)
    if warnings:
        merged_warnings.extend(warnings)
    dedup_warnings = list(dict.fromkeys(merged_warnings))

    return FactorySessionResponse(
        session_id=session.session_id,
        state=session.state,
        ingested_jd=session.ingested_jd,
        clarification_questions=session.clarification_questions,
        ats_score=session.ats_review.ats_score if session.ats_review else None,
        passed_threshold=session.ats_review.passed_threshold if session.ats_review else None,
        ats_review=session.ats_review,
        docx_path=session.build_artifact.docx_path if session.build_artifact else None,
        pdf_path=session.build_artifact.pdf_path if session.build_artifact else None,
        markdown_path=session.build_artifact.markdown_path if session.build_artifact else None,
        loop_count=session.loop_count,
        max_loops=session.max_loops,
        warnings=dedup_warnings,
        message=message,
    )


def _raise_for_failure(res: AgentResult[FactorySession]) -> None:
    code = res.error_code or "FACTORY_ERROR"
    detail = {
        "error_code": code,
        "message": res.user_message or "Factory operation failed.",
        "recoverable": res.recoverable,
        "warnings": res.warnings,
    }
    if code == "SESSION_NOT_FOUND":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
    if code in {"INVALID_STATE", "INVALID_STATE_TRANSITION"}:
        detail["error_code"] = "INVALID_STATE_TRANSITION"
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)
    if code in {
        "JD_INVALID_INPUT",
        "JD_INJECTION_DETECTED",
        "CLARIFICATION_INCOMPLETE",
        "VAULT_EMPTY",
    }:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
    raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=detail)


# ==============================================================================
# Endpoints
# ==============================================================================


@router.post("/ingest", response_model=FactorySessionResponse)
async def ingest_jd(
    req: FactoryIngestRequest,
    orchestrator: FactoryOrchestrator = Depends(get_factory_orchestrator),
) -> FactorySessionResponse:
    """Runs Agent-1 (ingest.py) and proceeds to Agent-2..4 if no JD clarification is needed."""
    try:
        res = await orchestrator.start_ingest(
            raw_jd=req.jd_text,
            source_filename=req.source_filename,
            include_cover_letter=req.include_cover_letter,
        )
    except InvalidTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error_code": "INVALID_STATE_TRANSITION", "message": str(exc), "recoverable": False},
        )
    except Exception as exc:
        logger.error("factory_ingest_unhandled_error", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error_code": "INTERNAL_FACTORY_ERROR", "message": str(exc), "recoverable": False},
        )

    if not res.ok or res.data is None:
        _raise_for_failure(res)
    return _to_response(res.data, message=res.user_message, warnings=res.warnings)


@router.post("/{session_id}/clarify", response_model=FactorySessionResponse)
def clarify_jd(
    session_id: str,
    req: FactoryClarifyRequest,
    orchestrator: FactoryOrchestrator = Depends(get_factory_orchestrator),
) -> FactorySessionResponse:
    """Submits Agent-1 clarification answers and runs Agent-2 -> Agent-3 -> Agent-4."""
    try:
        res = orchestrator.submit_jd_clarification(session_id=session_id, answers=req.answers)
    except InvalidTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error_code": "INVALID_STATE_TRANSITION", "message": str(exc), "recoverable": False},
        )
    except Exception as exc:
        logger.error("factory_clarify_unhandled_error", session_id=session_id, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error_code": "INTERNAL_FACTORY_ERROR", "message": str(exc), "recoverable": False},
        )

    if not res.ok or res.data is None:
        _raise_for_failure(res)
    return _to_response(res.data, message=res.user_message, warnings=res.warnings)


@router.post("/{session_id}/ats-feedback", response_model=FactorySessionResponse)
def submit_ats_feedback(
    session_id: str,
    req: FactoryAtsFeedbackRequest,
    orchestrator: FactoryOrchestrator = Depends(get_factory_orchestrator),
) -> FactorySessionResponse:
    """Submits Agent-4 (< 90%) personalized answers: loops back to Agent-3 or passes out as-is."""
    try:
        res = orchestrator.submit_ats_feedback(
            session_id=session_id,
            approved_skills=req.approved_skills,
            notes=req.notes,
            pass_as_is=req.pass_as_is,
        )
    except InvalidTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error_code": "INVALID_STATE_TRANSITION", "message": str(exc), "recoverable": False},
        )
    except Exception as exc:
        logger.error("factory_ats_feedback_unhandled_error", session_id=session_id, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error_code": "INTERNAL_FACTORY_ERROR", "message": str(exc), "recoverable": False},
        )

    if not res.ok or res.data is None:
        _raise_for_failure(res)
    return _to_response(res.data, message=res.user_message, warnings=res.warnings)


@router.get("/{session_id}", response_model=FactorySessionResponse)
def get_factory_session(
    session_id: str,
    orchestrator: FactoryOrchestrator = Depends(get_factory_orchestrator),
) -> FactorySessionResponse:
    """Returns current FSM state, ATS score, missing-items report, and generated file paths."""
    session = orchestrator.get_session(session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "SESSION_NOT_FOUND",
                "message": f"Factory session '{session_id}' was not found.",
                "recoverable": False,
            },
        )
    return _to_response(session, message=f"Session is in state {session.state.value}.")
