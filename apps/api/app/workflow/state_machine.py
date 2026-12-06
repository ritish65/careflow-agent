from app.core.errors import ConflictError
from app.core.metrics import WORKFLOW_TRANSITIONS
from app.workflow.states import ALLOWED_TRANSITIONS, WorkflowStatus


def normalize_status(status: str | WorkflowStatus) -> WorkflowStatus:
    return status if isinstance(status, WorkflowStatus) else WorkflowStatus(status)


def can_transition(
    from_status: str | WorkflowStatus,
    to_status: str | WorkflowStatus,
    *,
    approval_status: str | None = None,
) -> bool:
    source = normalize_status(from_status)
    target = normalize_status(to_status)
    if target not in ALLOWED_TRANSITIONS[source]:
        return False
    requires_approval = target in {WorkflowStatus.APPROVED, WorkflowStatus.EXECUTING}
    return not requires_approval or approval_status == "approved"


def assert_transition(
    from_status: str | WorkflowStatus,
    to_status: str | WorkflowStatus,
    *,
    approval_status: str | None = None,
) -> None:
    if not can_transition(from_status, to_status, approval_status=approval_status):
        raise ConflictError(
            "Invalid workflow state transition",
            {
                "from_status": str(normalize_status(from_status)),
                "to_status": str(normalize_status(to_status)),
                "approval_status": approval_status,
            },
        )


def transition_workflow(
    workflow,
    to_status: WorkflowStatus,
    *,
    audit,
    actor_type: str,
    actor_id: str,
    reason: str | None = None,
) -> None:
    approval_status = workflow.state.get("approval", {}).get("status")
    assert_transition(workflow.status, to_status, approval_status=approval_status)
    source = workflow.status
    workflow.status = str(to_status)
    workflow.state["status"] = str(to_status)
    workflow.version += 1
    WORKFLOW_TRANSITIONS.labels(
        workflow_type=workflow.workflow_type,
        from_status=source,
        to_status=str(to_status),
    ).inc()
    audit.record(
        tenant_id=workflow.tenant_id,
        workflow_id=workflow.id,
        event_type="state_transition",
        actor_type=actor_type,
        actor_id=actor_id,
        payload={"from_status": source, "to_status": str(to_status), "reason": reason},
    )
