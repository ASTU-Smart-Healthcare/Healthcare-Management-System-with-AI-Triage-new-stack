"""These tests need the local PostgreSQL with migrations applied; they skip without it.

Every test runs inside a transaction that is rolled back, so no data is kept.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import engine, get_db
from app.core.security import create_local_dev_token
from app.main import create_app
from app.modules.admin_config import service as admin_service
from app.modules.admin_config.seed import seed

API = "/api/v1"
ADMIN = ["role.read", "role.manage", "department.read", "schedule.read", "schedule.manage"]


@pytest.fixture
def db():
    try:
        connection = engine.connect()
        connection.execute(text("SELECT 1 FROM roles LIMIT 1"))
        connection.rollback()
    except Exception:
        pytest.skip("No migrated PostgreSQL available")
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    seed(session)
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


def test_seed_is_repeatable_and_roles_can_be_assigned(api, db):
    seed(db)
    roles = {r["name"]: r for r in api.get(f"{API}/admin/roles", headers=auth(ADMIN)).json()}
    assert "receptionist" in roles and len(roles) >= 7
    url = f"{API}/admin/users/user-7/roles"
    body = {"role_id": roles["receptionist"]["id"]}
    assert api.post(url, json=body, headers=auth(ADMIN)).status_code == 201
    assert api.post(url, json=body, headers=auth(ADMIN)).status_code == 409
    names, permissions = admin_service.permissions_for_user(db, "user-7")
    assert names == ["receptionist"] and "patient.write" in permissions


def test_role_rules(api):
    headers = auth(ADMIN)
    bad = {"name": "porter", "permissions": ["nothing.here"]}
    assert api.post(f"{API}/admin/roles", json=bad, headers=headers).status_code == 400
    made = api.post(f"{API}/admin/roles", json={"name": "porter"}, headers=headers).json()
    roles = {r["name"]: r for r in api.get(f"{API}/admin/roles", headers=headers).json()}
    admin_url = f"{API}/admin/roles/{roles['administrator']['id']}"
    assert api.delete(admin_url, headers=headers).status_code == 409
    assert api.patch(admin_url, json={"permissions": []}, headers=headers).status_code == 409
    assert api.delete(f"{API}/admin/roles/{made['id']}", headers=headers).status_code == 204


def test_schedules_and_holidays(api, db):
    headers = auth(ADMIN)
    department = api.post(
        f"{API}/admin/departments", json={"code": "TEST_GM", "name": "General"}, headers=headers
    ).json()
    shift = {
        "doctor_user_id": "doc-1",
        "department_id": department["id"],
        "weekday": 0,
        "start_time": "08:00",
        "end_time": "12:00",
    }
    created = api.post(f"{API}/admin/schedules", json=shift, headers=headers)
    assert created.status_code == 201
    overlap = {**shift, "start_time": "11:00", "end_time": "13:00"}
    assert api.post(f"{API}/admin/schedules", json=overlap, headers=headers).status_code == 409
    after = {**shift, "start_time": "12:00", "end_time": "17:00"}
    assert api.post(f"{API}/admin/schedules", json=after, headers=headers).status_code == 201
    short = {**shift, "weekday": 1, "end_time": "08:10"}
    assert api.post(f"{API}/admin/schedules", json=short, headers=headers).status_code == 422
    url = f"{API}/admin/schedules/{created.json()['id']}"
    assert api.put(url, json={**shift, "slot_minutes": 20}, headers=headers).status_code == 200

    monday = date(2027, 1, 4)
    assert len(admin_service.working_periods(db, "doc-1", monday)) == 2
    holiday = {"day": str(monday), "name": "Day off", "doctor_user_id": "doc-1"}
    assert api.post(f"{API}/admin/holidays", json=holiday, headers=headers).status_code == 201
    assert admin_service.working_periods(db, "doc-1", monday) == []
    assert api.delete(url, headers=auth([])).status_code == 403
    assert api.delete(url, headers=headers).status_code == 204
