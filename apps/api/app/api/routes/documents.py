from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.db.models import Document, User
from app.db.session import get_db
from app.schemas.documents import DocumentListResponse, DocumentOut, DocumentReviewRequest
from app.services.documents import DocumentIntelligenceService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    user: User = Depends(
        require_roles("operations_admin", "care_coordinator", "claims_specialist")
    ),
    db: Session = Depends(get_db),
):
    data = await file.read()
    service = DocumentIntelligenceService(db, get_settings())
    return service.process_upload(
        user=user,
        filename=file.filename or "upload.txt",
        content_type=file.content_type or "application/octet-stream",
        data=data,
    )


@router.get("", response_model=DocumentListResponse)
def list_documents(
    requires_review: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Document).where(Document.tenant_id == user.tenant_id)
    count_stmt = select(func.count(Document.id)).where(Document.tenant_id == user.tenant_id)
    if requires_review is not None:
        stmt = stmt.where(Document.requires_review.is_(requires_review))
        count_stmt = count_stmt.where(Document.requires_review.is_(requires_review))
    items = list(db.scalars(stmt.order_by(Document.created_at.desc()).limit(limit).offset(offset)))
    return {"items": items, "total": db.scalar(count_stmt) or 0}


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.tenant_id == user.tenant_id)
    )
    if not document:
        raise NotFoundError("document", document_id)
    return document


@router.post("/{document_id}/review", response_model=DocumentOut)
def review_document(
    document_id: str,
    request: DocumentReviewRequest,
    user: User = Depends(require_roles("operations_admin", "reviewer")),
    db: Session = Depends(get_db),
):
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.tenant_id == user.tenant_id)
    )
    if not document:
        raise NotFoundError("document", document_id)
    service = DocumentIntelligenceService(db, get_settings())
    return service.apply_review(
        user=user,
        document=document,
        corrections=request.corrections,
        review_status=request.review_status,
        notes=request.notes,
    )
