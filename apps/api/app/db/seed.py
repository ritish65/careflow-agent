import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.models import Claim, Policy, User
from app.db.session import engine

PROJECT_ROOT = Path(__file__).resolve().parents[4]
DATA_ROOT = PROJECT_ROOT / "data"

DEMO_USERS = [
    ("admin@careflow.demo", "Operations Administrator", "operations_admin"),
    ("coordinator@careflow.demo", "Care Coordinator", "care_coordinator"),
    ("reviewer@careflow.demo", "Clinical Operations Reviewer", "reviewer"),
    ("claims@careflow.demo", "Claims Specialist", "claims_specialist"),
    ("auditor@careflow.demo", "Audit Reader", "auditor"),
]


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


def seed_demo_data(db: Session, settings: Settings) -> None:
    tenant_id = settings.demo_tenant_id
    password_hash = hash_password(settings.demo_password)
    for email, full_name, role in DEMO_USERS:
        exists = db.scalar(select(User).where(User.tenant_id == tenant_id, User.email == email))
        if not exists:
            db.add(
                User(
                    tenant_id=tenant_id,
                    email=email,
                    full_name=full_name,
                    password_hash=password_hash,
                    role=role,
                )
            )

    other_user = db.scalar(
        select(User).where(User.tenant_id == "tenant-other", User.email == "admin@other.demo")
    )
    if not other_user:
        db.add(
            User(
                tenant_id="tenant-other",
                email="admin@other.demo",
                full_name="Other Tenant Admin",
                password_hash=password_hash,
                role="operations_admin",
            )
        )

    policies_path = DATA_ROOT / "synthetic_policies" / "policies.json"
    for policy_data in json.loads(policies_path.read_text(encoding="utf-8")):
        existing_policy = db.scalar(
            select(Policy).where(
                Policy.tenant_id == tenant_id,
                Policy.policy_key == policy_data["policy_key"],
                Policy.section == policy_data["section"],
            )
        )
        if not existing_policy:
            db.add(Policy(tenant_id=tenant_id, synthetic=True, **policy_data))

    claims_path = DATA_ROOT / "synthetic_claims" / "claims.json"
    for claim_data in json.loads(claims_path.read_text(encoding="utf-8")):
        existing_claim = db.scalar(
            select(Claim).where(
                Claim.tenant_id == tenant_id,
                Claim.claim_number == claim_data["claim_number"],
            )
        )
        if not existing_claim:
            db.add(Claim(tenant_id=tenant_id, **claim_data))

    db.commit()
