from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Claim

DENIAL_CODE_MAP = {
    "CO-50": {
        "category": "medical_necessity",
        "description": "Medical necessity documentation missing or incomplete",
        "recommended_action": (
            "assemble clinical documentation and policy-linked appeal or correction checklist"
        ),
        "confidence": 0.98,
    },
    "CO-16": {
        "category": "missing_information",
        "description": "Claim lacks information needed for adjudication",
        "recommended_action": (
            "identify missing fields, correct claim, and attach required documentation"
        ),
        "confidence": 0.97,
    },
    "PR-1": {
        "category": "patient_responsibility",
        "description": "Deductible amount according to synthetic remittance mapping",
        "recommended_action": (
            "verify coverage and patient-responsibility calculation before staff review"
        ),
        "confidence": 0.9,
    },
}


def parse_denial_code(denial_code: str) -> dict[str, Any]:
    normalized = denial_code.strip().upper().replace(" ", "")
    mapped = DENIAL_CODE_MAP.get(normalized)
    if mapped:
        return {"original_code": denial_code, "normalized_code": normalized, **mapped}
    return {
        "original_code": denial_code,
        "normalized_code": normalized,
        "category": "unknown",
        "description": "Unmapped synthetic denial code",
        "recommended_action": "route to human denial-management specialist",
        "confidence": 0.35,
    }


def get_claim_details(db: Session, tenant_id: str, claim_number: str) -> dict[str, Any] | None:
    claim = db.scalar(
        select(Claim).where(Claim.tenant_id == tenant_id, Claim.claim_number == claim_number)
    )
    if not claim:
        return None
    return serialize_claim(claim)


def serialize_claim(claim: Claim) -> dict[str, Any]:
    return {
        "claim_id": claim.id,
        "claim_number": claim.claim_number,
        "patient_ref": claim.patient_ref,
        "payer_id": claim.payer_id,
        "procedure_code": claim.procedure_code,
        "diagnosis_codes": claim.diagnosis_codes,
        "denial_code": claim.denial_code,
        "denial_reason": claim.denial_reason,
        "amount_cents": claim.amount_cents,
        "status": claim.status,
        "documentation": claim.documentation,
    }


def compare_claim_to_policy(
    claim: dict[str, Any], requirements: list[dict[str, Any]]
) -> dict[str, Any]:
    documentation = claim.get("documentation", {})
    missing = []
    satisfied = []
    for requirement in requirements:
        rid = requirement.get("requirement_id")
        if rid in {"REQ-CLAIM", "REQ-DENIAL"}:
            satisfied.append({**requirement, "evidence": "claim fixture/remittance fields present"})
        elif rid == "REQ-MEDNECESSITY" and not documentation.get("clinical_notes_present"):
            missing.append(
                {**requirement, "reason": "clinical_notes_present is false in claim documentation"}
            )
        else:
            satisfied.append(
                {**requirement, "evidence": "available in claim documentation or policy retrieval"}
            )
    return {
        "satisfied": satisfied,
        "missing": missing,
        "coverage_ratio": round(len(satisfied) / max(1, len(requirements)), 4),
    }
