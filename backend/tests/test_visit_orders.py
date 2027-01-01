"""Tests for Visit Lab Order and Prescription Order Stubs.

Needs local PostgreSQL with migrations applied; skips if unavailable.
Every test runs inside a transaction that is rolled back.
"""

from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.audit import AuditLog
from app.core.config import get_settings
from app.core.db import engine, get_db
from app.core.security import create_local_dev_token
from app.main import create_app
from app.modules.admin_config.models import Department
from app.modules.clinical.models import Visit, VisitStatus
from app.modules.lab.models import LabTest
from app.modules.patients.models import Patient
from app.modules.pharmacy.models import Drug

API = "/api/v1"
DOCTOR_PERMS = ["lab_order.read", "lab_order.write", "prescription.read", "prescription.write"]


@pytest.fixture
def db():
    try:
        connection = engine.connect()
        connection.execute(text("SELECT 1 FROM lab_orders LIMIT 1"))
        connection.rollback()
    except Exception:
        pytest.skip("No migrated PostgreSQL available")
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def api(db, monkeypatch):
    monkeypatch.setenv("ENV", "local")
    monkeypatch.setenv("AUTH_MODE", "local_dev")
    monkeypatch.setenv("LOCAL_DEV_JWT_SECRET", "test-secret-key-at-least-32-bytes-long")
    get_settings.cache_clear()
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    get_settings.cache_clear()


def _auth(permissions: list[str], user_id: str = "doc-1") -> dict[str, str]:
    token = create_local_dev_token(user_id, ["doctor"], permissions)
    return {"Authorization": f"Bearer {token}"}


def _seed(db: Session):
    dept = Department(code=f"MED-{uuid4().hex[:4]}", name="Internal Medicine")
    db.add(dept)
    db.flush()

    patient = Patient(
        mrn=f"MRN-{uuid4().hex[:6]}",
        first_name="Dawit",
        father_name="Bekele",
        date_of_birth=date(1988, 3, 12),
        sex="male",
        phone="+251911223344",
    )
    db.add(patient)
    db.flush()

    open_visit = Visit(
        patient_id=patient.id,
        doctor_user_id="doc-1",
        doctor_name="Dr. Hana",
        department_id=dept.id,
        visit_date=datetime.now(UTC),
        status=VisitStatus.IN_CONSULTATION.value,
        chief_complaint="Fever and cough",
    )
    closed_visit = Visit(
        patient_id=patient.id,
        doctor_user_id="doc-1",
        doctor_name="Dr. Hana",
        department_id=dept.id,
        visit_date=datetime.now(UTC),
        status=VisitStatus.CLOSED.value,
        chief_complaint="Follow-up",
    )
    test_cbc = LabTest(
        code=f"CBC-{uuid4().hex[:4]}",
        name="Complete Blood Count",
        category="Hematology",
        is_active=True,
    )
    test_inactive = LabTest(
        code=f"OLD-{uuid4().hex[:4]}",
        name="Deprecated Test",
        is_active=False,
    )
    drug_amox = Drug(
        code=f"AMX-{uuid4().hex[:4]}",
        name="Amoxicillin 500mg Capsule",
        form="Capsule",
        strength="500mg",
        is_active=True,
    )
    drug_para = Drug(
        code=f"PCM-{uuid4().hex[:4]}",
        name="Paracetamol 500mg Tablet",
        form="Tablet",
        strength="500mg",
        is_active=True,
    )
    db.add_all([open_visit, closed_visit, test_cbc, test_inactive, drug_amox, drug_para])
    db.flush()
    return {
        "patient": patient,
        "open_visit": open_visit,
        "closed_visit": closed_visit,
        "test_cbc": test_cbc,
        "test_inactive": test_inactive,
        "drug_amox": drug_amox,
        "drug_para": drug_para,
    }


def test_visit_orders_require_permissions(api: TestClient):
    visit_id = uuid4()
    res_unauth = api.post(
        f"{API}/visits/{visit_id}/lab-orders",
        json={"lab_test_id": str(uuid4())},
    )
    assert res_unauth.status_code == 401
    assert (
        api.post(
            f"{API}/visits/{visit_id}/lab-orders",
            json={"lab_test_id": str(uuid4())},
            headers=_auth(["patient.read"]),
        ).status_code
        == 403
    )
    assert (
        api.post(
            f"{API}/visits/{visit_id}/prescriptions",
            json={"items": []},
            headers=_auth(["patient.read"]),
        ).status_code
        == 403
    )


def test_create_and_list_lab_orders(api: TestClient, db: Session):
    s = _seed(db)
    headers = _auth(DOCTOR_PERMS)

    res = api.post(
        f"{API}/visits/{s['open_visit'].id}/lab-orders",
        json={"lab_test_id": str(s["test_cbc"].id), "notes": "Urgent CBC"},
        headers=headers,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["visit_id"] == str(s["open_visit"].id)
    assert body["patient_id"] == str(s["patient"].id)
    assert body["lab_test_id"] == str(s["test_cbc"].id)
    assert body["lab_test_name"] == "Complete Blood Count"
    assert body["ordered_by_user_id"] == "doc-1"
    assert body["status"] == "ordered"

    list_res = api.get(f"{API}/visits/{s['open_visit'].id}/lab-orders", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # Invalid / inactive test and closed visit are rejected
    assert (
        api.post(
            f"{API}/visits/{s['open_visit'].id}/lab-orders",
            json={"lab_test_id": str(s["test_inactive"].id)},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        api.post(
            f"{API}/visits/{s['closed_visit'].id}/lab-orders",
            json={"lab_test_id": str(s["test_cbc"].id)},
            headers=headers,
        ).status_code
        == 400
    )


def test_create_and_list_prescriptions(api: TestClient, db: Session):
    s = _seed(db)
    headers = _auth(DOCTOR_PERMS)

    res = api.post(
        f"{API}/visits/{s['open_visit'].id}/prescriptions",
        json={
            "notes": "Complete full course",
            "items": [
                {
                    "drug_id": str(s["drug_amox"].id),
                    "dose": "500mg",
                    "frequency": "TID",
                    "duration": "7 days",
                    "quantity": 21,
                    "instructions": "After meals",
                },
                {
                    "drug_id": str(s["drug_para"].id),
                    "dose": "500mg",
                    "frequency": "PRN",
                    "duration": "5 days",
                    "quantity": 10,
                },
            ],
        },
        headers=headers,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["visit_id"] == str(s["open_visit"].id)
    assert body["patient_id"] == str(s["patient"].id)
    assert body["prescribed_by_user_id"] == "doc-1"
    assert body["status"] == "issued"
    assert len(body["items"]) == 2
    assert body["items"][0]["drug_name"] == "Amoxicillin 500mg Capsule"
    assert body["items"][0]["quantity"] == 21

    list_res = api.get(f"{API}/visits/{s['open_visit'].id}/prescriptions", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    audit = db.scalar(
        select(AuditLog).where(
            AuditLog.resource_type == "prescription",
            AuditLog.resource_id == body["id"],
            AuditLog.action == "CREATE",
        )
    )
    assert audit is not None

    # Closed visit and unknown drug rejected
    assert (
        api.post(
            f"{API}/visits/{s['closed_visit'].id}/prescriptions",
            json={
                "items": [
                    {
                        "drug_id": str(s["drug_amox"].id),
                        "dose": "500mg",
                        "frequency": "TID",
                        "duration": "7 days",
                    }
                ]
            },
            headers=headers,
        ).status_code
        == 400
    )
    assert (
        api.post(
            f"{API}/visits/{s['open_visit'].id}/prescriptions",
            json={
                "items": [
                    {
                        "drug_id": str(uuid4()),
                        "dose": "500mg",
                        "frequency": "TID",
                        "duration": "7 days",
                    }
                ]
            },
            headers=headers,
        ).status_code
        == 404
    )
