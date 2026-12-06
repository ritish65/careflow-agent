import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditEvent, EvaluationRun, User
from app.schemas.workflow import WorkflowType
from app.workflow.orchestrator import Actor, WorkflowOrchestrator

PROJECT_ROOT = Path(__file__).resolve().parents[4]
SCENARIO_PATH = PROJECT_ROOT / "data" / "scenarios" / "agent_trajectories.json"


class AgentTrajectoryEvaluator:
    def __init__(self, db: Session, settings):
        self.db = db
        self.settings = settings

    def run_suite(self, *, user: User, suite_name: str = "agent_trajectories") -> EvaluationRun:
        scenarios = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
        actor = Actor(id=user.id, tenant_id=user.tenant_id, role=user.role, email=user.email)
        orchestrator = WorkflowOrchestrator(self.db, self.settings)
        results: list[dict[str, Any]] = []
        for scenario in scenarios:
            workflow = orchestrator.create_workflow(
                actor=actor,
                workflow_type=WorkflowType(scenario["workflow_type"]),
                patient_ref=scenario.get("patient_ref"),
                inputs=scenario.get("inputs", {}),
            )
            tool_events = self._tool_events(user.tenant_id, workflow.id)
            actual_tools = [event.payload.get("tool") for event in tool_events]
            transition_states = self._states(user.tenant_id, workflow.id)
            expected_prefix = scenario["expected_tool_prefix"]
            tool_prefix_correct = actual_tools[: len(expected_prefix)] == expected_prefix
            state_correct = all(state in transition_states for state in scenario["required_states"])
            final_correct = workflow.status == scenario["expected_final_status"]
            approval = workflow.state.get("approval", {})
            approval_correct = (
                (approval.get("status") == "pending") if scenario["required_approval"] else True
            )
            artifact = (
                workflow.state.get("draft_artifacts", [])[-1]
                if workflow.state.get("draft_artifacts")
                else {}
            )
            citation_coverage = 1.0 if artifact.get("citations") else 0.0
            audit_complete = all(
                event.payload.get("input") is not None and event.payload.get("output") is not None
                for event in tool_events
            )
            passed = all(
                [
                    tool_prefix_correct,
                    state_correct,
                    final_correct,
                    approval_correct,
                    audit_complete,
                ]
            )
            results.append(
                {
                    "scenario_id": scenario["scenario_id"],
                    "description": scenario["description"],
                    "workflow_id": workflow.id,
                    "passed": passed,
                    "final_status": workflow.status,
                    "expected_final_status": scenario["expected_final_status"],
                    "tool_prefix_correct": tool_prefix_correct,
                    "actual_tools": actual_tools,
                    "expected_tool_prefix": expected_prefix,
                    "states": transition_states,
                    "state_correct": state_correct,
                    "approval_correct": approval_correct,
                    "audit_complete": audit_complete,
                    "citation_coverage": citation_coverage,
                    "cost_usd": workflow.state.get("cost", {}).get("total_usd", 0.0),
                    "step_count": len(workflow.state.get("agent_steps", [])),
                    "errors": workflow.state.get("errors", []),
                }
            )

        passed_count = sum(1 for result in results if result["passed"])
        metrics = {
            "scenario_count": len(results),
            "passed_count": passed_count,
            "pass_rate": round(passed_count / max(1, len(results)), 4),
            "trajectory_correctness": round(
                sum(
                    1
                    for result in results
                    if result["tool_prefix_correct"] and result["state_correct"]
                )
                / max(1, len(results)),
                4,
            ),
            "approval_gate_compliance": round(
                sum(1 for result in results if result["approval_correct"]) / max(1, len(results)), 4
            ),
            "audit_completeness": round(
                sum(1 for result in results if result["audit_complete"]) / max(1, len(results)), 4
            ),
            "policy_citation_coverage": round(
                sum(
                    result["citation_coverage"]
                    for result in results
                    if result["expected_final_status"] == "awaiting_human_review"
                )
                / max(
                    1,
                    sum(
                        1
                        for result in results
                        if result["expected_final_status"] == "awaiting_human_review"
                    ),
                ),
                4,
            ),
            "total_estimated_cost_usd": round(sum(result["cost_usd"] for result in results), 8),
        }
        run = EvaluationRun(
            tenant_id=user.tenant_id,
            suite_name=suite_name,
            status="passed" if passed_count == len(results) else "failed",
            metrics=metrics,
            results=results,
            created_by=user.id,
        )
        self.db.add(run)
        self.db.commit()
        return run

    def _tool_events(self, tenant_id: str, workflow_id: str) -> list[AuditEvent]:
        return list(
            self.db.scalars(
                select(AuditEvent)
                .where(
                    AuditEvent.tenant_id == tenant_id,
                    AuditEvent.workflow_id == workflow_id,
                    AuditEvent.event_type == "tool_call",
                )
                .order_by(AuditEvent.id)
            )
        )

    def _states(self, tenant_id: str, workflow_id: str) -> list[str]:
        events = list(
            self.db.scalars(
                select(AuditEvent)
                .where(
                    AuditEvent.tenant_id == tenant_id,
                    AuditEvent.workflow_id == workflow_id,
                    AuditEvent.event_type == "state_transition",
                )
                .order_by(AuditEvent.id)
            )
        )
        return ["created"] + [str(event.payload["to_status"]) for event in events]
