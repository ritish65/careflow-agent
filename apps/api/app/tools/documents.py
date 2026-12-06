import re
from typing import Any

from app.agents.safety import redact_phi

DOCUMENT_KEYWORDS = {
    "prior_auth_form": {"prior", "authorization", "procedure", "ordering", "member"},
    "referral_letter": {"referral", "referred", "specialist"},
    "insurance_document": {"coverage", "member", "payer", "subscriber"},
    "claim_remittance": {"claim", "denial", "remittance", "adjustment"},
    "clinical_note": {"assessment", "plan", "history", "examination"},
}

FIELD_PATTERNS = {
    "patient_ref": re.compile(r"Patient\s*Reference\s*:\s*(Patient/[A-Za-z0-9-]+)", re.IGNORECASE),
    "member_id": re.compile(r"Member\s*ID\s*:\s*([A-Z0-9-]+)", re.IGNORECASE),
    "procedure_code": re.compile(r"Procedure\s*Code\s*:\s*(\d{4,5}|[A-Z]\d{4})", re.IGNORECASE),
    "diagnosis_code": re.compile(
        r"Diagnosis\s*Code\s*:\s*([A-Z]\d{2}(?:\.\d{1,2})?)", re.IGNORECASE
    ),
    "ordering_provider": re.compile(r"Ordering\s*Provider\s*:\s*([^\n]+)", re.IGNORECASE),
    "service_description": re.compile(r"Service\s*Description\s*:\s*([^\n]+)", re.IGNORECASE),
    "claim_number": re.compile(r"Claim\s*(?:Number|#)\s*:\s*([A-Z0-9-]+)", re.IGNORECASE),
}


def classify_document(text: str, filename: str) -> dict[str, Any]:
    tokens = set(re.findall(r"[a-z0-9]+", f"{filename} {text}".lower()))
    scores: dict[str, float] = {}
    for doc_type, keywords in DOCUMENT_KEYWORDS.items():
        overlap = len(tokens & keywords)
        scores[doc_type] = round(overlap / max(1, len(keywords)), 4)
    document_type, score = max(scores.items(), key=lambda item: item[1])
    if score < 0.2:
        document_type = "unknown"
    return {"document_type": document_type, "confidence": max(0.35, score), "scores": scores}


def extract_form_fields(text: str, document_type: str) -> dict[str, Any]:
    fields: list[dict[str, Any]] = []
    for name, pattern in FIELD_PATTERNS.items():
        match = pattern.search(text)
        value = match.group(1).strip() if match else None
        confidence = 0.94 if match else 0.0
        if value and len(value) > 120:
            value = value[:120]
            confidence = 0.65
        fields.append(
            {
                "name": name,
                "value": value,
                "confidence": confidence,
                "evidence_region": "text-line" if match else "not-found",
                "validation_status": "extracted" if match else "missing",
            }
        )
    return {"fields": fields, "document_type": document_type}


def redact_document_phi(text: str) -> dict[str, Any]:
    redacted, findings = redact_phi(text)
    return {"redacted_text": redacted, "findings": findings}


def compute_extraction_confidence(
    fields: list[dict[str, Any]],
    safety_findings: list[dict[str, Any]],
    document_type: str = "unknown",
) -> dict[str, Any]:
    required_by_type = {
        "prior_auth_form": {"patient_ref", "member_id", "procedure_code"},
        "claim_remittance": {"claim_number", "procedure_code"},
        "referral_letter": {"patient_ref", "ordering_provider"},
        "insurance_document": {"member_id", "patient_ref"},
    }
    required_names = required_by_type.get(document_type, {"procedure_code"})
    relevant = [field for field in fields if field["name"] in required_names]
    if not relevant:
        return {
            "confidence": 0.0,
            "requires_review": True,
            "reasons": ["no relevant fields extracted"],
        }
    mean_confidence = sum(field.get("confidence", 0.0) for field in relevant) / len(relevant)
    missing_required = [field["name"] for field in relevant if not field.get("value")]
    reasons = []
    if missing_required:
        reasons.append(f"missing fields: {', '.join(missing_required)}")
    if safety_findings:
        reasons.append("safety findings require review")
    confidence = round(max(0.0, mean_confidence - (0.25 if safety_findings else 0.0)), 4)
    if confidence < 0.78 and "confidence below review threshold" not in reasons:
        reasons.append("confidence below review threshold")
    return {
        "confidence": confidence,
        "requires_review": bool(missing_required or safety_findings or confidence < 0.78),
        "reasons": reasons,
    }
