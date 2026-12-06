import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import actor_from_user, get_current_user, require_roles
from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.db.models import Approval, IdempotencyKey, User, Workflow
from app.db.session import get_db
from app.schemas.workflow import (
    ApprovalDecisionRequest,
    ApprovalOut,
    PriorAuthPrepareRequest,
    WorkflowActionRequest,
    WorkflowCreate,
    WorkflowListResponse,
    WorkflowOut,
    WorkflowType,
)
from app.services.audit import AuditService
from app.workflow.orchestrator import WorkflowOrchestrator
from app.workflow.state_machine import transition_workflow
from app.workflow.states import WorkflowStatus

router = APIRouter(tags=["workflows"])


def workflow_response(workflow: Workflow) -> dict[str, Any]:
    return WorkflowOut.model_validate(workflow).model_dump(mode="json")


def require_workflow_write_role(user: User, workflow_type: str) -> None:
    if workflow_type == WorkflowType.PRIOR_AUTHORIZATION.value and user.role not in {
        "operations_admin",
        "care_coordinator",
    }:
        raise ConflictError(
            "Prior-auth workflow writes require care coordinator or operations administrator role"
        )
    if workflow_type == WorkflowType.CLAIM_DENIAL_ANALYSIS.value and user.role not in {
        "operations_admin",
        "claims_specialist",
    }:
        raise ConflictError(
            "Claims workflow writes require claims specialist or operations administrator role"
        )


@router.post("/workflows", response_model=WorkflowOut, status_code=201)
def create_workflow(
    request: WorkflowCreate,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(
        require_roles("operations_admin", "care_coordinator", "claims_specialist")
    ),
    db: Session = Depends(get_db),
):
    endpoint = "POST /v1/workflows"
    request_hash = hashlib.sha256(
        json.dumps(request.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()
    if idempotency_key:
        existing = db.scalar(
            select(IdempotencyKey).where(
                IdempotencyKey.tenant_id == user.tenant_id,
                IdempotencyKey.key == idempotency_key,
                IdempotencyKey.endpoint == endpoint,
            )
        )
        if existing:
            if existing.request_hash != request_hash:
                raise ConflictError(
                    "Idempotency key was already used with a different request payload",
                    {"idempotency_key": idempotency_key},
                )
            response.status_code = 200
            return existing.response
    settings = get_settings()
    orchestrator = WorkflowOrchestrator(db, settings)
    workflow = orchestrator.create_workflow(
        actor=actor_from_user(user),
        workflow_type=request.workflow_type,
        patient_ref=request.patient_ref,
        inputs=request.inputs,
    )
    payload = workflow_response(workflow)
    if idempotency_key:
        db.add(
            IdempotencyKey(
                tenant_id=user.tenant_id,
                key=idempotency_key,
                endpoint=endpoint,
                user_id=user.id,
                request_hash=request_hash,
                response=payload,
            )
        )
        db.commit()
    return payload


@router.get("/workflows", response_model=WorkflowListResponse)
def list_workflows(
    status: str | None = None,
    workflow_type: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Workflow).where(Workflow.tenant_id == user.tenant_id)
    count_stmt = select(func.count(Workflow.id)).where(Workflow.tenant_id == user.tenant_id)
    if status:
        stmt = stmt.where(Workflow.status == status)
        count_stmt = count_stmt.where(Workflow.status == status)
    if workflow_type:
        stmt = stmt.where(Workflow.workflow_type == workflow_type)
        count_stmt = count_stmt.where(Workflow.workflow_type == workflow_type)
    items = list(db.scalars(stmt.order_by(Workflow.updated_at.desc()).limit(limit).offset(offset)))
    return {"items": items, "total": db.scalar(count_stmt) or 0}


@router.get("/workflows/{workflow_id}", response_model=WorkflowOut)
def get_workflow(
    workflow_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workflow = db.scalar(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.tenant_id == user.tenant_id)
    )
    if not workflow:
        raise NotFoundError("workflow", workflow_id)
    return workflow


@router.post("/workflows/{workflow_id}/actions", response_model=WorkflowOut)
def workflow_action(
    workflow_id: str,
    request: WorkflowActionRequest,
    user: User = Depends(
        require_roles("operations_admin", "care_coordinator", "claims_specialist", "reviewer")
    ),
    db: Session = Depends(get_db),
):
    workflow = db.scalar(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.tenant_id == user.tenant_id)
    )
    if not workflow:
        raise NotFoundError("workflow", workflow_id)
    require_workflow_write_role(user, workflow.workflow_type)
    orchestrator = WorkflowOrchestrator(db, get_settings())
    actor = actor_from_user(user)
    if request.action == "resume":
        workflow = orchestrator.resume(workflow=workflow, actor=actor)
    elif request.action == "retry":
        workflow = orchestrator.retry(workflow=workflow, actor=actor)
    elif request.action == "cancel":
        workflow = orchestrator.cancel(workflow=workflow, actor=actor, reason=request.reason)
    elif request.action == "update_inputs":
        workflow = orchestrator.update_inputs_and_retry(
            workflow=workflow, actor=actor, inputs=request.inputs or {}
        )
    elif request.action == "revise":
        workflow = orchestrator.revise(workflow=workflow, actor=actor)
    else:
        raise ConflictError("Unsupported workflow action")
    return workflow


@router.post("/workflows/{workflow_id}/approvals", response_model=ApprovalOut)
def decide_approval(
    workflow_id: str,
    request: ApprovalDecisionRequest,
    user: User = Depends(require_roles("operations_admin", "reviewer")),
    db: Session = Depends(get_db),
):
    workflow = db.scalar(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.tenant_id == user.tenant_id)
    )
    if not workflow:
        raise NotFoundError("workflow", workflow_id)
    if workflow.status != str(WorkflowStatus.AWAITING_HUMAN_REVIEW):
        raise ConflictError("Workflow is not awaiting human review", {"status": workflow.status})
    approval = db.scalar(
        select(Approval)
        .where(
            Approval.tenant_id == user.tenant_id,
            Approval.workflow_id == workflow_id,
            Approval.status == "pending",
        )
        .order_by(Approval.created_at.desc())
    )
    if not approval:
        raise NotFoundError("pending approval", workflow_id)
    if workflow.requesting_user_id == user.id and user.role != "operations_admin":
        raise ConflictError(
            "Requester cannot approve their own workflow unless acting as operations administrator"
        )

    audit = AuditService(db)
    approval.status = request.decision
    approval.reviewer_id = user.id
    approval.decision_notes = request.notes
    approval.decided_at = datetime.now(UTC)
    workflow.state["approval"] = {
        "required": True,
        "status": request.decision,
        "approval_id": approval.id,
        "reviewer_id": user.id,
    }
    audit.record(
        tenant_id=user.tenant_id,
        workflow_id=workflow_id,
        event_type="approval_decision",
        actor_type="user",
        actor_id=user.id,
        payload={
            "approval_id": approval.id,
            "decision": request.decision,
            "notes_present": bool(request.notes),
        },
    )
    if request.decision == "approved":
        transition_workflow(
            workflow,
            WorkflowStatus.APPROVED,
            audit=audit,
            actor_type="user",
            actor_id=user.id,
            reason="human approval granted",
        )
        orchestrator = WorkflowOrchestrator(db, get_settings())
        orchestrator.resume(workflow=workflow, actor=actor_from_user(user))
    else:
        transition_workflow(
            workflow,
            WorkflowStatus.REJECTED_BY_HUMAN,
            audit=audit,
            actor_type="user",
            actor_id=user.id,
            reason="human reviewer rejected artifact",
        )
        db.commit()
    return approval


@router.post("/prior-auth/prepare", response_model=WorkflowOut, status_code=201)
def prepare_prior_auth(
    request: PriorAuthPrepareRequest,
    user: User = Depends(require_roles("operations_admin", "care_coordinator")),
    db: Session = Depends(get_db),
):
    workflow_request = WorkflowCreate(
        workflow_type=WorkflowType.PRIOR_AUTHORIZATION,
        patient_ref=request.patient_ref,
        inputs=request.model_dump(exclude={"patient_ref"}),
    )
    settings = get_settings()
    workflow = WorkflowOrchestrator(db, settings).create_workflow(
        actor=actor_from_user(user),
        workflow_type=workflow_request.workflow_type,
        patient_ref=workflow_request.patient_ref,
        inputs=workflow_request.inputs,
    )
    return workflow
