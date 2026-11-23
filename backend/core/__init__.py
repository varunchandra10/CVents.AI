"""
backend/core package initialization.
"""

from backend.core.state_machine import (
    ACTIVE_STATES,
    TERMINAL_STATES,
    TRANSITIONS,
    StateJournalEntry,
    StateTransitionRule,
    TransitionError,
    TransitionEvent,
    WorkflowState,
    WorkflowStateMachine,
    get_next_state,
    state_can_transition,
)

__all__ = [
    "WorkflowState",
    "TransitionEvent",
    "TransitionError",
    "StateTransitionRule",
    "StateJournalEntry",
    "WorkflowStateMachine",
    "TRANSITIONS",
    "ACTIVE_STATES",
    "TERMINAL_STATES",
    "state_can_transition",
    "get_next_state",
]
