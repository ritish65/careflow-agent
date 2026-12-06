from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.services.policy_retrieval import PolicyRetriever

router = APIRouter(prefix="/policies", tags=["policies"])


@router.get("/search")
def search_policies(
    query: str = Query(min_length=2, max_length=1000),
    payer_id: str | None = None,
    procedure_code: str | None = None,
    limit: int = Query(default=5, ge=1, le=10),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    results = PolicyRetriever(db).search(
        tenant_id=user.tenant_id,
        query=query,
        payer_id=payer_id,
        procedure_code=procedure_code,
        limit=limit,
    )
    return {"items": results, "total": len(results)}
