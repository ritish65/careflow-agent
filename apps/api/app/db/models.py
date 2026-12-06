import itertools
import time
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.ext.mutable import MutableDict, MutableList
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:24]}"


_event_counter = itertools.count()


def ordered_event_id() -> str:
    # Time + process-local monotonic sequence. PostgreSQL BIGSERIAL should replace this
    # in multi-writer deployments, but this is deterministic for local and test runners.
    return f"evt_{time.time_ns():016x}{next(_event_counter):012x}{uuid4().hex[:8]}"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("usr"))
    tenant_id: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    role: Mapped[str] = mapped_column(String(80), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Workflow(Base, TimestampMixin):
    __tablename__ = "workflows"
    __table_args__ = (
        Index("ix_workflows_tenant_status", "tenant_id", "status"),
        Index("ix_workflows_tenant_type", "tenant_id", "workflow_type"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("wf"))
    tenant_id: Mapped[str] = mapped_column(String(80), nullable=False)
    workflow_type: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(80), nullable=False)
    patient_ref: Mapped[str | None] = mapped_column(String(160), nullable=True)
    requesting_user_id: Mapped[str] = mapped_column(String(40), nullable=False)
    state: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(JSON()), nullable=False, default=dict
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    approvals: Mapped[list["Approval"]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan"
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_tenant_workflow", "tenant_id", "workflow_id"),
        Index("ix_audit_tenant_type", "tenant_id", "event_type"),
    )

    id: Mapped[str] = mapped_column(String(48), primary_key=True, default=ordered_event_id)
    tenant_id: Mapped[str] = mapped_column(String(80), nullable=False)
    workflow_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class Approval(Base, TimestampMixin):
    __tablename__ = "approvals"
    __table_args__ = (Index("ix_approvals_tenant_status", "tenant_id", "status"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("appr"))
    tenant_id: Mapped[str] = mapped_column(String(80), nullable=False)
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False
    )
    artifact_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    reviewer_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    workflow: Mapped[Workflow] = relationship(back_populates="approvals")


class Document(Base, TimestampMixin):
    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_tenant_review", "tenant_id", "requires_review", "review_status"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("doc"))
    tenant_id: Mapped[str] = mapped_column(String(80), nullable=False)
    filename: Mapped[str] = mapped_column(String(300), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    document_type: Mapped[str] = mapped_column(String(120), nullable=False)
    extracted_text_redacted: Mapped[str] = mapped_column(Text, nullable=False, default="")
    extraction: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(JSON()), nullable=False, default=dict
    )
    confidence: Mapped[float] = mapped_column(nullable=False, default=0.0)
    requires_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    review_status: Mapped[str] = mapped_column(String(40), nullable=False, default="not_required")
    safety_findings: Mapped[list] = mapped_column(
        MutableList.as_mutable(JSON()), nullable=False, default=list
    )
    uploaded_by: Mapped[str] = mapped_column(String(40), nullable=False)


class Policy(Base, TimestampMixin):
    __tablename__ = "policies"
    __table_args__ = (Index("ix_policies_tenant_payer", "tenant_id", "payer_id"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("pol"))
    tenant_id: Mapped[str] = mapped_column(String(80), nullable=False)
    payer_id: Mapped[str] = mapped_column(String(100), nullable=False)
    policy_key: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    section: Mapped[str] = mapped_column(String(160), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    procedure_codes: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    requirements: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    effective_date: Mapped[str] = mapped_column(String(20), nullable=False)
    synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Claim(Base, TimestampMixin):
    __tablename__ = "claims"
    __table_args__ = (
        UniqueConstraint("tenant_id", "claim_number", name="uq_claims_tenant_number"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("clm"))
    tenant_id: Mapped[str] = mapped_column(String(80), nullable=False)
    claim_number: Mapped[str] = mapped_column(String(80), nullable=False)
    patient_ref: Mapped[str] = mapped_column(String(160), nullable=False)
    payer_id: Mapped[str] = mapped_column(String(100), nullable=False)
    procedure_code: Mapped[str] = mapped_column(String(40), nullable=False)
    diagnosis_codes: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    denial_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    denial_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(80), nullable=False, default="denied")
    documentation: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class Task(Base, TimestampMixin):
    __tablename__ = "tasks"
    __table_args__ = (Index("ix_tasks_tenant_status", "tenant_id", "status"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("task"))
    tenant_id: Mapped[str] = mapped_column(String(80), nullable=False)
    workflow_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="open")
    assigned_role: Mapped[str] = mapped_column(
        String(80), nullable=False, default="care_coordinator"
    )
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    compensation_action: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("eval"))
    tenant_id: Mapped[str] = mapped_column(String(80), nullable=False)
    suite_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    metrics: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    results: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_by: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    __table_args__ = (
        UniqueConstraint("tenant_id", "key", "endpoint", name="uq_idempotency_scope"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("idem"))
    tenant_id: Mapped[str] = mapped_column(String(80), nullable=False)
    key: Mapped[str] = mapped_column(String(160), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(240), nullable=False)
    user_id: Mapped[str] = mapped_column(String(40), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    response: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
