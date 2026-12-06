from typing import Any

from sqlalchemy.orm import Session

from app.core.metrics import WORKFLOW_EVENTS
from app.db.models import AuditEvent


class AuditService:
    def __init__(self, db: Session):
        self.db = db

    def record(
        self,
        *,
        tenant_id: str,
        event_type: str,
        actor_type: str,
        actor_id: str,
        workflow_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            tenant_id=tenant_id,
            workflow_id=workflow_id,
            event_type=event_type,
            actor_type=actor_type,
            actor_id=actor_id,
            payload=payload or {},
        )
        self.db.add(event)
        WORKFLOW_EVENTS.labels(event_type=event_type).inc()
        return event
