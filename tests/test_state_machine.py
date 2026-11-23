"""
test_state_machine.py — Unit Tests for CareerForge Workflow State Machine
Acceptance Gate 0.4 Verification.
"""

import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.core.state_machine import (
    ACTIVE_STATES,
    TERMINAL_STATES,
    TransitionError,
    TransitionEvent,
    WorkflowState,
    WorkflowStateMachine,
    state_can_transition,
)


def test_happy_path_ingestion() -> None:
    sm = WorkflowStateMachine(initial_state=WorkflowState.IDLE)
    assert sm.current_state == WorkflowState.IDLE

    sm.trigger(TransitionEvent.START_INGESTION)
    assert sm.current_state == WorkflowState.INGESTING

    sm.trigger(TransitionEvent.INGESTION_COMPLETED)
    assert sm.current_state == WorkflowState.EXTRACTING

    sm.trigger(TransitionEvent.EXTRACTION_COMPLETED)
    assert sm.current_state == WorkflowState.CURATING

    sm.trigger(TransitionEvent.CURATION_REQUIRES_REVIEW)
    assert sm.current_state == WorkflowState.AWAITING_REVIEW

    sm.trigger(TransitionEvent.REVIEW_CONFIRMED)
    assert sm.current_state == WorkflowState.COMPLETED
    assert sm.is_terminal

    print("✓ test_happy_path_ingestion passed")


def test_generation_with_retry_and_approval() -> None:
    sm = WorkflowStateMachine(initial_state=WorkflowState.IDLE, max_draft_retries=2)

    # Start drafting
    sm.trigger(TransitionEvent.START_DRAFTING)
    assert sm.current_state == WorkflowState.DRAFTING

    # Drafting completed -> validating
    sm.trigger(TransitionEvent.DRAFTING_COMPLETED)
    assert sm.current_state == WorkflowState.VALIDATING

    # First validation fails (e.g. unverified metric) -> triggers retry loop
    sm.trigger(TransitionEvent.VALIDATION_FAILED_RETRY)
    assert sm.current_state == WorkflowState.DRAFTING
    assert sm.draft_retry_count == 1

    # Second draft iteration
    sm.trigger(TransitionEvent.DRAFTING_COMPLETED)
    assert sm.current_state == WorkflowState.VALIDATING

    # Second validation passes
    sm.trigger(TransitionEvent.VALIDATION_PASSED)
    assert sm.current_state == WorkflowState.AWAITING_APPROVAL

    # Human user reviews and approves
    sm.trigger(TransitionEvent.APPROVAL_GRANTED)
    assert sm.current_state == WorkflowState.COMPILING

    # Compilation completes
    sm.trigger(TransitionEvent.COMPILATION_COMPLETED)
    assert sm.current_state == WorkflowState.COMPLETED
    assert sm.is_terminal

    print("✓ test_generation_with_retry_and_approval passed")


def test_retry_exhaustion_escalates_to_human() -> None:
    # Set max retries to 1
    sm = WorkflowStateMachine(initial_state=WorkflowState.IDLE, max_draft_retries=1)

    sm.trigger(TransitionEvent.START_DRAFTING)
    sm.trigger(TransitionEvent.DRAFTING_COMPLETED)
    assert sm.current_state == WorkflowState.VALIDATING

    # Retry 1
    sm.trigger(TransitionEvent.VALIDATION_FAILED_RETRY)
    assert sm.current_state == WorkflowState.DRAFTING
    assert sm.draft_retry_count == 1

    sm.trigger(TransitionEvent.DRAFTING_COMPLETED)
    assert sm.current_state == WorkflowState.VALIDATING

    # Attempt Retry 2 -> Exceeds max_draft_retries (1) -> Must escalate to AWAITING_APPROVAL
    sm.trigger(TransitionEvent.VALIDATION_FAILED_RETRY)
    assert sm.current_state == WorkflowState.AWAITING_APPROVAL

    print("✓ test_retry_exhaustion_escalates_to_human passed")


def test_invalid_transitions_raise_error() -> None:
    sm = WorkflowStateMachine(initial_state=WorkflowState.IDLE)

    # Attempting to jump directly to COMPILING from IDLE is strictly forbidden
    try:
        sm.trigger(TransitionEvent.COMPILATION_COMPLETED)
        assert False, "Should have raised TransitionError"
    except TransitionError as e:
        assert e.from_state == WorkflowState.IDLE
        assert e.event == TransitionEvent.COMPILATION_COMPLETED
        print(f"✓ Properly caught illegal transition: {e}")

    # Attempting to bypass validation directly to APPROVAL_GRANTED from DRAFTING
    sm.trigger(TransitionEvent.START_DRAFTING)
    try:
        sm.trigger(TransitionEvent.APPROVAL_GRANTED)
        assert False, "Should have raised TransitionError"
    except TransitionError as e:
        assert e.from_state == WorkflowState.DRAFTING
        print(f"✓ Properly caught illegal transition: {e}")

    print("✓ test_invalid_transitions_raise_error passed")


def test_universal_fail_and_cancel() -> None:
    for state in ACTIVE_STATES:
        # Test FAIL from active state
        sm_fail = WorkflowStateMachine(initial_state=state)
        sm_fail.trigger(TransitionEvent.FAIL)
        assert sm_fail.current_state == WorkflowState.FAILED

        # Test CANCEL from active state
        sm_cancel = WorkflowStateMachine(initial_state=state)
        sm_cancel.trigger(TransitionEvent.CANCEL)
        assert sm_cancel.current_state == WorkflowState.CANCELLED

    print("✓ test_universal_fail_and_cancel passed across all active states")


def test_reset_behavior() -> None:
    sm = WorkflowStateMachine(initial_state=WorkflowState.IDLE)
    sm.trigger(TransitionEvent.START_INGESTION)

    # Cannot reset while active
    try:
        sm.reset()
        assert False, "Should have prevented reset from active state"
    except TransitionError:
        pass

    # Fail the workflow
    sm.trigger(TransitionEvent.FAIL)
    assert sm.current_state == WorkflowState.FAILED

    # Rollback then reset
    sm.trigger(TransitionEvent.ROLLBACK)
    assert sm.current_state == WorkflowState.ROLLED_BACK
    sm.reset()
    assert sm.current_state == WorkflowState.IDLE

    print("✓ test_reset_behavior passed")


if __name__ == "__main__":
    test_happy_path_ingestion()
    test_generation_with_retry_and_approval()
    test_retry_exhaustion_escalates_to_human()
    test_invalid_transitions_raise_error()
    test_universal_fail_and_cancel()
    test_reset_behavior()
    print("\n✓ ALL STATE MACHINE ACCEPTANCE TESTS PASSED!")
