from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import actor_from_user, require_roles
from app.core.config import get_settings
from app.db.models import User
from app.db.session import get_db
from app.schemas.workflow import ClaimAnalyzeRequest, WorkflowOut, WorkflowType
from app.workflow.orchestrator import WorkflowOrchestrator

router = APIRouter(prefix="/claims", tags=["claims"])


@router.post("/analyze", response_model=WorkflowOut, status_code=201)
def analyze_claim(
    request: ClaimAnalyzeRequest,
    user: User = Depends(require_roles("operations_admin", "claims_specialist")),
    db: Session = Depends(get_db),
):
    workflow = WorkflowOrchestrator(db, get_settings()).create_workflow(
        actor=actor_from_user(user),
        workflow_type=WorkflowType.CLAIM_DENIAL_ANALYSIS,
        patient_ref=None,
        inputs=request.model_dump(),
    )
    return workflow
