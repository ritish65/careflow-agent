from uuid import uuid4

from app.agents.base import AgentContext, AgentResult, BaseAgent, append_agent_step
from app.workflow.states import WorkflowStatus


class ClaimsDenialAnalysisAgent(BaseAgent):
    name = "claims_denial_analysis"

    def run(self, context: AgentContext) -> AgentResult:
        state = context.state
        facts = state.get("validated_facts", {})
        claim = facts.get("claim", {})
        denial = facts.get("denial", {})
        evidence = state.get("policy_evidence", [])
        missing = state.get("missing_documentation", [])
        template = context.gateway.call(
            "render_template", {"template_name": "correction_checklist", "facts": facts}
        )
        draft_facts = {
            "artifact_title": "Synthetic claim-denial correction and appeal preparation",
            "claim_number": claim.get("claim_number"),
            "patient_ref": claim.get("patient_ref"),
            "procedure_code": claim.get("procedure_code"),
            "payer_id": claim.get("payer_id"),
            "denial_code": denial.get("normalized_code"),
            "denial_category": denial.get("category"),
            "diagnosis_summary": ", ".join(claim.get("diagnosis_codes", [])),
            "sections": {
                "Correction checklist": template["rendered"],
                "Missing documentation": "; ".join(
                    item.get("description", "unknown") for item in missing
                )
                or "None detected",
                "Appeal preparation boundary": (
                    "Draft only. Filing or external submission requires designated human approval "
                    "and is not performed by this demo."
                ),
            },
        }
        prompt = (
            "Draft a claim-denial correction checklist and appeal-preparation artifact "
            "using only supplied facts. "
            "Link assertions to synthetic policy citations and explicitly flag missing evidence."
        )
        llm_result = context.llm.generate_grounded_draft(
            prompt=prompt, facts=draft_facts, evidence=evidence
        )
        artifact = {
            "artifact_id": f"art_{uuid4().hex[:20]}",
            "artifact_type": "appeal_draft"
            if denial.get("category") == "medical_necessity"
            else "correction_checklist",
            "content": llm_result.text,
            "citations": [item["citation"] for item in evidence],
            "missing_documentation": missing,
            "status": "draft",
            "model": llm_result.model,
            "confidence": denial.get("confidence", 0.5),
            "revision": state.get("revision_count", 0) + 1,
        }
        state.setdefault("draft_artifacts", []).append(artifact)
        append_agent_step(
            context,
            agent_name=self.name,
            action="draft_denial_response",
            details={
                "artifact_id": artifact["artifact_id"],
                "denial_category": denial.get("category"),
                "confidence": artifact["confidence"],
            },
            llm_result=llm_result,
        )
        return AgentResult(
            str(WorkflowStatus.VERIFYING), {"draft_artifacts": state["draft_artifacts"]}
        )
