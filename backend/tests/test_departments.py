from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from app.core.exceptions import AppError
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
    token = _get_token(client, ["admin:departments:read"])
    resp = client.post(
        "/api/v1/admin/departments",
        headers={"Authorization": f"Bearer {token}"},
        json={"code": "DERM", "name_i18n": {"en": "Dermatology"}},
    )
    assert resp.status_code == 403


def test_departments_crud_happy_path_and_404(client, monkeypatch):
    dept_id = uuid4()
    now = datetime.now(UTC)
    fake_dept = SimpleNamespace(
        id=dept_id,
        code="DERM",
        name_i18n={"en": "Dermatology", "am": None, "om": None},
        description_i18n={"en": "Skin care"},
        is_active=True,
        created_at=now,
        updated_at=now,
    )

    monkeypatch.setattr(service, "create_department", lambda *_args, **_kwargs: fake_dept)
    monkeypatch.setattr(service, "list_departments", lambda *_args, **_kwargs: [fake_dept])
    monkeypatch.setattr(service, "delete_department", lambda *_args, **_kwargs: None)

    def _not_found(*_args, **_kwargs):
        raise AppError(
            code="DEPARTMENT_NOT_FOUND",
            message="Department not found.",
            status_code=404,
        )

    monkeypatch.setattr(service, "get_department", _not_found)

    token = _get_token(client, ["admin:departments:read", "admin:departments:write"])
    headers = {"Authorization": f"Bearer {token}"}

    create_resp = client.post(
        "/api/v1/admin/departments",
        headers=headers,
        json={
            "code": "DERM",
            "name_i18n": {"en": "Dermatology"},
            "description_i18n": {"en": "Skin care"},
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["code"] == "DERM"

    list_resp = client.get("/api/v1/admin/departments", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    not_found_resp = client.get(f"/api/v1/admin/departments/{uuid4()}", headers=headers)
    assert not_found_resp.status_code == 404

    del_resp = client.delete(f"/api/v1/admin/departments/{dept_id}", headers=headers)
    assert del_resp.status_code == 204
