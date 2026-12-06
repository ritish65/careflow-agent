from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class APIError(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = {}
    request_id: str | None = None


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    workflow_id: str | None
    event_type: str
    actor_type: str
    actor_id: str
    payload: dict[str, Any]
    created_at: datetime


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    workflow_id: str | None
    title: str
    description: str
    status: str
    assigned_role: str
    due_at: datetime | None
    created_at: datetime
