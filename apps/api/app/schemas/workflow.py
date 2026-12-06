from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class WorkflowType(StrEnum):
    PRIOR_AUTHORIZATION = "prior_authorization"
    CLAIM_DENIAL_ANALYSIS = "claim_denial_analysis"


class WorkflowCreate(BaseModel):
    workflow_type: WorkflowType
    patient_ref: str | None = Field(default=None, max_length=160)
    inputs: dict[str, Any] = Field(default_factory=dict)


class WorkflowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    workflow_type: str
    status: str
    patient_ref: str | None
    requesting_user_id: str
    state: dict[str, Any]
    version: int
    created_at: datetime
    updated_at: datetime


class WorkflowListResponse(BaseModel):
    items: list[WorkflowOut]
    total: int


class WorkflowActionRequest(BaseModel):
    action: Literal["resume", "retry", "cancel", "update_inputs", "revise"]
    inputs: dict[str, Any] | None = None
    reason: str | None = Field(default=None, max_length=1000)


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    notes: str | None = Field(default=None, max_length=2000)


class ApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    workflow_id: str
    artifact_id: str | None
    action: str
    status: str
    reviewer_id: str | None
    decision_notes: str | None
    created_at: datetime
    decided_at: datetime | None


class PriorAuthPrepareRequest(BaseModel):
    patient_ref: str = Field(min_length=3, max_length=160)
    procedure_code: str = Field(min_length=3, max_length=40)
    payer_id: str = Field(min_length=2, max_length=100)
    service_description: str = Field(min_length=3, max_length=500)
    clinical_notes: str | None = Field(default=None, max_length=10_000)
    document_id: str | None = None


class ClaimAnalyzeRequest(BaseModel):
    claim_number: str = Field(min_length=3, max_length=80)
    notes: str | None = Field(default=None, max_length=5000)
