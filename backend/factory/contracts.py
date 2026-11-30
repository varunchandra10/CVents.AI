"""
contracts.py — CVents.AI 4-Agent Resume Factory Contracts
Shared Finite State Machine states, typed Result/Error envelopes, and
inter-agent Pydantic data contracts (Agent-1 -> Agent-2 -> Agent-3 -> Agent-4).
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Generic, List, Optional, Set, TypeVar
import uuid

from pydantic import BaseModel, ConfigDict, Field


T = TypeVar("T")


class FactoryState(str, Enum):
    """Finite State Machine states for a single resume-factory session."""

    INGESTING = "INGESTING"
    AWAITING_JD_CLARIFICATION = "AWAITING_JD_CLARIFICATION"
    RETRIEVING = "RETRIEVING"
    BUILDING_DOCX = "BUILDING_DOCX"
    SCORING_ATS = "SCORING_ATS"
    AWAITING_ATS_FEEDBACK = "AWAITING_ATS_FEEDBACK"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


ALLOWED_TRANSITIONS: Dict[FactoryState, Set[FactoryState]] = {
    FactoryState.INGESTING: {
        FactoryState.AWAITING_JD_CLARIFICATION,
        FactoryState.RETRIEVING,
        FactoryState.FAILED,
    },
    FactoryState.AWAITING_JD_CLARIFICATION: {
        FactoryState.RETRIEVING,
        FactoryState.FAILED,
    },
    FactoryState.RETRIEVING: {
        FactoryState.BUILDING_DOCX,
        FactoryState.FAILED,
    },
    FactoryState.BUILDING_DOCX: {
        FactoryState.SCORING_ATS,
        FactoryState.FAILED,
    },
    FactoryState.SCORING_ATS: {
        FactoryState.AWAITING_ATS_FEEDBACK,
        FactoryState.COMPLETED,
        FactoryState.FAILED,
    },
    FactoryState.AWAITING_ATS_FEEDBACK: {
        FactoryState.BUILDING_DOCX,
        FactoryState.COMPLETED,
        FactoryState.FAILED,
    },
    FactoryState.COMPLETED: set(),
    FactoryState.FAILED: set(),
}


class InvalidTransitionError(ValueError):
    """Raised when an invalid FSM state transition is attempted."""

    def __init__(self, current: FactoryState, target: FactoryState) -> None:
        self.current = current
        self.target = target
        super().__init__(f"Invalid factory state transition: {current.value} -> {target.value}")


class AgentResult(BaseModel, Generic[T]):
    """
    Typed Result / Error envelope returned by every agent in the factory.
    Prevents unhandled exceptions from leaking across agent boundaries or to the UI.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    ok: bool
    data: Optional[T] = None
    error_code: Optional[str] = None
    recoverable: bool = True
    user_message: str = ""
    warnings: List[str] = Field(default_factory=list)

    @classmethod
    def success(
        cls,
        data: T,
        user_message: str = "",
        warnings: Optional[List[str]] = None,
    ) -> "AgentResult[T]":
        return cls(
            ok=True,
            data=data,
            error_code=None,
            recoverable=True,
            user_message=user_message,
            warnings=warnings or [],
        )

    @classmethod
    def failure(
        cls,
        error_code: str,
        user_message: str,
        recoverable: bool = True,
        warnings: Optional[List[str]] = None,
    ) -> "AgentResult[T]":
        return cls(
            ok=False,
            data=None,
            error_code=error_code,
            recoverable=recoverable,
            user_message=user_message,
            warnings=warnings or [],
        )


class ClarificationQuestion(BaseModel):
    """Interactive question raised by Agent-1 (JD intake) or Agent-4 (ATS < 90% gap review)."""

    id: str
    agent: str = Field(description="Originating agent, e.g., 'agent-1' or 'agent-4'")
    field: str = Field(description="Target field or skill key")
    prompt: str = Field(description="Human-friendly question shown to the user")
    required: bool = True
    suggested_default: Optional[str] = None
    options: List[str] = Field(default_factory=list)
    context: Optional[str] = None


class IngestedJD(BaseModel):
    """
    Immutable, sanitized, clarified Job Description contract produced by Agent-1 (ingest.py)
    and consumed by Agent-2, Agent-3, and Agent-4.
    """

    raw_text: str
    sanitized_text: str
    role_title: str
    company_name: str
    seniority: str = "Mid-Senior"
    engineering_domain: str = "Backend"
    must_have_skills: List[str] = Field(default_factory=list)
    nice_to_have_skills: List[str] = Field(default_factory=list)
    ats_keyword_phrases: List[str] = Field(default_factory=list)
    inferred_team_context: str = ""
    source_filename: Optional[str] = None
    clarified: bool = False
    warnings: List[str] = Field(default_factory=list)


class RetrievedProject(BaseModel):
    """A candidate project selected from the Markdown vault with relevance metadata."""

    id: str
    title: str
    role: Optional[str] = None
    date_range: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)
    bullets: List[str] = Field(default_factory=list)
    provenance_file: Optional[str] = None
    relevance_score: float = 0.0


class RetrievedContext(BaseModel):
    """Output contract from Agent-2 (MD Vault Retriever)."""

    candidate_name: str
    candidate_email: str
    candidate_phone: Optional[str] = None
    candidate_location: Optional[str] = None
    github_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    orcid_url: Optional[str] = None
    education: List[Dict[str, Any]] = Field(default_factory=list)
    matched_projects: List[RetrievedProject] = Field(default_factory=list)
    matched_skills: List[str] = Field(default_factory=list)
    missing_from_vault: List[str] = Field(default_factory=list)
    all_vault_skills: List[str] = Field(default_factory=list)


class BuildArtifact(BaseModel):
    """Output contract from Agent-3 (Word DOCX Builder)."""

    docx_path: str
    pdf_path: Optional[str] = None
    markdown_path: Optional[str] = None
    iteration: int = 1
    xml_clean: bool = True
    warnings: List[str] = Field(default_factory=list)


class AtsReviewResult(BaseModel):
    """Output contract from Agent-4 (ATS Scorer & Personalized Gap Reviewer)."""

    ats_score: float = Field(ge=0.0, le=100.0)
    passed_threshold: bool = Field(description="True when ats_score >= 90.0")
    matched_skills: List[str] = Field(default_factory=list)
    missing_must_have: List[str] = Field(default_factory=list)
    missing_nice_to_have: List[str] = Field(default_factory=list)
    missing_ats_phrases: List[str] = Field(default_factory=list)
    personalized_questions: List[ClarificationQuestion] = Field(default_factory=list)
    report_markdown: str = ""


class FactorySession(BaseModel):
    """Stateful session tracked across the 4-agent pipeline."""

    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    state: FactoryState = FactoryState.INGESTING
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    ingested_jd: Optional[IngestedJD] = None
    clarification_questions: List[ClarificationQuestion] = Field(default_factory=list)
    retrieved_context: Optional[RetrievedContext] = None
    build_artifact: Optional[BuildArtifact] = None
    ats_review: Optional[AtsReviewResult] = None
    user_approved_skills: List[str] = Field(default_factory=list)
    user_notes: Dict[str, str] = Field(default_factory=dict)
    loop_count: int = 0
    max_loops: int = 3
    include_cover_letter: bool = False
    error_code: Optional[str] = None
    error_message: Optional[str] = None

    def transition_to(self, next_state: FactoryState) -> None:
        """Validates and applies an FSM state transition."""
        allowed = ALLOWED_TRANSITIONS.get(self.state, set())
        if next_state not in allowed:
            raise InvalidTransitionError(self.state, next_state)
        self.state = next_state
        self.updated_at = datetime.now(timezone.utc).isoformat()
