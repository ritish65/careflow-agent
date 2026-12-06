import pytest

from app.core.errors import ConflictError
from app.workflow.state_machine import assert_transition, can_transition
from app.workflow.states import WorkflowStatus


def test_happy_path_transitions_are_valid():
    path = [
        (WorkflowStatus.CREATED, WorkflowStatus.VALIDATING_INPUTS),
        (WorkflowStatus.VALIDATING_INPUTS, WorkflowStatus.RETRIEVING_POLICY),
        (WorkflowStatus.RETRIEVING_POLICY, WorkflowStatus.GATHERING_EVIDENCE),
        (WorkflowStatus.GATHERING_EVIDENCE, WorkflowStatus.DRAFTING),
        (WorkflowStatus.DRAFTING, WorkflowStatus.VERIFYING),
        (WorkflowStatus.VERIFYING, WorkflowStatus.AWAITING_HUMAN_REVIEW),
    ]
    for source, target in path:
        assert can_transition(source, target)


def test_invalid_transition_is_rejected():
    assert not can_transition(WorkflowStatus.CREATED, WorkflowStatus.COMPLETED)
    with pytest.raises(ConflictError):
        assert_transition(WorkflowStatus.CREATED, WorkflowStatus.COMPLETED)


def test_approval_gate_is_enforced_by_state_machine():
    assert not can_transition(
        WorkflowStatus.AWAITING_HUMAN_REVIEW,
        WorkflowStatus.APPROVED,
        approval_status="pending",
    )
    assert can_transition(
        WorkflowStatus.AWAITING_HUMAN_REVIEW,
        WorkflowStatus.APPROVED,
        approval_status="approved",
    )
    assert not can_transition(
        WorkflowStatus.APPROVED,
        WorkflowStatus.EXECUTING,
        approval_status="pending",
    )


def test_terminal_states_do_not_transition():
    assert not can_transition(WorkflowStatus.COMPLETED, WorkflowStatus.DRAFTING)
    assert not can_transition(WorkflowStatus.CANCELLED, WorkflowStatus.VALIDATING_INPUTS)
