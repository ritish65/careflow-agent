from app.agents.base import AgentContext, AgentResult, BaseAgent, append_agent_step
from app.schemas.workflow import WorkflowType
from app.workflow.states import WorkflowStatus


class PolicyEvidenceAgent(BaseAgent):
    name = "policy_evidence"

    def run(self, context: AgentContext) -> AgentResult:
        state = context.state
        inputs = state.get("inputs", {})
        facts = state.get("validated_facts", {})
        if context.workflow.workflow_type == WorkflowType.PRIOR_AUTHORIZATION.value:
            query = (
                f"prior authorization {inputs.get('procedure_code')} "
                f"{inputs.get('service_description')} medical necessity"
            )
            payer_id = inputs.get("payer_id")
            procedure_code = inputs.get("procedure_code")
        else:
            claim = facts.get("claim", {})
            query = (
                f"denial {claim.get('denial_code')} {claim.get('procedure_code')} "
                "medical necessity documentation"
            )
            payer_id = claim.get("payer_id")
            procedure_code = claim.get("procedure_code")
        search = context.gateway.call(
            "search_policy",
            {"query": query, "payer_id": payer_id, "procedure_code": procedure_code, "limit": 3},
        )
        results = search["results"]
        if not results:
            append_agent_step(
                context,
                agent_name=self.name,
                action="retrieve_policy",
                details={"result_count": 0, "query": query},
            )
            return AgentResult(str(WorkflowStatus.RETRIEVAL_FAILED), {"policy_evidence": []})
        primary = results[0]
        requirements = context.gateway.call(
            "extract_policy_requirements", {"policy_id": primary["policy_id"]}
        )
        state["policy_evidence"] = results
        state["policy_requirements"] = requirements["requirements"]
        append_agent_step(
            context,
            agent_name=self.name,
            action="retrieve_policy",
            details={
                "result_count": len(results),
                "primary_policy": primary["policy_key"],
                "citations": [item["citation"] for item in results],
            },
        )
        return AgentResult(
            str(WorkflowStatus.GATHERING_EVIDENCE),
            {"policy_evidence": results, "policy_requirements": requirements["requirements"]},
        )
