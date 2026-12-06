from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.errors import NotFoundError
from app.db.models import Task, User
from app.db.session import get_db
from app.schemas.common import TaskOut
from app.services.audit import AuditService

router = APIRouter(prefix="/review", tags=["review"])


@router.get("/tasks", response_model=dict)
def list_review_tasks(
    status: str = Query(default="open"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(
        require_roles(
            "operations_admin", "reviewer", "care_coordinator", "claims_specialist", "auditor"
        )
    ),
    db: Session = Depends(get_db),
):
    stmt = select(Task).where(Task.tenant_id == user.tenant_id)
    count_stmt = select(func.count(Task.id)).where(Task.tenant_id == user.tenant_id)
    if status != "all":
        stmt = stmt.where(Task.status == status)
        count_stmt = count_stmt.where(Task.status == status)
    items = list(db.scalars(stmt.order_by(Task.created_at.desc()).limit(limit).offset(offset)))
    return {
        "items": [TaskOut.model_validate(item).model_dump(mode="json") for item in items],
        "total": db.scalar(count_stmt) or 0,
    }


@router.post("/tasks/{task_id}/complete", response_model=TaskOut)
def complete_task(
    task_id: str,
    user: User = Depends(
        require_roles("operations_admin", "reviewer", "care_coordinator", "claims_specialist")
    ),
    db: Session = Depends(get_db),
):
    task = db.scalar(select(Task).where(Task.id == task_id, Task.tenant_id == user.tenant_id))
    if not task:
        raise NotFoundError("task", task_id)
    task.status = "completed"
    task.completed_at = datetime.now(UTC)
    AuditService(db).record(
        tenant_id=user.tenant_id,
        workflow_id=task.workflow_id,
        event_type="review_task_completed",
        actor_type="user",
        actor_id=user.id,
        payload={"task_id": task.id},
    )
    db.commit()
    return task
