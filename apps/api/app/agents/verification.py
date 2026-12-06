from typing import Any

from sqlalchemy import select

from app.agents.base import AgentContext, AgentResult, BaseAgent, append_agent_step
from app.db.models import Approval
from app.schemas.workflow import WorkflowType
from app.workflow.states import WorkflowStatus


class VerificationCriticAgent(BaseAgent):
    name = "verification_critic"

    def run(self, context: AgentContext) -> AgentResult:
        state = context.state
        artifacts = state.get("draft_artifacts", [])
        if not artifacts:
            return AgentResult(
                str(WorkflowStatus.VERIFICATION_FAILED),
                {"verification_issues": ["no draft artifact"]},
            )
        artifact = artifacts[-1]
        issues = self._collect_issues(context, artifact)

        state["verification_issues"] = issues
        append_agent_step(
            context,
            agent_name=self.name,
            action="verify_artifact",
            details={"artifact_id": artifact["artifact_id"], "issue_count": len(issues)},
        )
        high_issues = [issue for issue in issues if issue["severity"] == "high"]
        if high_issues:
            revisions = state.get("revision_count", 0)
            if revisions < context.max_revisions:
                state["revision_count"] = revisions + 1
                return AgentResult(str(WorkflowStatus.DRAFTING), {"verification_issues": issues})
            return AgentResult(
                str(WorkflowStatus.VERIFICATION_FAILED), {"verification_issues": issues}
            )

        approval = self._get_or_create_approval(context, artifact)
        state["approval"] = {"required": True, "status": "pending", "approval_id": approval.id}
        append_agent_step(
            context,
            agent_name=self.name,
            action="route_to_human_review",
            details={"approval_id": approval.id, "artifact_id": artifact["artifact_id"]},
        )
        return AgentResult(
            str(WorkflowStatus.AWAITING_HUMAN_REVIEW),
            {"approval": state["approval"], "verification_issues": []},
        )

    def _collect_issues(
        self, context: AgentContext, artifact: dict[str, Any]
    ) -> list[dict[str, Any]]:
        state = context.state
        content = artifact.get("content", "")
        issues: list[dict[str, Any]] = []
        if not artifact.get("citations"):
            issues.append({"severity": "high", "code": "missing_policy_citations"})
        if state.get("missing_fields"):
            issues.append({"severity": "high", "code": "missing_required_fields"})
        issues.extend(self._collect_fact_issues(context, content))
        if (
            "requires designated human review" not in content
            and "requires human review" not in content
        ):
            issues.append({"severity": "medium", "code": "missing_human_review_boundary"})
        return issues

    def _collect_fact_issues(self, context: AgentContext, content: str) -> list[dict[str, Any]]:
        state = context.state
        if context.workflow.workflow_type == WorkflowType.PRIOR_AUTHORIZATION.value:
            inputs = state.get("inputs", {})
            return [
                {"severity": "high", "code": "unsupported_or_missing_fact", "field": key}
                for key in ["patient_ref", "procedure_code", "payer_id"]
                if str(inputs.get(key, "")) and str(inputs.get(key, "")) not in content
            ]
        claim = state.get("validated_facts", {}).get("claim", {})
        if claim.get("claim_number") and claim["claim_number"] not in content:
            return [
                {
                    "severity": "high",
                    "code": "unsupported_or_missing_fact",
                    "field": "claim_number",
                }
            ]
        return []

    def _get_or_create_approval(self, context: AgentContext, artifact: dict[str, Any]) -> Approval:
        existing = context.db.scalar(
            select(Approval).where(
                Approval.tenant_id == context.workflow.tenant_id,
                Approval.workflow_id == context.workflow.id,
                Approval.artifact_id == artifact["artifact_id"],
                Approval.status == "pending",
            )
        )
        if existing:
            return existing
        approval = Approval(
            tenant_id=context.workflow.tenant_id,
            workflow_id=context.workflow.id,
            artifact_id=artifact["artifact_id"],
            action=f"approve_{artifact['artifact_type']}",
            status="pending",
        )
        context.db.add(approval)
        context.db.flush()
        return approval
