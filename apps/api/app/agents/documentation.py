from uuid import uuid4

from app.agents.base import AgentContext, AgentResult, BaseAgent, append_agent_step
from app.workflow.states import WorkflowStatus


class DocumentationAgent(BaseAgent):
    name = "documentation"

    def run(self, context: AgentContext) -> AgentResult:
        state = context.state
        inputs = state.get("inputs", {})
        facts = state.get("validated_facts", {})
        evidence = state.get("policy_evidence", [])
        missing = state.get("missing_documentation", [])
        template = context.gateway.call(
            "render_template",
            {"template_name": "medical_necessity_summary", "facts": {**inputs, **facts}},
        )
        draft_facts = {
            "artifact_title": "Synthetic prior-authorization preparation packet",
            "patient_ref": inputs.get("patient_ref"),
            "procedure_code": inputs.get("procedure_code"),
            "payer_id": inputs.get("payer_id"),
            "service_description": inputs.get("service_description"),
            "diagnosis_summary": facts.get("diagnosis_summary", "not verified"),
            "coverage_status": "active" if facts.get("coverage_active") else "not verified",
            "sections": {
                "Medical necessity draft": template["rendered"],
                "Missing documentation": "; ".join(
                    item.get("description", "unknown") for item in missing
                )
                or "None detected",
                "Operational boundary": "Preparation only. No payer submission has occurred.",
            },
        }
        prompt = (
            "Draft a grounded prior-authorization preparation packet using only supplied facts. "
            "Cite synthetic policy evidence. Do not provide clinical advice."
        )
        llm_result = context.llm.generate_grounded_draft(
            prompt=prompt, facts=draft_facts, evidence=evidence
        )
        artifact = {
            "artifact_id": f"art_{uuid4().hex[:20]}",
            "artifact_type": "prior_auth_packet",
            "content": llm_result.text,
            "citations": [item["citation"] for item in evidence],
            "missing_documentation": missing,
            "status": "draft",
            "model": llm_result.model,
            "revision": state.get("revision_count", 0) + 1,
        }
        state.setdefault("draft_artifacts", []).append(artifact)
        append_agent_step(
            context,
            agent_name=self.name,
            action="draft_prior_auth_packet",
            details={
                "artifact_id": artifact["artifact_id"],
                "citation_count": len(artifact["citations"]),
            },
            llm_result=llm_result,
        )
        return AgentResult(
            str(WorkflowStatus.VERIFYING), {"draft_artifacts": state["draft_artifacts"]}
        )
