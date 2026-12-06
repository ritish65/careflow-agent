from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EvaluationRunRequest(BaseModel):
    suite_name: str = Field(default="agent_trajectories", max_length=120)


class EvaluationRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    suite_name: str
    status: str
    metrics: dict[str, Any]
    results: list[dict[str, Any]]
    created_by: str
    created_at: datetime


class EvaluationListResponse(BaseModel):
    items: list[EvaluationRunOut]
    total: int
