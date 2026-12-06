import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.safety import redact_phi
from app.core.errors import ApprovalRequiredError, ForbiddenError, ValidationError
from app.core.metrics import TOOL_CALLS, TOOL_LATENCY
from app.db.models import IdempotencyKey
from app.services.audit import AuditService
from app.services.policy_retrieval import PolicyRetriever
from app.tools.claims import compare_claim_to_policy, get_claim_details, parse_denial_code
from app.tools.documents import (
    classify_document,
    compute_extraction_confidence,
    extract_form_fields,
    redact_document_phi,
)
from app.tools.fhir import FHIRFixtureService
from app.tools.operations import (
    compute_deadline,
    create_task,
    finalize_operational_artifact,
    render_template,
    validate_required_fields,
)
from app.tools.schemas import (
    ClaimDetailsInput,
    ClaimDetailsOutput,
    ClassifyDocumentInput,
    CompareClaimInput,
    CompareRequirementsInput,
    CompareRequirementsOutput,
    ComputeDeadlineInput,
    ConfidenceInput,
    ConfidenceOutput,
    CoverageOutput,
    CreateTaskInput,
    DeadlineOutput,
    DenialCodeOutput,
    DocumentClassificationOutput,
    ExtractFieldsInput,
    ExtractFieldsOutput,
    FinalizeArtifactInput,
    FinalizeArtifactOutput,
    GetCoverageInput,
    ParseDenialCodeInput,
    PatientOutput,
    PatientReferenceInput,
    PolicySearchOutput,
    PolicySectionInput,
    PolicySectionOutput,
    RedactPhiInput,
    RedactPhiOutput,
    RenderTemplateInput,
    RenderTemplateOutput,
    RequiredFieldsOutput,
    RequirementsInput,
    RequirementsOutput,
    ResourceListOutput,
    SearchPatientInput,
    SearchPolicyInput,
    TaskCreatedOutput,
    ValidateRequiredFieldsInput,
)

Handler = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class ToolContext:
    tenant_id: str
    actor_id: str
    actor_type: str
    role: str
    workflow_id: str | None = None
    approval_status: str = "not_required"


@dataclass(frozen=True)
class ToolSpec:
    name: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    handler: Handler
    sensitive: bool = False
    allowed_roles: frozenset[str] = frozenset(
        {"operations_admin", "care_coordinator", "claims_specialist", "reviewer"}
    )
    description: str = ""


def stable_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def sanitize_audit_value(value: Any) -> Any:
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, item in value.items():
            if key in {"text", "clinical_notes", "notes", "description"} and isinstance(item, str):
                redacted, findings = redact_phi(item)
                sanitized[key] = {
                    "sha256": hashlib.sha256(item.encode("utf-8")).hexdigest(),
                    "redacted_preview": redacted[:240],
                    "length": len(item),
                    "phi_findings": len(findings),
                }
            else:
                sanitized[key] = sanitize_audit_value(item)
        return sanitized
    if isinstance(value, list):
        return [sanitize_audit_value(item) for item in value[:20]]
    if isinstance(value, str) and len(value) > 1000:
        redacted, _ = redact_phi(value)
        return redacted[:1000] + "…[truncated]"
    return value


def compare_requirements_to_evidence(args: dict[str, Any]) -> dict[str, Any]:
    evidence = args["evidence"]
    satisfied = []
    missing = []
    for req in args["requirements"]:
        rid = req.get("requirement_id")
        evidence_text = evidence_for_requirement(rid, evidence)
        if evidence_text:
            satisfied.append({**req, "evidence": evidence_text})
        else:
            missing.append({**req, "reason": f"required evidence not present for {rid}"})
    return {
        "satisfied": satisfied,
        "missing": missing,
        "coverage_ratio": round(len(satisfied) / max(1, len(args["requirements"])), 4),
    }


def evidence_for_requirement(requirement_id: str | None, evidence: dict[str, Any]) -> str | None:
    if requirement_id == "REQ-ORDER" and evidence.get("service_description"):
        return "ordered service supplied and validated"
    if requirement_id == "REQ-DX" and evidence.get("diagnosis_summary"):
        return str(evidence["diagnosis_summary"])
    if requirement_id == "REQ-NOTES" and evidence.get("clinical_notes_present"):
        return "clinical documentation present"
    if requirement_id == "REQ-COVERAGE" and evidence.get("coverage_active"):
        return "active coverage fixture verified"
    if requirement_id in {"REQ-CLAIM", "REQ-DENIAL"} and evidence.get("claim_present"):
        return "claim details retrieved deterministically"
    if requirement_id == "REQ-CITATIONS" and evidence.get("policy_citations"):
        return "policy citations attached"
    return None


class ToolGateway:
    def __init__(self, db: Session, audit: AuditService, context: ToolContext):
        self.db = db
        self.audit = audit
        self.context = context
        self.fhir = FHIRFixtureService()
        self.policy_retriever = PolicyRetriever(db)
        self.registry = self._build_registry()

    def _build_registry(self) -> dict[str, ToolSpec]:
        fhir = self.fhir
        retriever = self.policy_retriever
        db = self.db
        tenant_id = self.context.tenant_id
        workflow_id = self.context.workflow_id

        def policy_get(args: dict[str, Any]) -> dict[str, Any]:
            policy = retriever.get(tenant_id=tenant_id, policy_id=args["policy_id"])
            return {"found": policy is not None, "policy": policy}

        def requirements(args: dict[str, Any]) -> dict[str, Any]:
            policy = retriever.get(tenant_id=tenant_id, policy_id=args["policy_id"])
            reqs = policy.get("requirements", []) if policy else []
            return {"requirements": reqs, "count": len(reqs)}

        def policy_search(args: dict[str, Any]) -> dict[str, Any]:
            results = retriever.search(
                tenant_id=tenant_id,
                query=args["query"],
                payer_id=args.get("payer_id"),
                procedure_code=args.get("procedure_code"),
                limit=args["limit"],
            )
            return {"results": results, "count": len(results)}

        specs = [
            ToolSpec(
                "search_patient",
                SearchPatientInput,
                PatientOutput,
                lambda args: {
                    "found": fhir.search_patient(args["patient_ref"]) is not None,
                    "patient": fhir.search_patient(args["patient_ref"]),
                    "provenance": fhir.provenance,
                },
                description="Search synthetic FHIR patient fixture",
            ),
            ToolSpec(
                "get_coverage",
                GetCoverageInput,
                CoverageOutput,
                lambda args: self._coverage_output(args),
                description="Get synthetic coverage and active status",
            ),
            ToolSpec(
                "get_encounter",
                PatientReferenceInput,
                ResourceListOutput,
                lambda args: {
                    "resources": [fhir.get_encounter(args["patient_ref"])]
                    if fhir.get_encounter(args["patient_ref"])
                    else [],
                    "count": 1 if fhir.get_encounter(args["patient_ref"]) else 0,
                    "provenance": fhir.provenance,
                },
            ),
            ToolSpec(
                "get_conditions",
                PatientReferenceInput,
                ResourceListOutput,
                lambda args: {
                    "resources": fhir.get_conditions(args["patient_ref"]),
                    "count": len(fhir.get_conditions(args["patient_ref"])),
                    "provenance": fhir.provenance,
                },
            ),
            ToolSpec(
                "get_medication_requests",
                PatientReferenceInput,
                ResourceListOutput,
                lambda args: {
                    "resources": fhir.get_medication_requests(args["patient_ref"]),
                    "count": len(fhir.get_medication_requests(args["patient_ref"])),
                    "provenance": fhir.provenance,
                },
            ),
            ToolSpec(
                "validate_required_fields",
                ValidateRequiredFieldsInput,
                RequiredFieldsOutput,
                lambda args: validate_required_fields(args["inputs"], args["required_fields"]),
            ),
            ToolSpec(
                "search_policy",
                SearchPolicyInput,
                PolicySearchOutput,
                policy_search,
            ),
            ToolSpec("get_policy_section", PolicySectionInput, PolicySectionOutput, policy_get),
            ToolSpec(
                "extract_policy_requirements", RequirementsInput, RequirementsOutput, requirements
            ),
            ToolSpec(
                "compare_requirements_to_evidence",
                CompareRequirementsInput,
                CompareRequirementsOutput,
                compare_requirements_to_evidence,
            ),
            ToolSpec(
                "parse_denial_code",
                ParseDenialCodeInput,
                DenialCodeOutput,
                lambda args: parse_denial_code(args["denial_code"]),
                allowed_roles=frozenset({"operations_admin", "claims_specialist", "reviewer"}),
            ),
            ToolSpec(
                "get_claim_details",
                ClaimDetailsInput,
                ClaimDetailsOutput,
                lambda args: {
                    "found": get_claim_details(db, tenant_id, args["claim_number"]) is not None,
                    "claim": get_claim_details(db, tenant_id, args["claim_number"]),
                },
                allowed_roles=frozenset({"operations_admin", "claims_specialist", "reviewer"}),
            ),
            ToolSpec(
                "compare_claim_to_policy",
                CompareClaimInput,
                CompareRequirementsOutput,
                lambda args: compare_claim_to_policy(args["claim"], args["requirements"]),
                allowed_roles=frozenset({"operations_admin", "claims_specialist", "reviewer"}),
            ),
            ToolSpec(
                "compute_deadline",
                ComputeDeadlineInput,
                DeadlineOutput,
                lambda args: compute_deadline(args["days"], args["reason"]),
            ),
            ToolSpec(
                "render_template",
                RenderTemplateInput,
                RenderTemplateOutput,
                lambda args: render_template(args["template_name"], args["facts"]),
            ),
            ToolSpec(
                "create_task",
                CreateTaskInput,
                TaskCreatedOutput,
                lambda args: create_task(db, tenant_id, workflow_id, args),
            ),
            ToolSpec(
                "finalize_operational_artifact",
                FinalizeArtifactInput,
                FinalizeArtifactOutput,
                finalize_operational_artifact,
                sensitive=True,
                description=(
                    "Finalize an operational artifact after human approval; "
                    "never submits externally"
                ),
            ),
            ToolSpec(
                "classify_document",
                ClassifyDocumentInput,
                DocumentClassificationOutput,
                lambda args: classify_document(args["text"], args["filename"]),
            ),
            ToolSpec(
                "extract_form_fields",
                ExtractFieldsInput,
                ExtractFieldsOutput,
                lambda args: extract_form_fields(args["text"], args["document_type"]),
            ),
            ToolSpec(
                "redact_phi",
                RedactPhiInput,
                RedactPhiOutput,
                lambda args: redact_document_phi(args["text"]),
            ),
            ToolSpec(
                "compute_extraction_confidence",
                ConfidenceInput,
                ConfidenceOutput,
                lambda args: compute_extraction_confidence(
                    args["fields"], args["safety_findings"], args.get("document_type", "unknown")
                ),
            ),
        ]
        return {spec.name: spec for spec in specs}

    def _coverage_output(self, args: dict[str, Any]) -> dict[str, Any]:
        coverage = self.fhir.get_coverage(args["patient_ref"], args["payer_id"])
        return {
            "found": coverage is not None,
            "active": bool(coverage and coverage.get("status") == "active"),
            "coverage": coverage,
            "provenance": self.fhir.provenance,
        }

    def call(
        self, tool_name: str, arguments: dict[str, Any], *, idempotency_key: str | None = None
    ) -> dict[str, Any]:
        spec = self.registry.get(tool_name)
        if not spec:
            raise ValidationError(f"Unknown tool: {tool_name}", {"tool": tool_name})
        if self.context.role not in spec.allowed_roles and self.context.role != "operations_admin":
            raise ForbiddenError(f"Role {self.context.role} cannot invoke {tool_name}")
        if spec.sensitive and self.context.approval_status != "approved":
            raise ApprovalRequiredError(tool_name)
        try:
            validated_input = spec.input_model.model_validate(arguments)
        except PydanticValidationError as exc:
            TOOL_CALLS.labels(tool=tool_name, status="invalid_input").inc()
            raise ValidationError(
                f"Invalid arguments for {tool_name}", {"errors": exc.errors()}
            ) from exc

        args = validated_input.model_dump()
        key_material = (
            idempotency_key
            or hashlib.sha256(
                stable_json(
                    {"tool": tool_name, "args": args, "workflow": self.context.workflow_id}
                ).encode("utf-8")
            ).hexdigest()
        )
        endpoint = f"tool:{tool_name}"
        existing = self.db.scalar(
            select(IdempotencyKey).where(
                IdempotencyKey.tenant_id == self.context.tenant_id,
                IdempotencyKey.key == key_material,
                IdempotencyKey.endpoint == endpoint,
            )
        )
        if existing:
            response = dict(existing.response)
            response["idempotent_replay"] = True
            return response

        started = time.perf_counter()
        status = "success"
        try:
            output = spec.handler(args)
            validated_output = spec.output_model.model_validate(output).model_dump()
        except Exception:
            status = "error"
            TOOL_CALLS.labels(tool=tool_name, status=status).inc()
            raise
        finally:
            TOOL_LATENCY.labels(tool=tool_name).observe(time.perf_counter() - started)
        TOOL_CALLS.labels(tool=tool_name, status=status).inc()

        safe_input = sanitize_audit_value(args)
        safe_output = sanitize_audit_value(validated_output)
        self.audit.record(
            tenant_id=self.context.tenant_id,
            workflow_id=self.context.workflow_id,
            event_type="tool_call",
            actor_type=self.context.actor_type,
            actor_id=self.context.actor_id,
            payload={
                "tool": tool_name,
                "input": safe_input,
                "output": safe_output,
                "sensitive": spec.sensitive,
                "idempotency_key": key_material,
                "provenance": validated_output.get("provenance", "careflow-tool-gateway"),
            },
        )
        idem = IdempotencyKey(
            tenant_id=self.context.tenant_id,
            key=key_material,
            endpoint=endpoint,
            user_id=self.context.actor_id,
            response=validated_output,
        )
        try:
            with self.db.begin_nested():
                self.db.add(idem)
                self.db.flush()
        except IntegrityError:
            existing = self.db.scalar(
                select(IdempotencyKey).where(
                    IdempotencyKey.tenant_id == self.context.tenant_id,
                    IdempotencyKey.key == key_material,
                    IdempotencyKey.endpoint == endpoint,
                )
            )
            if existing:
                response = dict(existing.response)
                response["idempotent_replay"] = True
                return response
            raise
        return validated_output
