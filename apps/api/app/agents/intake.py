from app.agents.base import AgentContext, AgentResult, BaseAgent, append_agent_step
from app.schemas.workflow import WorkflowType
from app.workflow.states import WorkflowStatus

PRIOR_AUTH_REQUIRED = ["patient_ref", "procedure_code", "payer_id", "service_description"]
CLAIM_REQUIRED = ["claim_number"]


class IntakeValidationAgent(BaseAgent):
    name = "intake_data_validation"

    def run(self, context: AgentContext) -> AgentResult:
        state = context.state
        inputs = dict(state.get("inputs", {}))
        if context.workflow.patient_ref and not inputs.get("patient_ref"):
            inputs["patient_ref"] = context.workflow.patient_ref
        workflow_type = context.workflow.workflow_type
        required = (
            PRIOR_AUTH_REQUIRED
            if workflow_type == WorkflowType.PRIOR_AUTHORIZATION.value
            else CLAIM_REQUIRED
        )
        validation = context.gateway.call(
            "validate_required_fields", {"inputs": inputs, "required_fields": required}
        )
        missing = validation["missing_fields"]
        facts = state.setdefault("validated_facts", {})
        errors: list[dict] = []

        if workflow_type == WorkflowType.PRIOR_AUTHORIZATION.value and not missing:
            patient = context.gateway.call("search_patient", {"patient_ref": inputs["patient_ref"]})
            if not patient["found"]:
                errors.append(
                    {"code": "patient_not_found", "message": "Synthetic FHIR patient was not found"}
                )
            coverage = context.gateway.call(
                "get_coverage",
                {"patient_ref": inputs["patient_ref"], "payer_id": inputs["payer_id"]},
            )
            facts["patient_verified"] = patient["found"]
            facts["coverage_active"] = coverage["active"]
            facts["coverage"] = coverage.get("coverage")
            facts["clinical_notes_present"] = bool(
                inputs.get("clinical_notes") or inputs.get("document_id")
            )
            if not coverage["active"]:
                errors.append(
                    {
                        "code": "coverage_inactive",
                        "message": "Active synthetic coverage was not found",
                    }
                )
        elif workflow_type == WorkflowType.CLAIM_DENIAL_ANALYSIS.value and not missing:
            claim_result = context.gateway.call(
                "get_claim_details", {"claim_number": inputs["claim_number"]}
            )
            if not claim_result["found"]:
                errors.append(
                    {"code": "claim_not_found", "message": "Synthetic claim was not found"}
                )
            else:
                claim = claim_result["claim"]
                denial = context.gateway.call(
                    "parse_denial_code", {"denial_code": claim.get("denial_code") or "UNKNOWN"}
                )
                facts["claim"] = claim
                facts["claim_present"] = True
                facts["denial"] = denial
                facts["clinical_notes_present"] = bool(
                    claim.get("documentation", {}).get("clinical_notes_present")
                )
                context.workflow.patient_ref = claim.get("patient_ref")
                state["patient_ref"] = claim.get("patient_ref")

        if missing:
            errors.append(
                {
                    "code": "missing_required_fields",
                    "message": "Required workflow input fields are missing",
                }
            )
        state["inputs"] = inputs
        state["missing_fields"] = missing
        state["errors"] = errors
        append_agent_step(
            context,
            agent_name=self.name,
            action="validate_inputs",
            details={"missing_fields": missing, "error_count": len(errors)},
        )
        if errors:
            return AgentResult(
                str(WorkflowStatus.VALIDATION_FAILED), {"errors": errors, "missing_fields": missing}
            )
        return AgentResult(
            str(WorkflowStatus.RETRIEVING_POLICY), {"validated_facts": facts, "missing_fields": []}
        )
