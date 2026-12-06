from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.base import AgentContext
from app.agents.claims import ClaimsDenialAnalysisAgent
from app.agents.documentation import DocumentationAgent
from app.agents.evidence import EvidenceGatheringAgent
from app.agents.intake import IntakeValidationAgent
from app.agents.llm import get_llm_provider
from app.agents.policy import PolicyEvidenceAgent
from app.agents.safety_agent import SafetyComplianceAgent
from app.agents.supervisor import SupervisorRouterAgent
from app.agents.verification import VerificationCriticAgent
from app.core.config import Settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.db.models import AuditEvent, Task, Workflow
from app.schemas.workflow import WorkflowType
from app.services.audit import AuditService
from app.tools.gateway import ToolContext, ToolGateway
from app.workflow.state_machine import transition_workflow
from app.workflow.states import BLOCKED_STATUSES, TERMINAL_STATUSES, WorkflowStatus


@dataclass(frozen=True)
class Actor:
    id: str
    tenant_id: str
    role: str
    email: str


class WorkflowOrchestrator:
    def __init__(self, db: Session, settings: Settings):
        self.db = db
        self.settings = settings
        self.audit = AuditService(db)
        self.llm = get_llm_provider(settings)

    def create_workflow(
        self,
        *,
        actor: Actor,
        workflow_type: WorkflowType,
        patient_ref: str | None,
        inputs: dict[str, Any],
    ) -> Workflow:
        if workflow_type == WorkflowType.CLAIM_DENIAL_ANALYSIS and actor.role not in {
            "operations_admin",
            "claims_specialist",
        }:
            raise ConflictError(
                "Claim-denial workflows require a claims specialist or operations administrator"
            )
        if workflow_type == WorkflowType.PRIOR_AUTHORIZATION and actor.role not in {
            "operations_admin",
            "care_coordinator",
        }:
            raise ConflictError(
                "Prior-authorization workflows require a care coordinator "
                "or operations administrator"
            )

        state = self._initial_state(
            workflow_type=str(workflow_type), patient_ref=patient_ref, inputs=inputs, actor=actor
        )
        workflow = Workflow(
            tenant_id=actor.tenant_id,
            workflow_type=str(workflow_type),
            status=str(WorkflowStatus.CREATED),
            patient_ref=patient_ref,
            requesting_user_id=actor.id,
            state=state,
        )
        self.db.add(workflow)
        self.db.flush()
        self.audit.record(
            tenant_id=actor.tenant_id,
            workflow_id=workflow.id,
            event_type="workflow_created",
            actor_type="user",
            actor_id=actor.id,
            payload={"workflow_type": str(workflow_type), "patient_ref": patient_ref},
        )

        context = self._context(workflow, actor)
        SupervisorRouterAgent().route(context)
        if not self._scan_inputs_or_escalate(workflow=workflow, actor=actor):
            self.db.commit()
            return workflow

        transition_workflow(
            workflow,
            WorkflowStatus.VALIDATING_INPUTS,
            audit=self.audit,
            actor_type="agent",
            actor_id="supervisor_router",
            reason="workflow routed",
        )
        self.run_until_blocked(workflow=workflow, actor=actor)
        self.db.commit()
        return workflow

    def resume(self, *, workflow: Workflow, actor: Actor) -> Workflow:
        if workflow.status in {str(status) for status in TERMINAL_STATUSES}:
            raise ConflictError("Terminal workflows cannot be resumed")
        self.run_until_blocked(workflow=workflow, actor=actor)
        self.db.commit()
        return workflow

    def update_inputs_and_retry(
        self, *, workflow: Workflow, actor: Actor, inputs: dict[str, Any]
    ) -> Workflow:
        if workflow.status not in {
            str(WorkflowStatus.VALIDATION_FAILED),
            str(WorkflowStatus.ESCALATED),
        }:
            raise ConflictError(
                "Inputs can only be updated for validation-failed or escalated workflows"
            )
        merged = dict(workflow.state.get("inputs", {}))
        merged.update(inputs)
        workflow.state["inputs"] = merged
        workflow.state["errors"] = []
        workflow.state["safety_findings"] = []
        self.audit.record(
            tenant_id=workflow.tenant_id,
            workflow_id=workflow.id,
            event_type="workflow_inputs_updated",
            actor_type="user",
            actor_id=actor.id,
            payload={"updated_fields": sorted(inputs)},
        )
        if not self._scan_inputs_or_escalate(workflow=workflow, actor=actor):
            self.db.commit()
            return workflow
        transition_workflow(
            workflow,
            WorkflowStatus.VALIDATING_INPUTS,
            audit=self.audit,
            actor_type="user",
            actor_id=actor.id,
            reason="inputs updated; retry validation",
        )
        self.run_until_blocked(workflow=workflow, actor=actor)
        self.db.commit()
        return workflow

    def retry(self, *, workflow: Workflow, actor: Actor) -> Workflow:
        mapping = {
            str(WorkflowStatus.VALIDATION_FAILED): WorkflowStatus.VALIDATING_INPUTS,
            str(WorkflowStatus.RETRIEVAL_FAILED): WorkflowStatus.RETRIEVING_POLICY,
            str(WorkflowStatus.VERIFICATION_FAILED): WorkflowStatus.DRAFTING,
            str(WorkflowStatus.EXECUTION_FAILED): WorkflowStatus.EXECUTING,
        }
        target = mapping.get(workflow.status)
        if not target:
            raise ConflictError("Workflow is not in a retryable failed state")
        transition_workflow(
            workflow,
            target,
            audit=self.audit,
            actor_type="user",
            actor_id=actor.id,
            reason="manual retry",
        )
        self.run_until_blocked(workflow=workflow, actor=actor)
        self.db.commit()
        return workflow

    def revise(self, *, workflow: Workflow, actor: Actor) -> Workflow:
        if workflow.status != str(WorkflowStatus.REJECTED_BY_HUMAN):
            raise ConflictError("Only human-rejected workflows can be revised")
        transition_workflow(
            workflow,
            WorkflowStatus.DRAFTING,
            audit=self.audit,
            actor_type="user",
            actor_id=actor.id,
            reason="human rejection revision requested",
        )
        self.run_until_blocked(workflow=workflow, actor=actor)
        self.db.commit()
        return workflow

    def cancel(self, *, workflow: Workflow, actor: Actor, reason: str | None = None) -> Workflow:
        if workflow.status in {str(status) for status in TERMINAL_STATUSES}:
            raise ConflictError("Terminal workflows cannot be cancelled")
        transition_workflow(
            workflow,
            WorkflowStatus.CANCELLED,
            audit=self.audit,
            actor_type="user",
            actor_id=actor.id,
            reason=reason or "cancelled by user",
        )
        self._compensate_open_tasks(workflow=workflow, actor=actor)
        self.db.commit()
        return workflow

    def run_until_blocked(self, *, workflow: Workflow, actor: Actor) -> Workflow:
        steps = 0
        while steps < self.settings.workflow_max_steps:
            steps += 1
            status = WorkflowStatus(workflow.status)
            if status in TERMINAL_STATUSES or status in BLOCKED_STATUSES:
                break
            if status == WorkflowStatus.APPROVED:
                transition_workflow(
                    workflow,
                    WorkflowStatus.EXECUTING,
                    audit=self.audit,
                    actor_type="system",
                    actor_id="workflow_orchestrator",
                    reason="approval granted",
                )
                continue
            if status == WorkflowStatus.EXECUTING:
                self._execute_approved_actions(workflow=workflow, actor=actor)
                transition_workflow(
                    workflow,
                    WorkflowStatus.MONITORING,
                    audit=self.audit,
                    actor_type="system",
                    actor_id="workflow_orchestrator",
                    reason="controlled execution completed",
                )
                continue
            if status == WorkflowStatus.MONITORING:
                transition_workflow(
                    workflow,
                    WorkflowStatus.COMPLETED,
                    audit=self.audit,
                    actor_type="system",
                    actor_id="workflow_orchestrator",
                    reason="synthetic monitoring checkpoint complete",
                )
                continue

            agent = self._agent_for_status(workflow, status)
            if agent is None:
                raise ConflictError(f"No agent registered for state {status}")
            context = self._context(workflow, actor)
            before_count = len(workflow.state.get("agent_steps", []))
            result = agent.run(context)
            workflow.state.update(result.state_updates)
            target = WorkflowStatus(result.next_status)
            if len(workflow.state.get("agent_steps", [])) > before_count:
                step = workflow.state["agent_steps"][-1]
                self._record_agent_event(
                    workflow, step["agent"], step["action"], details=step.get("details", {})
                )
            transition_workflow(
                workflow,
                target,
                audit=self.audit,
                actor_type="agent",
                actor_id=agent.name,
                reason=f"{agent.name} completed",
            )
            self.db.flush()
        else:
            workflow.state.setdefault("errors", []).append(
                {"code": "step_budget_exceeded", "message": "Workflow stopped at fixed step budget"}
            )
            if workflow.status != str(WorkflowStatus.ESCALATED):
                transition_workflow(
                    workflow,
                    WorkflowStatus.ESCALATED,
                    audit=self.audit,
                    actor_type="system",
                    actor_id="workflow_orchestrator",
                    reason="step budget exceeded",
                )
        self._sync_tool_calls(workflow)
        self.db.flush()
        return workflow

    def get_workflow(self, *, tenant_id: str, workflow_id: str) -> Workflow:
        workflow = self.db.scalar(
            select(Workflow).where(Workflow.tenant_id == tenant_id, Workflow.id == workflow_id)
        )
        if not workflow:
            raise NotFoundError("workflow", workflow_id)
        return workflow

    def _agent_for_status(self, workflow: Workflow, status: WorkflowStatus):
        if status == WorkflowStatus.VALIDATING_INPUTS:
            return IntakeValidationAgent()
        if status == WorkflowStatus.RETRIEVING_POLICY:
            return PolicyEvidenceAgent()
        if status == WorkflowStatus.GATHERING_EVIDENCE:
            return EvidenceGatheringAgent()
        if status == WorkflowStatus.DRAFTING:
            if workflow.workflow_type == WorkflowType.CLAIM_DENIAL_ANALYSIS.value:
                return ClaimsDenialAnalysisAgent()
            return DocumentationAgent()
        if status == WorkflowStatus.VERIFYING:
            return VerificationCriticAgent()
        return None

    def _execute_approved_actions(self, *, workflow: Workflow, actor: Actor) -> None:
        artifacts = workflow.state.get("draft_artifacts", [])
        if not artifacts:
            raise AppError(
                409, "execution_failed", "No approved artifact exists for controlled execution"
            )
        artifact = artifacts[-1]
        context = self._context(workflow, actor)
        finalization_type = {
            "prior_auth_packet": "prior_auth_packet",
            "appeal_draft": "appeal_draft",
            "correction_checklist": "correction_checklist",
        }.get(artifact["artifact_type"], "correction_checklist")
        finalized = context.gateway.call(
            "finalize_operational_artifact",
            {
                "artifact_id": artifact["artifact_id"],
                "workflow_id": workflow.id,
                "finalization_type": finalization_type,
            },
            idempotency_key=f"finalize:{workflow.id}:{artifact['artifact_id']}",
        )
        artifact["status"] = "finalized_after_human_approval"
        artifact["finalization"] = finalized
        context.gateway.call(
            "create_task",
            {
                "title": "Review finalized CareFlow artifact before any external operational use",
                "description": (
                    "Synthetic follow-up task. CareFlow did not submit anything externally."
                ),
                "assigned_role": "reviewer",
                "due_at": workflow.state.get("deadlines", [{}])[0].get("deadline"),
            },
            idempotency_key=f"followup-task:{workflow.id}:{artifact['artifact_id']}",
        )
        self.audit.record(
            tenant_id=workflow.tenant_id,
            workflow_id=workflow.id,
            event_type="controlled_execution_completed",
            actor_type="system",
            actor_id="workflow_orchestrator",
            payload={"artifact_id": artifact["artifact_id"], "external_submission": False},
        )

    def _scan_inputs_or_escalate(self, *, workflow: Workflow, actor: Actor) -> bool:
        context = self._context(workflow, actor)
        findings = SafetyComplianceAgent().scan(context)
        self._record_agent_event(
            workflow,
            "safety_compliance_router",
            "scan_workflow_inputs",
            details={"finding_count": len(findings)},
        )
        if not findings:
            return True
        workflow.state["errors"] = [
            {
                "code": "unsafe_or_out_of_scope_request",
                "message": "Workflow input triggered safety routing and requires human triage",
                "findings": findings,
            }
        ]
        if workflow.status != str(WorkflowStatus.ESCALATED):
            transition_workflow(
                workflow,
                WorkflowStatus.ESCALATED,
                audit=self.audit,
                actor_type="agent",
                actor_id="safety_compliance_router",
                reason="safety finding in workflow inputs",
            )
        return False

    def _compensate_open_tasks(self, *, workflow: Workflow, actor: Actor) -> None:
        tasks = self.db.scalars(
            select(Task).where(
                Task.tenant_id == workflow.tenant_id,
                Task.workflow_id == workflow.id,
                Task.status == "open",
            )
        ).all()
        for task in tasks:
            task.status = "cancelled"
            self.audit.record(
                tenant_id=workflow.tenant_id,
                workflow_id=workflow.id,
                event_type="compensation_action",
                actor_type="system",
                actor_id="workflow_orchestrator",
                payload={"task_id": task.id, "action": "mark_cancelled", "initiated_by": actor.id},
            )

    def _sync_tool_calls(self, workflow: Workflow) -> None:
        events = self.db.scalars(
            select(AuditEvent)
            .where(
                AuditEvent.tenant_id == workflow.tenant_id,
                AuditEvent.workflow_id == workflow.id,
                AuditEvent.event_type == "tool_call",
            )
            .order_by(AuditEvent.id)
        ).all()
        workflow.state["tool_calls"] = [
            {
                "tool": event.payload.get("tool"),
                "input": event.payload.get("input"),
                "output": event.payload.get("output"),
                "event_id": event.id,
                "provenance": event.payload.get("provenance"),
            }
            for event in events
        ]

    def _context(self, workflow: Workflow, actor: Actor) -> AgentContext:
        approval_status = workflow.state.get("approval", {}).get("status", "not_required")
        gateway = ToolGateway(
            self.db,
            self.audit,
            ToolContext(
                tenant_id=workflow.tenant_id,
                actor_id=actor.id,
                actor_type="agent",
                role=actor.role,
                workflow_id=workflow.id,
                approval_status=approval_status,
            ),
        )
        return AgentContext(
            db=self.db,
            workflow=workflow,
            gateway=gateway,
            llm=self.llm,
            max_revisions=self.settings.max_agent_revisions,
        )

    def _record_agent_event(
        self, workflow: Workflow, agent: str, action: str, details: dict[str, Any] | None = None
    ) -> None:
        self.audit.record(
            tenant_id=workflow.tenant_id,
            workflow_id=workflow.id,
            event_type="agent_step",
            actor_type="agent",
            actor_id=agent,
            payload={"action": action, "details": details or {}},
        )

    def _initial_state(
        self, *, workflow_type: str, patient_ref: str | None, inputs: dict[str, Any], actor: Actor
    ) -> dict[str, Any]:
        return {
            "workflow_type": workflow_type,
            "status": str(WorkflowStatus.CREATED),
            "patient_ref": patient_ref,
            "requesting_user": actor.id,
            "inputs": inputs,
            "validated_facts": {},
            "missing_fields": [],
            "policy_evidence": [],
            "policy_requirements": [],
            "draft_artifacts": [],
            "tool_calls": [],
            "agent_steps": [],
            "approval": {"required": True, "status": "not_requested"},
            "deadlines": [],
            "errors": [],
            "safety_findings": [],
            "cost": {"total_usd": 0.0, "input_tokens": 0, "output_tokens": 0},
            "version": 0,
        }
