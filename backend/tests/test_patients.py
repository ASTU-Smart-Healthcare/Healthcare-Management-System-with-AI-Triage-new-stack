"""These tests need the local PostgreSQL with migrations applied; they skip without it.

Every test runs inside a transaction that is rolled back, so no data is kept.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.audit import AuditLog
from app.core.config import get_settings
from app.core.db import engine, get_db
from app.core.security import create_local_dev_token
from app.main import create_app

API = "/api/v1"
PERSON = {
    "first_name": "Abebe",
    "father_name": "Kebede",
    "date_of_birth": "1990-05-01",
    "sex": "male",
    "phone": "+251911000001",
}
DESK = ["patient.read", "patient.write"]


@pytest.fixture
def db():
    try:
        connection = engine.connect()
        connection.execute(text("SELECT 1 FROM patients LIMIT 1"))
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


def auth(permissions, user_id="tester"):
    token = create_local_dev_token(user_id, ["test"], permissions)
    return {"Authorization": f"Bearer {token}"}


ADMIN = ["role.read", "role.manage", "department.read", "schedule.read", "schedule.manage"]
DESK = ["patient.read", "patient.write"]


def test_register_gives_new_mrn_each_time(api):
    first = api.post(f"{API}/patients", json=PERSON, headers=auth(DESK))
    other = api.post(f"{API}/patients", json={**PERSON, "first_name": "Sara"}, headers=auth(DESK))
    assert first.status_code == other.status_code == 201
    assert first.json()["mrn"].startswith("MRN-")
    assert first.json()["mrn"] != other.json()["mrn"]


def test_duplicate_and_invalid_patients_are_rejected(api):
    api.post(f"{API}/patients", json=PERSON, headers=auth(DESK))
    assert api.post(f"{API}/patients", json=PERSON, headers=auth(DESK)).status_code == 409
    for bad in ({"phone": "abc"}, {"date_of_birth": str(date(2999, 1, 1))}, {"first_name": " "}):
        response = api.post(f"{API}/patients", json={**PERSON, **bad}, headers=auth(DESK))
        assert response.status_code == 422, bad


def test_permissions_on_patient_records(api):
    assert api.post(f"{API}/patients", json=PERSON).status_code == 401
    assert api.post(f"{API}/patients", json=PERSON, headers=auth([])).status_code == 403
    assert api.get(f"{API}/patients", headers=auth([])).status_code == 403


def test_search_update_and_read_are_audited(api, db):
    patient = api.post(f"{API}/patients", json=PERSON, headers=auth(DESK)).json()
    for q in ("abebe kebede", patient["mrn"], "911000001"):
        found = api.get(f"{API}/patients", params={"q": q}, headers=auth(DESK)).json()
        assert patient["id"] in [p["id"] for p in found["items"]], q
    assert api.get(f"{API}/patients", params={"q": "%%"}, headers=auth(DESK)).json()["total"] == 0

    url = f"{API}/patients/{patient['id']}"
    changed = api.patch(url, json={"allergies": "Penicillin"}, headers=auth(DESK))
    assert changed.json()["allergies"] == "Penicillin"
    assert api.patch(url, json={"phone": None}, headers=auth(DESK)).status_code == 422
    assert api.get(url, headers=auth(DESK)).status_code == 200

    actions = db.scalars(select(AuditLog.action).where(AuditLog.resource_id == patient["id"]))
    assert set(actions) == {"CREATE", "UPDATE", "READ"}


def test_patient_sees_only_own_record(api):
    mine = api.post(f"{API}/patients/me", json=PERSON, headers=auth([], "portal-1"))
    assert mine.status_code == 201
    assert (
        api.post(f"{API}/patients/me", json=PERSON, headers=auth([], "portal-1")).status_code == 409
    )
    assert (
        api.get(f"{API}/patients/me", headers=auth([], "portal-1")).json()["id"]
        == mine.json()["id"]
    )
    assert api.get(f"{API}/patients/me", headers=auth([], "portal-2")).status_code == 404
    other = api.get(f"{API}/patients/{mine.json()['id']}", headers=auth([], "portal-2"))
    assert other.status_code == 403
