"""Patient Portal API tests (My Appointments & My Visit Summaries).

Needs local PostgreSQL with migrations applied; skips if unavailable.
Every test runs inside a transaction that is rolled back.
"""

from datetime import UTC, date, datetime, timedelta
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
from app.modules.clinical.models import (
    ICD10Code,
    Prescription,
    PrescriptionItem,
    PrescriptionStatus,
    Visit,
    VisitDiagnosis,
    VisitStatus,
)
from app.modules.patients.models import Patient
from app.modules.scheduling_queue.models import (
    Appointment,
    AppointmentSource,
    AppointmentStatus,
)

API = "/api/v1"


@pytest.fixture
def db():
    try:
        connection = engine.connect()
        connection.execute(text("SELECT 1 FROM clinical_visits LIMIT 1"))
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


def _auth(user_id: str) -> dict[str, str]:
    token = create_local_dev_token(user_id, ["patient"], [])
    return {"Authorization": f"Bearer {token}"}


def _seed_portal_data(db: Session):
    dept = Department(code=f"GEN-{uuid4().hex[:4]}", name="General Medicine")
    db.add(dept)
    db.flush()

    p1 = Patient(
        mrn=f"MRN-{uuid4().hex[:6]}",
        user_id="patient-user-1",
        first_name="Abebe",
        father_name="Kebede",
        date_of_birth=date(1990, 5, 1),
        sex="male",
        phone="+251911000101",
    )
    p2 = Patient(
        mrn=f"MRN-{uuid4().hex[:6]}",
        user_id="patient-user-2",
        first_name="Sara",
        father_name="Tadesse",
        date_of_birth=date(1992, 8, 15),
        sex="female",
        phone="+251911000102",
    )
    db.add_all([p1, p2])
    db.flush()

    now = datetime.now(UTC)
    a1_upcoming = Appointment(
        patient_id=p1.id,
        doctor_user_id="doc-1",
        doctor_name="Dr. Hana",
        department_id=dept.id,
        scheduled_at=now + timedelta(days=2),
        slot_minutes=20,
        status=AppointmentStatus.BOOKED.value,
        source=AppointmentSource.ONLINE.value,
    )
    a1_checked_in = Appointment(
        patient_id=p1.id,
        doctor_user_id="doc-1",
        doctor_name="Dr. Hana",
        department_id=dept.id,
        scheduled_at=now + timedelta(hours=2),
        slot_minutes=15,
        status=AppointmentStatus.CHECKED_IN.value,
        source=AppointmentSource.WALK_IN.value,
    )
    a1_previous = Appointment(
        patient_id=p1.id,
        doctor_user_id="doc-2",
        doctor_name="Dr. Dawit",
        department_id=dept.id,
        scheduled_at=now - timedelta(days=5),
        slot_minutes=15,
        status=AppointmentStatus.COMPLETED.value,
        source=AppointmentSource.ONLINE.value,
    )
    a2_other = Appointment(
        patient_id=p2.id,
        doctor_user_id="doc-1",
        doctor_name="Dr. Hana",
        department_id=dept.id,
        scheduled_at=now + timedelta(days=1),
        slot_minutes=15,
        status=AppointmentStatus.BOOKED.value,
        source=AppointmentSource.ONLINE.value,
    )
    db.add_all([a1_upcoming, a1_checked_in, a1_previous, a2_other])

    icd = ICD10Code(
        code="J06.9",
        title="Acute upper respiratory infection, unspecified",
        description="Acute upper respiratory infection, unspecified",
    )
    db.add(icd)
    db.flush()

    v1 = Visit(
        patient_id=p1.id,
        appointment_id=a1_previous.id,
        doctor_user_id="doc-2",
        department_id=dept.id,
        started_at=now - timedelta(days=5),
        status=VisitStatus.CLOSED.value,
        chief_complaint="Sore throat and cough",
        assessment_note="Mild pharyngeal erythema, lungs clear.",
    )
    v2_other = Visit(
        patient_id=p2.id,
        doctor_user_id="doc-1",
        department_id=dept.id,
        started_at=now - timedelta(days=2),
        status=VisitStatus.CLOSED.value,
        chief_complaint="Headache",
        assessment_note="Private note for patient 2.",
    )
    db.add_all([v1, v2_other])
    db.flush()

    diag = VisitDiagnosis(
        visit_id=v1.id,
        icd10_code_id=icd.id,
        icd10_code=icd.code,
        icd10_title=icd.title,
        diagnosis_type="primary",
        recorded_by_user_id="doc-2",
        recorded_at=now - timedelta(days=5),
    )
    rx = Prescription(
        visit_id=v1.id,
        patient_id=p1.id,
        prescribed_by_user_id="doc-2",
        status=PrescriptionStatus.ISSUED.value,
        notes="Take with food",
    )
    db.add_all([diag, rx])
    db.flush()

    rx_item = PrescriptionItem(
        prescription_id=rx.id,
        drug_name="Amoxicillin 500mg",
        dose="500mg",
        frequency="TID",
        duration="7 days",
    )
    db.add(rx_item)
    db.flush()

    return {
        "dept": dept,
        "p1": p1,
        "p2": p2,
        "v1": v1,
        "v2_other": v2_other,
    }


def test_portal_requires_auth(api: TestClient):
    assert api.get(f"{API}/patients/me/appointments").status_code == 401
    assert api.get(f"{API}/patients/me/visits").status_code == 401
    assert api.get(f"{API}/patients/me/visits/{uuid4()}").status_code == 401


def test_portal_requires_patient_record(api: TestClient):
    res = api.get(f"{API}/patients/me/appointments", headers=_auth("unknown-user"))
    assert res.status_code == 404


def test_my_appointments_filtering_and_ownership(api: TestClient, db: Session):
    _seed_portal_data(db)
    headers = _auth("patient-user-1")

    all_res = api.get(f"{API}/patients/me/appointments", headers=headers)
    assert all_res.status_code == 200
    all_body = all_res.json()
    assert all_body["total"] == 3
    assert len(all_body["items"]) == 3

    up_res = api.get(f"{API}/patients/me/appointments?scope=upcoming", headers=headers)
    assert up_res.status_code == 200
    up_items = up_res.json()["items"]
    assert up_res.json()["total"] == 2
    assert [item["status"] for item in up_items] == ["checked_in", "booked"]
    assert up_items[0]["doctor"]["name"] == "Dr. Hana"
    assert up_items[0]["department"]["name"] == "General Medicine"

    prev_res = api.get(f"{API}/patients/me/appointments?scope=previous", headers=headers)
    assert prev_res.status_code == 200
    assert prev_res.json()["total"] == 1
    assert prev_res.json()["items"][0]["status"] == "completed"
    assert prev_res.json()["items"][0]["source"] == "online"

    paged = api.get(f"{API}/patients/me/appointments?limit=1&offset=1", headers=headers)
    assert paged.status_code == 200
    assert paged.json()["total"] == 3
    assert len(paged.json()["items"]) == 1


def test_my_visits_and_isolation(api: TestClient, db: Session):
    seeded = _seed_portal_data(db)
    headers = _auth("patient-user-1")

    list_res = api.get(f"{API}/patients/me/visits", headers=headers)
    assert list_res.status_code == 200
    body = list_res.json()
    assert body["total"] == 1
    visit = body["items"][0]
    assert visit["id"] == str(seeded["v1"].id)
    assert visit["chief_complaint"] == "Sore throat and cough"
    assert visit["diagnoses"][0]["icd10_code"] == "J06.9"
    assert visit["prescriptions"][0]["items"][0]["drug_name"] == "Amoxicillin 500mg"

    detail_res = api.get(f"{API}/patients/me/visits/{seeded['v1'].id}", headers=headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["clinical_notes"] == "Mild pharyngeal erythema, lungs clear."

    audit = db.scalar(
        select(AuditLog).where(
            AuditLog.actor_id == "patient-user-1",
            AuditLog.resource_type == "visit",
            AuditLog.resource_id == str(seeded["v1"].id),
            AuditLog.action == "READ",
        )
    )
    assert audit is not None

    # Patient 1 cannot access Patient 2's visit
    forbidden_res = api.get(f"{API}/patients/me/visits/{seeded['v2_other'].id}", headers=headers)
    assert forbidden_res.status_code == 404
