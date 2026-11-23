"""
events.py — CareerForge AI
Schema: WorkflowRun, WorkflowEvent, StageStatus, EventType, WorkflowState.

Events are the real-time heartbeat of the system.
Every stage emits typed events that are:
  1. Persisted to the agent_telemetry_logs SQLite table.
  2. Streamed to connected clients via WebSocket / SSE.
  3. Consumed by the 2D DAG and 3D voxel workspace to drive visual state.

Critical rule: The frontend MUST NOT infer workflow completion from
animation timing or absence of events. It must wait for an explicit
STAGE_COMPLETED or WORKFLOW_COMPLETED event from the backend.

PII rule: WorkflowEvent payloads MUST NEVER contain document content,
extracted text, personal names, emails, or any career data.
They carry only IDs, counts, durations, and status codes.

Dependency graph position: NO internal schema imports (standalone).
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class WorkflowState(str, Enum):
    """
    The state of the entire workflow run.
    Maps directly to node colors in the 2D DAG and 3D agent workspace.

    State machine transitions are defined in core/state_machine.py.
    Invalid transitions raise TransitionError.
    """

    IDLE = "idle"
    INGESTING = "ingesting"
    EXTRACTING = "extracting"
    CURATING = "curating"
    AWAITING_REVIEW = "awaiting_review"         # HITL Checkpoint 1
    JOB_PARSING = "job_parsing"
    MATCHING = "matching"
    DRAFTING = "drafting"
    VALIDATING = "validating"
    AWAITING_APPROVAL = "awaiting_approval"     # HITL Checkpoint 2
    COMPILING = "compiling"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"
    CANCELLED = "cancelled"


TERMINAL_WORKFLOW_STATES: frozenset[WorkflowState] = frozenset({
    WorkflowState.COMPLETED,
    WorkflowState.FAILED,
    WorkflowState.ROLLED_BACK,
    WorkflowState.CANCELLED,
})


class EventType(str, Enum):
    """
    The type of event emitted by the orchestrator or a specialist service.

    Naming convention:
        WORKFLOW_* — events about the entire workflow run lifecycle.
        STAGE_*    — events about one specific stage within a workflow.
        HITL_*     — events that require human interaction to proceed.
        GUARDRAIL_* — events emitted by pre/in/post-flight safety checks.
        SYSTEM_*   — infrastructure events (model loaded, DB connected, etc.).
    """

    # Workflow lifecycle
    WORKFLOW_STARTED = "workflow_started"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_FAILED = "workflow_failed"
    WORKFLOW_CANCELLED = "workflow_cancelled"
    WORKFLOW_ROLLED_BACK = "workflow_rolled_back"

    # Stage lifecycle
    STAGE_STARTED = "stage_started"
    STAGE_PROGRESS = "stage_progress"           # Incremental progress within a stage
    STAGE_COMPLETED = "stage_completed"
    STAGE_FAILED = "stage_failed"
    STAGE_RETRYING = "stage_retrying"           # Validation failed; re-drafting

    # Human-in-the-loop events
    HITL_REVIEW_REQUIRED = "hitl_review_required"       # Checkpoint 1: profile facts
    HITL_APPROVAL_REQUIRED = "hitl_approval_required"   # Checkpoint 2: document approval
    HITL_REVIEW_COMPLETED = "hitl_review_completed"
    HITL_APPROVAL_COMPLETED = "hitl_approval_completed"

    # Guardrail events
    GUARDRAIL_INJECTION_DETECTED = "guardrail_injection_detected"
    GUARDRAIL_FILE_REJECTED = "guardrail_file_rejected"
    GUARDRAIL_ENTAILMENT_FAILED = "guardrail_entailment_failed"
    GUARDRAIL_ENTAILMENT_PASSED = "guardrail_entailment_passed"
    GUARDRAIL_ATS_WARNING = "guardrail_ats_warning"
    GUARDRAIL_ATS_PASSED = "guardrail_ats_passed"
    GUARDRAIL_PII_REDACTED = "guardrail_pii_redacted"

    # System events
    SYSTEM_MODEL_LOADED = "system_model_loaded"
    SYSTEM_MODEL_HEALTH_CHECK = "system_model_health_check"
    SYSTEM_DB_CONNECTED = "system_db_connected"
    SYSTEM_CIRCUIT_BREAKER_TRIPPED = "system_circuit_breaker_tripped"


class StageId(str, Enum):
    """
    Canonical identifier for each workflow stage.
    Maps to agent station names in the 3D workspace and DAG node IDs in the 2D view.
    """

    INGESTION = "ingestion"
    EXTRACTION = "extraction"
    PROFILE_CURATION = "profile_curation"
    PROFILE_REVIEW = "profile_review"           # HITL Stage
    JOB_PARSING = "job_parsing"
    HYBRID_MATCHING = "hybrid_matching"
    RESUME_DRAFTING = "resume_drafting"
    COVER_LETTER_DRAFTING = "cover_letter_drafting"
    ENTAILMENT_VALIDATION = "entailment_validation"
    ATS_LINTING = "ats_linting"
    DOCUMENT_APPROVAL = "document_approval"     # HITL Stage
    TYPST_COMPILATION = "typst_compilation"
    VAULT_COMMIT = "vault_commit"
    LINKEDIN_GENERATION = "linkedin_generation"
    PORTFOLIO_GENERATION = "portfolio_generation"


class StageStatus(str, Enum):
    """The rendering state of a stage node in the DAG and 3D workspace."""

    IDLE = "idle"               # Gray — not started
    ACTIVE = "active"           # Yellow pulse — currently executing
    WAITING_INPUT = "waiting_input"  # Orange — HITL checkpoint, needs user action
    COMPLETED = "completed"     # Green checkmark
    FAILED = "failed"           # Red — error; see error_details in event
    RETRYING = "retrying"       # Yellow pulse + retry counter


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class WorkflowRun(BaseModel):
    """
    A single execution of a workflow (e.g., one resume generation run).
    Created when a user triggers any workflow from the GUI or CLI.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^RUN-\d{4}-\d{4}$")
    workflow_type: str = Field(
        pattern=r"^(profile_build|job_analysis|matching|resume_generation|cover_letter_generation|linkedin_generation|portfolio_generation)$",
    )
    trigger_source: str = Field(
        pattern=r"^(gui|cli|api)$",
        description="What initiated this run.",
    )
    state: WorkflowState = WorkflowState.IDLE
    profile_id: str | None = None
    job_id: str | None = None
    source_doc_id: str | None = None
    artifact_id: str | None = Field(
        default=None,
        description="The final artifact produced (ResumePayload.id, DocumentVersion.id, etc.).",
    )
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int | None = Field(default=None, ge=0)
    total_llm_tokens: int = Field(default=0, ge=0)
    retry_count: int = Field(default=0, ge=0)
    error_code: str | None = Field(default=None, max_length=100)
    error_message: str | None = Field(
        default=None,
        max_length=500,
        description="Human-readable error. Must NOT contain document content or PII.",
    )

    @property
    def is_terminal(self) -> bool:
        return self.state in TERMINAL_WORKFLOW_STATES


class WorkflowEvent(BaseModel):
    """
    A single event emitted during workflow execution.
    Streamed over WebSocket; persisted to agent_telemetry_logs.

    PII constraint: The `metadata` dict must NEVER contain:
        - Raw extracted text
        - Personal names, emails, phone numbers, addresses
        - Resume content, project descriptions
        - Any career document content

    Permitted in metadata: IDs, counts, percentages, durations,
    model names, stage names, error codes, token counts.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^EVT-\d{4}-\d{6}$")
    run_id: str = Field(pattern=r"^RUN-\d{4}-\d{4}$")
    event_type: EventType
    stage_id: StageId | None = None
    stage_status: StageStatus | None = None
    sequence_number: int = Field(
        ge=1,
        description="Monotonically increasing within a run. Used to order events on reconnect.",
    )
    progress_pct: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Stage completion percentage for progress bar rendering.",
    )
    items_processed: int | None = Field(default=None, ge=0)
    items_total: int | None = Field(default=None, ge=0)
    duration_ms: int | None = Field(
        default=None,
        ge=0,
        description="Time since stage started (for STAGE_PROGRESS) or stage total (for STAGE_COMPLETED).",
    )
    llm_tokens_this_call: int | None = Field(default=None, ge=0)
    retry_number: int | None = Field(default=None, ge=0)
    max_retries: int | None = Field(default=None, ge=0)
    error_code: str | None = Field(default=None, max_length=100)
    error_message: str | None = Field(
        default=None,
        max_length=500,
        description="Safe error description. No document content.",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Additional structured context. "
            "MUST NOT contain document content, raw text, or PII. "
            "Permitted: IDs, counts, model names, scores, durations."
        ),
    )
    emitted_at: datetime

    @model_validator(mode="after")
    def validate_metadata_no_pii_keys(self) -> "WorkflowEvent":
        """
        Reject events where metadata keys suggest PII content.
        This is a best-effort heuristic; the PII scrubber runs separately.
        """
        forbidden_keys = {
            "email", "phone", "address", "name", "resume_text", "raw_text",
            "excerpt", "document_content", "cover_letter_text", "full_text",
            "first_name", "last_name", "social_security", "aadhaar",
        }
        offending = forbidden_keys.intersection(self.metadata.keys())
        if offending:
            raise ValueError(
                f"WorkflowEvent metadata contains forbidden PII-related keys: {offending}. "
                "Events must not carry document content or personal data."
            )
        return self


class WorkflowEventBatch(BaseModel):
    """
    A batch of events sent to a reconnecting WebSocket client to replay missed events.
    Events are ordered by sequence_number ascending.
    """

    model_config = ConfigDict(strict=True)

    run_id: str
    events: list[WorkflowEvent] = Field(
        description="Events ordered by sequence_number ascending.",
    )
    total_events_in_run: int = Field(ge=0)
    last_sequence_number: int = Field(ge=0)
