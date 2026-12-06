import json
from functools import lru_cache
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[4]
FHIR_FIXTURE_ROOT = PROJECT_ROOT / "data" / "synthetic_fhir"


def normalize_patient_ref(patient_ref: str) -> str:
    return patient_ref if patient_ref.startswith("Patient/") else f"Patient/{patient_ref}"


def patient_id(patient_ref: str) -> str:
    return normalize_patient_ref(patient_ref).split("/", 1)[1]


@lru_cache(maxsize=1)
def load_fixture_index() -> dict[str, Any]:
    patient = json.loads(
        (FHIR_FIXTURE_ROOT / "patient-synthetic-123.json").read_text(encoding="utf-8")
    )
    coverage = json.loads(
        (FHIR_FIXTURE_ROOT / "coverage-synthetic-123.json").read_text(encoding="utf-8")
    )
    encounter = json.loads(
        (FHIR_FIXTURE_ROOT / "encounter-synthetic-123.json").read_text(encoding="utf-8")
    )
    conditions = json.loads(
        (FHIR_FIXTURE_ROOT / "conditions-synthetic-123.json").read_text(encoding="utf-8")
    )
    medications = json.loads(
        (FHIR_FIXTURE_ROOT / "medications-synthetic-123.json").read_text(encoding="utf-8")
    )
    return {
        "patients": {patient["id"]: patient},
        "coverages": [coverage],
        "encounters": {encounter["id"]: encounter},
        "conditions": conditions,
        "medications": medications,
    }


class FHIRFixtureService:
    """Fixture-backed FHIR R4-like service containing only synthetic data."""

    provenance = "fixture://synthetic-fhir-r4"

    def search_patient(self, patient_ref: str) -> dict[str, Any] | None:
        return load_fixture_index()["patients"].get(patient_id(patient_ref))

    def get_coverage(self, patient_ref: str, payer_id: str) -> dict[str, Any] | None:
        normalized = normalize_patient_ref(patient_ref)
        for coverage in load_fixture_index()["coverages"]:
            payor_ids = [p.get("identifier") for p in coverage.get("payor", [])]
            if (
                coverage.get("beneficiary", {}).get("reference") == normalized
                and payer_id in payor_ids
            ):
                return coverage
        return None

    def get_encounter(self, patient_ref: str) -> dict[str, Any] | None:
        normalized = normalize_patient_ref(patient_ref)
        for encounter in load_fixture_index()["encounters"].values():
            if encounter.get("subject", {}).get("reference") == normalized:
                return encounter
        return None

    def get_conditions(self, patient_ref: str) -> list[dict[str, Any]]:
        normalized = normalize_patient_ref(patient_ref)
        return [
            condition
            for condition in load_fixture_index()["conditions"]
            if condition.get("subject", {}).get("reference") == normalized
        ]

    def get_medication_requests(self, patient_ref: str) -> list[dict[str, Any]]:
        normalized = normalize_patient_ref(patient_ref)
        return [
            medication
            for medication in load_fixture_index()["medications"]
            if medication.get("subject", {}).get("reference") == normalized
        ]
