from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolOutput(BaseModel):
    model_config = ConfigDict(extra="allow")


class SearchPatientInput(ToolInput):
    patient_ref: str = Field(min_length=3, max_length=160)


class PatientOutput(ToolOutput):
    found: bool
    patient: dict[str, Any] | None
    provenance: str


class GetCoverageInput(ToolInput):
    patient_ref: str
    payer_id: str


class CoverageOutput(ToolOutput):
    found: bool
    active: bool
    coverage: dict[str, Any] | None
    provenance: str


class PatientReferenceInput(ToolInput):
    patient_ref: str


class ResourceListOutput(ToolOutput):
    resources: list[dict[str, Any]]
    count: int
    provenance: str


class ValidateRequiredFieldsInput(ToolInput):
    inputs: dict[str, Any]
    required_fields: list[str]


class RequiredFieldsOutput(ToolOutput):
    valid: bool
    missing_fields: list[str]


class SearchPolicyInput(ToolInput):
    query: str = Field(min_length=2, max_length=1000)
    payer_id: str | None = None
    procedure_code: str | None = None
    limit: int = Field(default=3, ge=1, le=10)


class PolicySearchOutput(ToolOutput):
    results: list[dict[str, Any]]
    count: int


class PolicySectionInput(ToolInput):
    policy_id: str


class PolicySectionOutput(ToolOutput):
    found: bool
    policy: dict[str, Any] | None


class RequirementsInput(ToolInput):
    policy_id: str


class RequirementsOutput(ToolOutput):
    requirements: list[dict[str, Any]]
    count: int


class CompareRequirementsInput(ToolInput):
    requirements: list[dict[str, Any]]
    evidence: dict[str, Any]


class CompareRequirementsOutput(ToolOutput):
    satisfied: list[dict[str, Any]]
    missing: list[dict[str, Any]]
    coverage_ratio: float


class ParseDenialCodeInput(ToolInput):
    denial_code: str = Field(min_length=2, max_length=40)


class DenialCodeOutput(ToolOutput):
    original_code: str
    normalized_code: str
    category: str
    description: str
    recommended_action: str
    confidence: float


class ClaimDetailsInput(ToolInput):
    claim_number: str = Field(min_length=3, max_length=80)


class ClaimDetailsOutput(ToolOutput):
    found: bool
    claim: dict[str, Any] | None


class ComputeDeadlineInput(ToolInput):
    days: int = Field(ge=1, le=90)
    reason: str = Field(min_length=3, max_length=200)


class DeadlineOutput(ToolOutput):
    deadline: str
    days: int
    reason: str


class RenderTemplateInput(ToolInput):
    template_name: str = Field(min_length=3, max_length=120)
    facts: dict[str, Any]


class RenderTemplateOutput(ToolOutput):
    rendered: str
    template_name: str


class CreateTaskInput(ToolInput):
    title: str = Field(min_length=3, max_length=240)
    description: str = Field(default="", max_length=3000)
    assigned_role: str = Field(default="care_coordinator", max_length=80)
    due_at: str | None = None


class TaskCreatedOutput(ToolOutput):
    task_id: str
    status: str


class FinalizeArtifactInput(ToolInput):
    artifact_id: str = Field(min_length=3, max_length=120)
    workflow_id: str = Field(min_length=3, max_length=80)
    finalization_type: str = Field(
        pattern="^(prior_auth_packet|appeal_draft|correction_checklist)$"
    )


class FinalizeArtifactOutput(ToolOutput):
    artifact_id: str
    finalized: bool
    external_submission: bool
    provenance: str


class ClassifyDocumentInput(ToolInput):
    text: str = Field(min_length=1, max_length=100_000)
    filename: str = Field(min_length=1, max_length=300)


class DocumentClassificationOutput(ToolOutput):
    document_type: str
    confidence: float
    scores: dict[str, float]


class ExtractFieldsInput(ToolInput):
    text: str = Field(min_length=1, max_length=100_000)
    document_type: str


class ExtractFieldsOutput(ToolOutput):
    fields: list[dict[str, Any]]


class RedactPhiInput(ToolInput):
    text: str = Field(min_length=0, max_length=100_000)


class RedactPhiOutput(ToolOutput):
    redacted_text: str
    findings: list[dict[str, Any]]


class ConfidenceInput(ToolInput):
    fields: list[dict[str, Any]]
    document_type: str = "unknown"
    safety_findings: list[dict[str, Any]] = Field(default_factory=list)


class ConfidenceOutput(ToolOutput):
    confidence: float
    requires_review: bool
    reasons: list[str]


class CompareClaimInput(ToolInput):
    claim: dict[str, Any]
    requirements: list[dict[str, Any]]
