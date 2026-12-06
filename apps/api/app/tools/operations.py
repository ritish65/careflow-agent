from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Task


def validate_required_fields(inputs: dict[str, Any], required_fields: list[str]) -> dict[str, Any]:
    missing = []
    for field in required_fields:
        value = inputs.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field)
    return {"valid": not missing, "missing_fields": missing}


def compute_deadline(days: int, reason: str) -> dict[str, Any]:
    return {
        "deadline": (datetime.now(UTC) + timedelta(days=days)).isoformat(),
        "days": days,
        "reason": reason,
    }


def render_template(template_name: str, facts: dict[str, Any]) -> dict[str, Any]:
    if template_name == "medical_necessity_summary":
        rendered = (
            f"{facts.get('service_description', 'Requested service')} is requested for "
            f"{facts.get('patient_ref', 'the synthetic patient')} under "
            f"{facts.get('payer_id', 'the synthetic payer')}. "
            f"Relevant diagnosis: {facts.get('diagnosis_summary', 'not yet verified')}. "
            "This draft is limited to verified workflow facts and requires human review."
        )
    elif template_name == "correction_checklist":
        rendered = (
            "1. Verify claim and denial details.\n"
            "2. Attach medical-necessity documentation.\n"
            "3. Link every appeal assertion to the synthetic policy citation.\n"
            "4. Route to a human reviewer before external submission."
        )
    else:
        rendered = "CareFlow operational artifact draft. Human review required."
    return {"rendered": rendered, "template_name": template_name}


def create_task(
    db: Session, tenant_id: str, workflow_id: str | None, args: dict[str, Any]
) -> dict[str, Any]:
    due_at = datetime.fromisoformat(args["due_at"]) if args.get("due_at") else None
    task = Task(
        tenant_id=tenant_id,
        workflow_id=workflow_id,
        title=args["title"],
        description=args.get("description", ""),
        assigned_role=args.get("assigned_role", "care_coordinator"),
        due_at=due_at,
        compensation_action={
            "action": "mark_cancelled",
            "reason": "compensation for reversible task creation",
        },
    )
    db.add(task)
    db.flush()
    return {"task_id": task.id, "status": task.status}


def finalize_operational_artifact(args: dict[str, Any]) -> dict[str, Any]:
    # This is a controlled synthetic finalization marker. It does not submit anything externally.
    return {
        "artifact_id": args["artifact_id"],
        "finalized": True,
        "external_submission": False,
        "provenance": "careflow-controlled-finalization/no-external-submission",
    }
