from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from app.modules.admin_config import service


def _get_token(client, permissions: list[str]) -> str:
    resp = client.post(
        "/api/v1/dev/token",
        json={"user_id": "test-user", "roles": ["tester"], "permissions": permissions},
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_departments_requires_auth(client):
    resp = client.get("/api/v1/admin/departments")
    assert resp.status_code == 401


def test_departments_write_requires_permission(client):
    token = _get_token(client, ["department.read"])
    resp = client.post(
        "/api/v1/admin/departments",
        headers={"Authorization": f"Bearer {token}"},
        json={"code": "DERM", "name": "Dermatology"},
    )
    assert resp.status_code == 403


def test_departments_create_happy_path(client, monkeypatch):
    dept_id = uuid4()
    now = datetime.now(UTC)
    fake_dept = SimpleNamespace(
        id=dept_id,
        code="DERM",
        name="Dermatology",
        is_active=True,
        created_at=now,
        updated_at=now,
    )

    monkeypatch.setattr(service, "create_department", lambda *_args, **_kwargs: fake_dept)

    token = _get_token(client, ["department.read", "schedule.manage"])
    headers = {"Authorization": f"Bearer {token}"}

    create_resp = client.post(
        "/api/v1/admin/departments",
        headers=headers,
        json={"code": "DERM", "name": "Dermatology"},
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["code"] == "DERM"
