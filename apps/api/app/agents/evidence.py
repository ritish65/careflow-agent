from app.agents.base import AgentContext, AgentResult, BaseAgent, append_agent_step
from app.schemas.workflow import WorkflowType
from app.workflow.states import WorkflowStatus


class EvidenceGatheringAgent(BaseAgent):
    name = "evidence_gathering"

    def run(self, context: AgentContext) -> AgentResult:
        state = context.state
        inputs = state.get("inputs", {})
        facts = state.setdefault("validated_facts", {})
        requirements = state.get("policy_requirements", [])

        if context.workflow.workflow_type == WorkflowType.PRIOR_AUTHORIZATION.value:
            patient_ref = inputs["patient_ref"]
            conditions = context.gateway.call("get_conditions", {"patient_ref": patient_ref})[
                "resources"
            ]
            encounter = context.gateway.call("get_encounter", {"patient_ref": patient_ref})[
                "resources"
            ]
            medications = context.gateway.call(
                "get_medication_requests", {"patient_ref": patient_ref}
            )["resources"]
            facts["conditions"] = conditions
            facts["encounter"] = encounter[0] if encounter else None
            facts["medication_requests"] = medications
            if conditions:
                code = conditions[0].get("code", {}).get("coding", [{}])[0]
                facts["diagnosis_summary"] = (
                    f"{code.get('code', 'unknown')} - {code.get('display', 'synthetic condition')}"
                )
            facts["service_description"] = inputs.get("service_description")
            facts["procedure_code"] = inputs.get("procedure_code")
            facts["payer_id"] = inputs.get("payer_id")
            facts["clinical_notes_present"] = bool(
                inputs.get("clinical_notes") or inputs.get("document_id") or encounter
            )
        else:
            claim = facts.get("claim", {})
            facts["claim_present"] = bool(claim)
            facts["policy_citations"] = [
                item["citation"] for item in state.get("policy_evidence", [])
            ]
            facts["procedure_code"] = claim.get("procedure_code")
            facts["payer_id"] = claim.get("payer_id")
            facts["diagnosis_summary"] = ", ".join(claim.get("diagnosis_codes", []))

        facts["policy_citations"] = [item["citation"] for item in state.get("policy_evidence", [])]
        comparison = context.gateway.call(
            "compare_requirements_to_evidence", {"requirements": requirements, "evidence": facts}
        )
        deadline = context.gateway.call(
            "compute_deadline", {"days": 5, "reason": "synthetic operational follow-up deadline"}
        )
        state["evidence_comparison"] = comparison
        state["missing_documentation"] = comparison["missing"]
        state["deadlines"] = [deadline]
        append_agent_step(
            context,
            agent_name=self.name,
            action="gather_and_compare_evidence",
            details={
                "requirement_count": len(requirements),
                "satisfied_count": len(comparison["satisfied"]),
                "missing_count": len(comparison["missing"]),
                "coverage_ratio": comparison["coverage_ratio"],
            },
        )
        return AgentResult(
            str(WorkflowStatus.DRAFTING),
            {
                "validated_facts": facts,
                "evidence_comparison": comparison,
                "missing_documentation": comparison["missing"],
                "deadlines": [deadline],
            },
        )
