from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.core.audit import AuditLog
from app.core.exceptions import AppError, InvalidTransitionError
from app.core.security import AuthenticatedUser
from app.modules.clinical import service
from app.modules.clinical.schemas import DiagnosisCreate, DiagnosisUpdate


def _token(client, permissions: list[str], roles: list[str] | None = None) -> str:
    resp = client.post(
        "/api/v1/dev/token",
        json={
            "user_id": "dev-doctor-1",
            "roles": roles or ["doctor"],
            "permissions": permissions,
        },
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


class _RecordingDB:
    def __init__(self) -> None:
        self.added: list[object] = []
        self.committed = False

    def add(self, obj: object) -> None:
        self.added.append(obj)

    def flush(self) -> None:
        now = datetime.now(UTC)
        for obj in self.added:
            if getattr(obj, "id", None) is None and hasattr(obj, "id"):
                obj.id = uuid4()
            if getattr(obj, "created_at", None) is None and hasattr(obj, "created_at"):
                obj.created_at = now
            if getattr(obj, "updated_at", None) is None and hasattr(obj, "updated_at"):
                obj.updated_at = now

    def commit(self) -> None:
        self.committed = True

    def refresh(self, _obj: object) -> None:
        pass

    @property
    def audit_logs(self) -> list[AuditLog]:
        return [item for item in self.added if isinstance(item, AuditLog)]


def _make_fake_icd10(**overrides):
    now = datetime.now(UTC)
    defaults = {
        "id": uuid4(),
        "code": "J18.9",
        "title": "Pneumonia, unspecified organism",
        "description": "Synthetic ICD-10 test entry",
        "chapter": "Respiratory",
        "is_active": True,
        "created_at": now,
        "updated_at": now,
        "deleted_at": None,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _make_fake_visit(**overrides):
    now = datetime.now(UTC)
    defaults = {
        "id": uuid4(),
        "patient_id": uuid4(),
        "doctor_user_id": "dev-doctor-1",
        "triage_session_id": None,
        "appointment_id": None,
        "department_id": None,
        "department_code": "GEN",
        "status": "open",
        "chief_complaint": "Synthetic fever and cough",
        "subjective_note": None,
        "objective_note": None,
        "assessment_note": None,
        "plan_note": None,
        "started_at": now,
        "closed_at": None,
        "created_at": now,
        "updated_at": now,
        "deleted_at": None,
        "diagnoses": [],
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


# --- Service-level clinical workflow and validation tests ---


def test_add_diagnosis_records_audit_and_blocks_duplicates(monkeypatch):
    db = _RecordingDB()
    visit = _make_fake_visit()
    icd = _make_fake_icd10()
    actor = AuthenticatedUser(
        user_id="dev-doctor-1",
        roles=["doctor"],
        permissions={"clinical:write"},
    )

    monkeypatch.setattr(service, "get_visit", lambda *_args, **_kwargs: visit)
    monkeypatch.setattr(service, "get_icd10_by_code", lambda *_args, **_kwargs: icd)

    diag = service.add_diagnosis(
        db,
        visit.id,
        DiagnosisCreate(icd10_code="j18.9", diagnosis_type="primary", notes="Synthetic assessment"),
        actor,
    )
    assert diag.icd10_code == "J18.9"
    assert diag.icd10_title == icd.title
    assert any(log.action == "DIAGNOSIS_RECORDED" for log in db.audit_logs)

    with pytest.raises(AppError) as dup_exc:
        service.add_diagnosis(
            db,
            visit.id,
            DiagnosisCreate(icd10_code="J18.9", diagnosis_type="secondary"),
            actor,
        )
    assert dup_exc.value.code == "DUPLICATE_DIAGNOSIS"
    assert dup_exc.value.status_code == 409

    icd2 = _make_fake_icd10(id=uuid4(), code="I10", title="Essential (primary) hypertension")
    monkeypatch.setattr(service, "get_icd10_by_code", lambda *_args, **_kwargs: icd2)
    with pytest.raises(AppError) as prim_exc:
        service.add_diagnosis(
            db,
            visit.id,
            DiagnosisCreate(icd10_code="I10", diagnosis_type="primary"),
            actor,
        )
    assert prim_exc.value.code == "PRIMARY_DIAGNOSIS_EXISTS"
    assert prim_exc.value.status_code == 409

    # Updating to secondary succeeds and writes audit log
    updated = service.update_diagnosis(
        db,
        visit.id,
        diag.id,
        DiagnosisUpdate(diagnosis_type="secondary"),
        actor,
    )
    assert updated.diagnosis_type == "secondary"
    assert any(log.action == "DIAGNOSIS_UPDATED" for log in db.audit_logs)


def test_closed_visit_rejects_edits_and_invalid_transitions(monkeypatch):
    db = _RecordingDB()
    visit = _make_fake_visit(status="open")
    actor = AuthenticatedUser(
        user_id="dev-doctor-1",
        roles=["doctor"],
        permissions={"clinical:write"},
    )
    monkeypatch.setattr(service, "get_visit", lambda *_args, **_kwargs: visit)

    closed = service.transition_visit_status(db, visit.id, "closed", actor)
    assert closed.status == "closed"
    assert closed.closed_at is not None
    assert any(log.action == "STATE_CHANGE" for log in db.audit_logs)

    with pytest.raises(InvalidTransitionError):
        service.transition_visit_status(db, visit.id, "open", actor)

    with pytest.raises(AppError) as exc:
        service.add_diagnosis(
            db,
            visit.id,
            DiagnosisCreate(icd10_code="J18.9", diagnosis_type="primary"),
            actor,
        )
    assert exc.value.code == "VISIT_CLOSED"


def test_inactive_icd10_code_rejected(monkeypatch):
    db = _RecordingDB()
    visit = _make_fake_visit()
    inactive = _make_fake_icd10(is_active=False)
    actor = AuthenticatedUser(
        user_id="dev-doctor-1",
        roles=["doctor"],
        permissions={"clinical:write"},
    )
    monkeypatch.setattr(service, "get_visit", lambda *_args, **_kwargs: visit)
    monkeypatch.setattr(service, "get_icd10_by_code", lambda *_args, **_kwargs: inactive)

    with pytest.raises(AppError) as exc:
        service.add_diagnosis(db, visit.id, DiagnosisCreate(icd10_code="J18.9"), actor)
    assert exc.value.code == "ICD10_INACTIVE"


# --- API auth, permission, validation, and happy-path tests ---


def test_clinical_endpoints_require_auth(client):
    assert client.get("/api/v1/clinical/icd10").status_code == 401
    assert client.get("/api/v1/clinical/visits").status_code == 401
    resp = client.post("/api/v1/clinical/visits", json={"patient_id": str(uuid4())})
    assert resp.status_code == 401


def test_clinical_write_requires_permission(client):
    token = _token(client, ["clinical:read"])
    headers = {"Authorization": f"Bearer {token}"}
    assert (
        client.post(
            "/api/v1/clinical/visits",
            headers=headers,
            json={"patient_id": str(uuid4())},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/clinical/icd10",
            headers=headers,
            json={"code": "J18.9", "title": "Pneumonia"},
        ).status_code
        == 403
    )


def test_icd10_code_format_validation(client):
    token = _token(client, ["clinical:write"])
    headers = {"Authorization": f"Bearer {token}"}
    bad = client.post(
        "/api/v1/clinical/icd10",
        headers=headers,
        json={"code": "INVALID", "title": "Not a valid ICD-10 code"},
    )
    assert bad.status_code == 422


def test_clinical_happy_path_endpoints(client, monkeypatch):
    icd = _make_fake_icd10()
    visit = _make_fake_visit()
    now = datetime.now(UTC)
    diag = SimpleNamespace(
        id=uuid4(),
        visit_id=visit.id,
        icd10_code_id=icd.id,
        icd10_code=icd.code,
        icd10_title=icd.title,
        diagnosis_type="primary",
        notes="Synthetic primary diagnosis",
        recorded_by_user_id="dev-doctor-1",
        recorded_at=now,
        created_at=now,
        updated_at=now,
    )

    monkeypatch.setattr(service, "search_icd10_codes", lambda *_args, **_kwargs: [icd])
    monkeypatch.setattr(service, "create_icd10_code", lambda *_args, **_kwargs: icd)
    monkeypatch.setattr(service, "create_visit", lambda *_args, **_kwargs: visit)
    monkeypatch.setattr(service, "get_visit", lambda *_args, **_kwargs: visit)
    monkeypatch.setattr(service, "add_diagnosis", lambda *_args, **_kwargs: diag)
    monkeypatch.setattr(service, "delete_diagnosis", lambda *_args, **_kwargs: None)

    token = _token(client, ["clinical:read", "clinical:write"])
    headers = {"Authorization": f"Bearer {token}"}

    search_resp = client.get("/api/v1/clinical/icd10?q=pneum", headers=headers)
    assert search_resp.status_code == 200
    assert search_resp.json()[0]["code"] == "J18.9"

    create_icd = client.post(
        "/api/v1/clinical/icd10",
        headers=headers,
        json={"code": "j18.9", "title": "Pneumonia, unspecified organism"},
    )
    assert create_icd.status_code == 201
    assert create_icd.json()["code"] == "J18.9"

    visit_resp = client.post(
        "/api/v1/clinical/visits",
        headers=headers,
        json={"patient_id": str(visit.patient_id), "chief_complaint": "Synthetic cough"},
    )
    assert visit_resp.status_code == 201
    assert visit_resp.json()["status"] == "open"

    diag_resp = client.post(
        f"/api/v1/clinical/visits/{visit.id}/diagnoses",
        headers=headers,
        json={"icd10_code": "J18.9", "diagnosis_type": "primary"},
    )
    assert diag_resp.status_code == 201
    assert diag_resp.json()["icd10_code"] == "J18.9"

    del_resp = client.delete(
        f"/api/v1/clinical/visits/{visit.id}/diagnoses/{diag.id}",
        headers=headers,
    )
    assert del_resp.status_code == 204


def test_update_rejects_whitespace_title_and_null_diagnosis_type(client, monkeypatch):
    token = _token(client, ["clinical:write"])
    headers = {"Authorization": f"Bearer {token}"}

    bad_title = client.patch(
        f"/api/v1/clinical/icd10/{uuid4()}",
        headers=headers,
        json={"title": "   "},
    )
    assert bad_title.status_code == 422

    db = _RecordingDB()
    visit = _make_fake_visit()
    diag = SimpleNamespace(
        id=uuid4(),
        visit_id=visit.id,
        diagnosis_type="primary",
        notes=None,
        icd10_code="J18.9",
        deleted_at=None,
    )
    visit.diagnoses.append(diag)
    monkeypatch.setattr(service, "get_visit", lambda *_args, **_kwargs: visit)
    actor = AuthenticatedUser(
        user_id="dev-doctor-1",
        roles=["doctor"],
        permissions={"clinical:write"},
    )
    with pytest.raises(AppError) as exc:
        service.update_diagnosis(
            db,
            visit.id,
            diag.id,
            DiagnosisUpdate(diagnosis_type=None),
            actor,
        )
    assert exc.value.code == "INVALID_DIAGNOSIS_UPDATE"
