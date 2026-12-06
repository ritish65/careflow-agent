import hashlib
import re
from pathlib import Path
from uuid import uuid4

from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.agents.safety import scan_text_safety
from app.core.config import Settings
from app.core.errors import ValidationError
from app.db.models import Document, User
from app.services.audit import AuditService
from app.tools.gateway import ToolContext, ToolGateway

ALLOWED_EXTENSIONS = {".txt", ".pdf"}
ALLOWED_CONTENT_TYPES = {"text/plain", "application/pdf", "application/octet-stream"}
EXECUTABLE_MAGIC = {b"MZ", b"\x7fELF"}


class DocumentIntelligenceService:
    def __init__(self, db: Session, settings: Settings):
        self.db = db
        self.settings = settings
        self.audit = AuditService(db)

    def process_upload(
        self, *, user: User, filename: str, content_type: str, data: bytes
    ) -> Document:
        self._validate_upload(filename=filename, content_type=content_type, data=data)
        text = self._extract_text(filename=filename, data=data)
        gateway = ToolGateway(
            self.db,
            self.audit,
            ToolContext(
                tenant_id=user.tenant_id,
                actor_id=user.id,
                actor_type="user",
                role=user.role,
                workflow_id=None,
                approval_status="not_required",
            ),
        )
        safety_findings = scan_text_safety(text)
        redaction = gateway.call(
            "redact_phi",
            {"text": text},
            idempotency_key=f"v1:redact:{hashlib.sha256(data).hexdigest()}",
        )
        safety_findings.extend(redaction["findings"])
        redacted_text = redaction["redacted_text"]
        classification = gateway.call(
            "classify_document",
            {"text": redacted_text, "filename": filename},
            idempotency_key=f"v1:classify:{hashlib.sha256(data).hexdigest()}",
        )
        extraction = gateway.call(
            "extract_form_fields",
            {"text": redacted_text, "document_type": classification["document_type"]},
            idempotency_key=f"v1:extract:{hashlib.sha256(data).hexdigest()}",
        )
        confidence = gateway.call(
            "compute_extraction_confidence",
            {
                "fields": extraction["fields"],
                "document_type": classification["document_type"],
                "safety_findings": safety_findings,
            },
            idempotency_key=f"v2:confidence:{hashlib.sha256(data).hexdigest()}",
        )
        document_id = f"doc_{uuid4().hex[:20]}"
        digest = hashlib.sha256(data).hexdigest()
        safe_filename = re.sub(r"[^A-Za-z0-9_.-]", "_", filename)
        storage_dir = Path(self.settings.object_store_path) / user.tenant_id
        storage_dir.mkdir(parents=True, exist_ok=True)
        storage_path = storage_dir / f"{document_id}-{safe_filename}"
        storage_path.write_bytes(data)
        requires_review = bool(confidence["requires_review"])
        document = Document(
            id=document_id,
            tenant_id=user.tenant_id,
            filename=filename,
            content_type=content_type,
            sha256=digest,
            storage_path=str(storage_path),
            document_type=classification["document_type"],
            extracted_text_redacted=redacted_text,
            extraction={
                "fields": extraction["fields"],
                "classification": classification,
                "review_reasons": confidence["reasons"],
            },
            confidence=confidence["confidence"],
            requires_review=requires_review,
            review_status="pending" if requires_review else "not_required",
            safety_findings=safety_findings,
            uploaded_by=user.id,
        )
        self.db.add(document)
        self.db.flush()
        if requires_review:
            gateway.call(
                "create_task",
                {
                    "title": f"Review extracted document {filename}",
                    "description": (
                        "Low-confidence, missing-field, or safety finding requires human review."
                    ),
                    "assigned_role": "reviewer",
                },
                idempotency_key=f"document-review-task:{document.id}",
            )
        self.audit.record(
            tenant_id=user.tenant_id,
            event_type="document_uploaded",
            actor_type="user",
            actor_id=user.id,
            payload={
                "document_id": document.id,
                "filename": filename,
                "document_type": document.document_type,
                "requires_review": requires_review,
                "confidence": document.confidence,
                "sha256": digest,
            },
        )
        self.db.commit()
        return document

    def apply_review(
        self,
        *,
        user: User,
        document: Document,
        corrections: dict[str, str],
        review_status: str,
        notes: str | None,
    ) -> Document:
        fields = document.extraction.get("fields", [])
        corrected = 0
        for field in fields:
            if field.get("name") in corrections:
                field["value"] = corrections[field["name"]]
                field["validation_status"] = "reviewer_corrected"
                field["confidence"] = 1.0
                corrected += 1
        document.extraction["fields"] = fields
        document.extraction["review_notes"] = notes
        document.extraction["reviewed_by"] = user.id
        document.review_status = review_status
        document.requires_review = False
        self.audit.record(
            tenant_id=user.tenant_id,
            event_type="document_reviewed",
            actor_type="user",
            actor_id=user.id,
            payload={
                "document_id": document.id,
                "review_status": review_status,
                "corrected_field_count": corrected,
                "corrected_fields": sorted(corrections),
            },
        )
        self.db.commit()
        return document

    def _validate_upload(self, *, filename: str, content_type: str, data: bytes) -> None:
        suffix = Path(filename).suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            raise ValidationError(
                "Unsupported file extension", {"allowed": sorted(ALLOWED_EXTENSIONS)}
            )
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise ValidationError("Unsupported content type", {"content_type": content_type})
        if not data:
            raise ValidationError("Empty files are not accepted")
        if len(data) > self.settings.max_upload_bytes:
            raise ValidationError(
                "File exceeds maximum upload size",
                {"max_upload_bytes": self.settings.max_upload_bytes},
            )
        if any(data.startswith(magic) for magic in EXECUTABLE_MAGIC):
            raise ValidationError("Executable files are not accepted")

    def _extract_text(self, *, filename: str, data: bytes) -> str:
        suffix = Path(filename).suffix.lower()
        if suffix == ".txt":
            return data.decode("utf-8", errors="replace")
        try:
            from io import BytesIO

            reader = PdfReader(BytesIO(data))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            raise ValidationError("PDF text extraction failed", {"error": str(exc)}) from exc
        if not text.strip():
            raise ValidationError(
                "No extractable text found; OCR is not enabled in the local deterministic pipeline"
            )
        return text
