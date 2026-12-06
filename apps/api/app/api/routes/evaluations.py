from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.db.models import EvaluationRun, User
from app.db.session import get_db
from app.schemas.evaluation import EvaluationListResponse, EvaluationRunOut, EvaluationRunRequest
from app.services.evaluation import AgentTrajectoryEvaluator

router = APIRouter(prefix="/evals", tags=["evaluations"])


@router.post("/agent-trajectories", response_model=EvaluationRunOut, status_code=201)
def run_agent_trajectory_eval(
    request: EvaluationRunRequest,
    user: User = Depends(require_roles("operations_admin")),
    db: Session = Depends(get_db),
):
    return AgentTrajectoryEvaluator(db, get_settings()).run_suite(
        user=user, suite_name=request.suite_name
    )


@router.get("", response_model=EvaluationListResponse)
def list_evaluations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(EvaluationRun).where(EvaluationRun.tenant_id == user.tenant_id)
    count_stmt = select(func.count(EvaluationRun.id)).where(
        EvaluationRun.tenant_id == user.tenant_id
    )
    items = list(
        db.scalars(stmt.order_by(EvaluationRun.created_at.desc()).limit(limit).offset(offset))
    )
    return {"items": items, "total": db.scalar(count_stmt) or 0}


@router.get("/{evaluation_id}", response_model=EvaluationRunOut)
def get_evaluation(
    evaluation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = db.scalar(
        select(EvaluationRun).where(
            EvaluationRun.id == evaluation_id, EvaluationRun.tenant_id == user.tenant_id
        )
    )
    if not run:
        raise NotFoundError("evaluation", evaluation_id)
    return run
