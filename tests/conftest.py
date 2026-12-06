import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

TEST_DB = Path("var/test-careflow.db")
TEST_DB.parent.mkdir(parents=True, exist_ok=True)
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["CAREFLOW_ENVIRONMENT"] = "test"
os.environ["CAREFLOW_DATABASE_URL"] = "sqlite:///./var/test-careflow.db"
os.environ["CAREFLOW_AUTO_CREATE_TABLES"] = "true"
os.environ["CAREFLOW_SEED_DEMO_DATA"] = "true"
os.environ["CAREFLOW_OBJECT_STORE_PATH"] = "./var/test-objects"
os.environ["CAREFLOW_RATE_LIMIT_REQUESTS"] = "2000"
os.environ["CAREFLOW_JWT_SECRET_KEY"] = "test-secret-key-with-at-least-24-chars"

from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.seed import seed_demo_data  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_demo_data(db, get_settings())
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/v1/auth/login",
        json={"email": email, "password": "CareflowDemo!2026"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def prior_auth_payload(**overrides):
    payload = {
        "workflow_type": "prior_authorization",
        "patient_ref": "Patient/synthetic-123",
        "inputs": {
            "patient_ref": "Patient/synthetic-123",
            "procedure_code": "70551",
            "payer_id": "SYNTH-PAYER-A",
            "service_description": "MRI brain without contrast",
            "clinical_notes": (
                "Synthetic encounter documents persistent headaches and provider-ordered "
                "MRI brain without contrast."
            ),
        },
    }
    payload["inputs"].update(overrides)
    return payload
