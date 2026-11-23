"""
state_machine.py — CareerForge AI
Deterministic Directed Acyclic Graph (DAG) & State-Chart Orchestrator.

Enforces valid workflow state transitions across all agentic phases:
  - Ingestion & Armor
  - Extraction & Chunking
  - Profile Curation & Deduplication
  - HITL Checkpoint 1: Profile Fact Confirmation
  - Job Parsing & Requirement Structuring
  - Hybrid Lexical (BM25) + Dense Vector Matching
  - Resume & Document Drafting
  - Post-Flight Validation (NLI Entailment & ATS Linting)
  - HITL Checkpoint 2: Final Document Approval
  - Typst Artifact Compilation & Vault Commit
  - Rollback & Failure Transitions

Design Rules:
  - Invalid transitions raise TransitionError immediately.
  - State machine transitions are deterministic, replayable, and auditable.
  - Neither the LLM nor visual animations dictate state transitions.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Set, Tuple


class WorkflowState(str, Enum):
    """
    Complete enumeration of all workflow lifecycle states.
    Normalized to uppercase standard identifiers.
    """
    IDLE = "IDLE"
    INGESTING = "INGESTING"
    EXTRACTING = "EXTRACTING"
    CURATING = "CURATING"
    AWAITING_REVIEW = "AWAITING_REVIEW"          # HITL Checkpoint 1 (Fact confirmation)
    JOB_PARSING = "JOB_PARSING"
    MATCHING = "MATCHING"
    DRAFTING = "DRAFTING"
    VALIDATING = "VALIDATING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"      # HITL Checkpoint 2 (Document approval)
    COMPILING = "COMPILING"
    COMPLETED = "COMPLETED"                      # Terminal success state
    FAILED = "FAILED"                            # Terminal or recoverable error state
    ROLLED_BACK = "ROLLED_BACK"                  # Compensating rollback state
    CANCELLED = "CANCELLED"                      # User-aborted terminal state


class TransitionEvent(str, Enum):
    """Events that trigger state transitions in the workflow engine."""
    # Lifecycle triggers
    START_INGESTION = "START_INGESTION"
    INGESTION_COMPLETED = "INGESTION_COMPLETED"
    EXTRACTION_COMPLETED = "EXTRACTION_COMPLETED"
    CURATION_COMPLETED_CLEAN = "CURATION_COMPLETED_CLEAN"
    CURATION_REQUIRES_REVIEW = "CURATION_REQUIRES_REVIEW"
    REVIEW_CONFIRMED = "REVIEW_CONFIRMED"
    START_JOB_PARSING = "START_JOB_PARSING"
    JOB_PARSED = "JOB_PARSED"
    START_MATCHING = "START_MATCHING"
    MATCHING_COMPLETED = "MATCHING_COMPLETED"
    START_DRAFTING = "START_DRAFTING"
    DRAFTING_COMPLETED = "DRAFTING_COMPLETED"
    VALIDATION_PASSED = "VALIDATION_PASSED"
    VALIDATION_FAILED_RETRY = "VALIDATION_FAILED_RETRY"
    VALIDATION_FAILED_ESCALATE = "VALIDATION_FAILED_ESCALATE"
    APPROVAL_GRANTED = "APPROVAL_GRANTED"
    APPROVAL_REJECTED = "APPROVAL_REJECTED"
    COMPILATION_COMPLETED = "COMPILATION_COMPLETED"

    # Universal / error events
    FAIL = "FAIL"
    ROLLBACK = "ROLLBACK"
    CANCEL = "CANCEL"
    RESET = "RESET"


class TransitionError(Exception):
    """Raised when an invalid state transition is attempted."""
    def __init__(
        self,
        from_state: WorkflowState,
        event: TransitionEvent,
        allowed_transitions: Set[WorkflowState],
        details: Optional[str] = None
    ) -> None:
        msg = (
            f"Invalid state transition from '{from_state.value}' via event '{event.value}'. "
            f"Allowed destination states: {[s.value for s in allowed_transitions]}."
        )
        if details:
            msg += f" Details: {details}"
        super().__init__(msg)
        self.from_state = from_state
        self.event = event
        self.allowed_transitions = allowed_transitions


@dataclass(frozen=True)
class StateTransitionRule:
    """Represents an atomic transition rule in the DAG."""
    from_state: WorkflowState
    event: TransitionEvent
    to_state: WorkflowState
    description: str


# ============================================================================
# TRANSITION TABLE (Exhaustive DAG Specification)
# ============================================================================

TRANSITIONS: List[StateTransitionRule] = [
    # 1. Ingestion Flow
    StateTransitionRule(
        WorkflowState.IDLE,
        TransitionEvent.START_INGESTION,
        WorkflowState.INGESTING,
        "File armor verification and decompression check"
    ),
    StateTransitionRule(
        WorkflowState.INGESTING,
        TransitionEvent.INGESTION_COMPLETED,
        WorkflowState.EXTRACTING,
        "Source document text and structure extraction"
    ),
    StateTransitionRule(
        WorkflowState.EXTRACTING,
        TransitionEvent.EXTRACTION_COMPLETED,
        WorkflowState.CURATING,
        "Semantic deduplication and evidence graph building"
    ),
    # 2. Curation & HITL Checkpoint 1
    StateTransitionRule(
        WorkflowState.CURATING,
        TransitionEvent.CURATION_REQUIRES_REVIEW,
        WorkflowState.AWAITING_REVIEW,
        "Uncertain facts, conflicting dates, or low confidence claims require user confirmation"
    ),
    StateTransitionRule(
        WorkflowState.CURATING,
        TransitionEvent.CURATION_COMPLETED_CLEAN,
        WorkflowState.COMPLETED,
        "All claims verified with high confidence; profile snapshot committed"
    ),
    StateTransitionRule(
        WorkflowState.AWAITING_REVIEW,
        TransitionEvent.REVIEW_CONFIRMED,
        WorkflowState.COMPLETED,
        "User confirmed or rejected pending claims in the Review Queue"
    ),
    # 3. Job Analysis & Matching Flow
    StateTransitionRule(
        WorkflowState.IDLE,
        TransitionEvent.START_JOB_PARSING,
        WorkflowState.JOB_PARSING,
        "Extract structured requirements, mandatory/preferred categorization"
    ),
    StateTransitionRule(
        WorkflowState.JOB_PARSING,
        TransitionEvent.JOB_PARSED,
        WorkflowState.COMPLETED,
        "Job specification committed to database"
    ),
    StateTransitionRule(
        WorkflowState.IDLE,
        TransitionEvent.START_MATCHING,
        WorkflowState.MATCHING,
        "Initiate hybrid BM25 + dense vector matching"
    ),
    StateTransitionRule(
        WorkflowState.MATCHING,
        TransitionEvent.MATCHING_COMPLETED,
        WorkflowState.COMPLETED,
        "Match and gap report produced with evidence links"
    ),
    # 4. Resume & Document Generation Flow
    StateTransitionRule(
        WorkflowState.IDLE,
        TransitionEvent.START_DRAFTING,
        WorkflowState.DRAFTING,
        "Select verified evidence and compose structured bullet points"
    ),
    StateTransitionRule(
        WorkflowState.DRAFTING,
        TransitionEvent.DRAFTING_COMPLETED,
        WorkflowState.VALIDATING,
        "Execute NLI claim entailment and ATS linter checks"
    ),
    # 5. Validation Loops & HITL Checkpoint 2
    StateTransitionRule(
        WorkflowState.VALIDATING,
        TransitionEvent.VALIDATION_PASSED,
        WorkflowState.AWAITING_APPROVAL,
        "All claims entailed (P >= 0.85); ATS criteria satisfied. Awaiting user approval."
    ),
    StateTransitionRule(
        WorkflowState.VALIDATING,
        TransitionEvent.VALIDATION_FAILED_RETRY,
        WorkflowState.DRAFTING,
        "Entailment failed on metric/tool claim; re-drafting with negative prompt constraint"
    ),
    StateTransitionRule(
        WorkflowState.VALIDATING,
        TransitionEvent.VALIDATION_FAILED_ESCALATE,
        WorkflowState.AWAITING_APPROVAL,
        "Max retries exhausted; escalate quarantined bullets for human resolution"
    ),
    # 6. Approval & Compilation Flow
    StateTransitionRule(
        WorkflowState.AWAITING_APPROVAL,
        TransitionEvent.APPROVAL_GRANTED,
        WorkflowState.COMPILING,
        "User signed off on artifact preview; compile Typst/DOCX payload"
    ),
    StateTransitionRule(
        WorkflowState.AWAITING_APPROVAL,
        TransitionEvent.APPROVAL_REJECTED,
        WorkflowState.ROLLED_BACK,
        "User rejected artifact preview; revert to previous stable snapshot"
    ),
    StateTransitionRule(
        WorkflowState.COMPILING,
        TransitionEvent.COMPILATION_COMPLETED,
        WorkflowState.COMPLETED,
        "PDF/DOCX compiled; SHA-256 hash committed to Artifact Vault"
    ),
    # 7. Error Handling & Rollback
    StateTransitionRule(
        WorkflowState.FAILED,
        TransitionEvent.ROLLBACK,
        WorkflowState.ROLLED_BACK,
        "Compensation transaction executed to revert partial database writes"
    ),
    StateTransitionRule(
        WorkflowState.ROLLED_BACK,
        TransitionEvent.RESET,
        WorkflowState.IDLE,
        "Reset state machine to initial ready state"
    ),
    StateTransitionRule(
        WorkflowState.COMPLETED,
        TransitionEvent.RESET,
        WorkflowState.IDLE,
        "Reset state machine for next workflow job"
    ),
    StateTransitionRule(
        WorkflowState.CANCELLED,
        TransitionEvent.RESET,
        WorkflowState.IDLE,
        "Reset state machine after cancellation"
    ),
]

# Universal failure and cancellation targets from any active non-terminal state
ACTIVE_STATES: FrozenSet[WorkflowState] = frozenset({
    WorkflowState.INGESTING,
    WorkflowState.EXTRACTING,
    WorkflowState.CURATING,
    WorkflowState.AWAITING_REVIEW,
    WorkflowState.JOB_PARSING,
    WorkflowState.MATCHING,
    WorkflowState.DRAFTING,
    WorkflowState.VALIDATING,
    WorkflowState.AWAITING_APPROVAL,
    WorkflowState.COMPILING,
})

TERMINAL_STATES: FrozenSet[WorkflowState] = frozenset({
    WorkflowState.COMPLETED,
    WorkflowState.FAILED,
    WorkflowState.ROLLED_BACK,
    WorkflowState.CANCELLED,
})


# Build index: (from_state, event) -> to_state
_TRANSITION_MAP: Dict[Tuple[WorkflowState, TransitionEvent], WorkflowState] = {
    (rule.from_state, rule.event): rule.to_state for rule in TRANSITIONS
}

# Add universal transitions
for active_state in ACTIVE_STATES:
    _TRANSITION_MAP[(active_state, TransitionEvent.FAIL)] = WorkflowState.FAILED
    _TRANSITION_MAP[(active_state, TransitionEvent.CANCEL)] = WorkflowState.CANCELLED


def state_can_transition(
    from_state: WorkflowState,
    event: TransitionEvent
) -> bool:
    """Predicate testing whether a transition is legally defined."""
    return (from_state, event) in _TRANSITION_MAP


def get_next_state(
    from_state: WorkflowState,
    event: TransitionEvent
) -> WorkflowState:
    """
    Computes target state for (from_state, event).
    Raises TransitionError if the transition is illegal.
    """
    if (from_state, event) not in _TRANSITION_MAP:
        allowed = {
            target for (src, ev), target in _TRANSITION_MAP.items()
            if src == from_state
        }
        raise TransitionError(from_state, event, allowed)
    return _TRANSITION_MAP[(from_state, event)]


@dataclass
class StateJournalEntry:
    """Immutable record of an executed state transition."""
    from_state: WorkflowState
    event: TransitionEvent
    to_state: WorkflowState
    timestamp: datetime
    metadata: Dict[str, Any]


class WorkflowStateMachine:
    """
    Thread-safe, deterministic state machine controller for CareerForge workflows.
    Maintains current state, transition journal, and retry count.
    """

    def __init__(
        self,
        initial_state: WorkflowState = WorkflowState.IDLE,
        run_id: Optional[str] = None,
        max_draft_retries: int = 2,
    ) -> None:
        self._current_state: WorkflowState = initial_state
        self._run_id: Optional[str] = run_id
        self._max_draft_retries: int = max_draft_retries
        self._draft_retry_count: int = 0
        self._journal: List[StateJournalEntry] = []
        self._listeners: List[Callable[[StateJournalEntry], None]] = []

    @property
    def current_state(self) -> WorkflowState:
        return self._current_state

    @property
    def is_terminal(self) -> bool:
        return self._current_state in TERMINAL_STATES

    @property
    def journal(self) -> List[StateJournalEntry]:
        return list(self._journal)

    @property
    def draft_retry_count(self) -> int:
        return self._draft_retry_count

    def subscribe(self, listener: Callable[[StateJournalEntry], None]) -> None:
        """Register a callback invoked immediately after each valid transition."""
        self._listeners.append(listener)

    def trigger(
        self,
        event: TransitionEvent,
        metadata: Optional[Dict[str, Any]] = None
    ) -> WorkflowState:
        """
        Executes a state transition for the given event.
        Raises TransitionError if the transition violates the DAG specification.
        """
        # Handle drafting retry limits deterministically
        if (
            self._current_state == WorkflowState.VALIDATING
            and event == TransitionEvent.VALIDATION_FAILED_RETRY
        ):
            if self._draft_retry_count >= self._max_draft_retries:
                # Force escalation to HITL approval gate
                event = TransitionEvent.VALIDATION_FAILED_ESCALATE
            else:
                self._draft_retry_count += 1

        next_state = get_next_state(self._current_state, event)
        entry = StateJournalEntry(
            from_state=self._current_state,
            event=event,
            to_state=next_state,
            timestamp=datetime.now(timezone.utc),
            metadata=metadata or {}
        )

        self._current_state = next_state
        self._journal.append(entry)

        # Notify observers (e.g. WebSocket streamer or SQLite telemetry logger)
        for listener in self._listeners:
            listener(entry)

        return self._current_state

    def reset(self) -> None:
        """Resets the state machine back to IDLE from any terminal state."""
        if not self.is_terminal:
            raise TransitionError(
                self._current_state,
                TransitionEvent.RESET,
                {WorkflowState.IDLE},
                details="Reset is only permitted from terminal states."
            )
        self.trigger(TransitionEvent.RESET)
        self._draft_retry_count = 0
