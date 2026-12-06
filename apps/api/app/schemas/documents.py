from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExtractedField(BaseModel):
    name: str
    value: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_region: str
    validation_status: str


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    filename: str
    content_type: str
    sha256: str
    document_type: str
    extraction: dict[str, Any]
    confidence: float
    requires_review: bool
    review_status: str
    safety_findings: list[dict[str, Any]]
    uploaded_by: str
    created_at: datetime


class DocumentReviewRequest(BaseModel):
    corrections: dict[str, str] = Field(default_factory=dict)
    review_status: str = Field(pattern="^(approved|corrected|rejected)$")
    notes: str | None = Field(default=None, max_length=2000)


class DocumentListResponse(BaseModel):
    items: list[DocumentOut]
    total: int
