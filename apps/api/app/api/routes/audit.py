from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.errors import NotFoundError
from app.db.models import AuditEvent, User, Workflow
from app.db.session import get_db
from app.schemas.common import AuditEventOut

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/workflows/{workflow_id}", response_model=list[AuditEventOut])
def workflow_audit(
    workflow_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AuditEvent]:
    workflow = db.scalar(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.tenant_id == user.tenant_id)
    )
    if not workflow:
        raise NotFoundError("workflow", workflow_id)
    return list(
        db.scalars(
            select(AuditEvent)
            .where(AuditEvent.tenant_id == user.tenant_id, AuditEvent.workflow_id == workflow_id)
            .order_by(AuditEvent.id)
        )
    )
