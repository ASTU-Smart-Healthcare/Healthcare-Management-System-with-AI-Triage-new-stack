"""PostgreSQL integration and HTTP API tests for scheduling and priority queue.

Uses the local PostgreSQL database with Alembic migrations applied; skips if unavailable.
Every test runs inside a rolled-back transaction (except concurrency/migration tests,
which clean up their own committed rows).
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

import psycopg
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.core.audit import AuditLog
from app.core.config import get_settings
from app.core.db import engine, get_db
from app.core.exceptions import AppError
from app.core.security import AuthenticatedUser, create_local_dev_token
from app.main import create_app
from app.modules.admin_config.models import Department, Holiday, Schedule
from app.modules.patients.models import Patient
from app.modules.scheduling_queue import service
from app.modules.scheduling_queue.models import (
    AppointmentStatus,
    QueueEntry,
    QueueStatus,
)
from app.modules.scheduling_queue.schemas import AppointmentBookRequest
from app.modules.triage.models import TriageSession

API = "/api/v1/scheduling"


def _auth(
    permissions: list[str],
    *,
    user_id: str = "tester",
    roles: list[str] | None = None,
) -> dict[str, str]:
    token = create_local_dev_token(user_id, roles if roles is not None else ["test"], permissions)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def db():
    try:
        connection = engine.connect()
        connection.execute(text("SELECT 1 FROM queue_entries LIMIT 1"))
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


def _next_monday() -> date:
    today = datetime.now(service._clinic_tz()).date()
    days_ahead = (7 - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return today + timedelta(days=days_ahead)


def _seed_fixtures(db: Session):
    suffix = uuid4().hex[:6]
    dept = Department(code=f"GEN{suffix[:4].upper()}", name="General Medicine", is_active=True)
    dept2 = Department(code=f"PED{suffix[:4].upper()}", name="Pediatrics", is_active=True)
    db.add_all([dept, dept2])
    db.flush()

    p1 = Patient(
        mrn=f"MRN-{suffix}1",
        user_id=f"patient-u1-{suffix}",
        first_name="Abebe",
        father_name="Kebede",
        date_of_birth=date(1990, 5, 1),
        sex="male",
        phone=f"+251911{int(suffix[:4], 16) % 10000:04d}01",
    )
    p2 = Patient(
        mrn=f"MRN-{suffix}2",
        user_id=f"patient-u2-{suffix}",
        first_name="Sara",
        father_name="Tadesse",
        date_of_birth=date(1992, 8, 15),
        sex="female",
        phone=f"+251911{int(suffix[:4], 16) % 10000:04d}02",
    )
    db.add_all([p1, p2])
    db.flush()

    monday = _next_monday()
    doc1 = f"doc-1-{suffix}"
    doc2 = f"doc-2-{suffix}"
    sched1 = Schedule(
        doctor_user_id=doc1,
        department_id=dept.id,
        weekday=monday.weekday(),
        start_time=time(9, 0),
        end_time=time(11, 0),
        slot_minutes=30,
    )
    sched2 = Schedule(
        doctor_user_id=doc2,
        department_id=dept2.id,
        weekday=monday.weekday(),
        start_time=time(9, 0),
        end_time=time(11, 0),
        slot_minutes=30,
    )
    db.add_all([sched1, sched2])
    db.flush()

    return {
        "dept": dept,
        "dept2": dept2,
        "p1": p1,
        "p2": p2,
        "doc1": doc1,
        "doc2": doc2,
        "monday": monday,
    }


# ==============================================================================
# 1. APPOINTMENTS: SLOTS, BOOKING, CONFLICTS, CANCELLATION, PAST-TIME GUARD
# ==============================================================================


def test_slots_endpoint_schedule_and_holidays(api, db):
    fx = _seed_fixtures(db)
    staff = _auth(["scheduling:read", "scheduling:write"], roles=["receptionist"])

    # Unauthenticated -> 401
    assert api.get(f"{API}/slots", params={"date": str(fx["monday"])}).status_code == 401
    # Missing permission -> 403
    assert (
        api.get(
            f"{API}/slots",
            params={"date": str(fx["monday"]), "doctor_user_id": fx["doc1"]},
            headers=_auth(["patient.read"]),
        ).status_code
        == 403
    )
    # Missing both doctor_user_id and department_id -> 422
    assert (
        api.get(f"{API}/slots", params={"date": str(fx["monday"])}, headers=staff).status_code
        == 422
    )

    # By doctor_user_id
    resp = api.get(
        f"{API}/slots",
        params={"date": str(fx["monday"]), "doctor_user_id": fx["doc1"]},
        headers=staff,
    )
    assert resp.status_code == 200
    assert len(resp.json()["slots"]) == 4

    # By department_id
    dept_resp = api.get(
        f"{API}/slots",
        params={"date": str(fx["monday"]), "department_id": str(fx["dept"].id)},
        headers=staff,
    )
    assert dept_resp.status_code == 200
    assert len(dept_resp.json()["slots"]) == 4

    # Holiday closes slots
    db.add(Holiday(day=fx["monday"], name="Clinic Holiday", doctor_user_id=fx["doc1"]))
    db.flush()
    closed = api.get(
        f"{API}/slots",
        params={"date": str(fx["monday"]), "doctor_user_id": fx["doc1"]},
        headers=staff,
    )
    assert closed.status_code == 200
    assert closed.json()["slots"] == []


def test_book_appointment_validation_conflicts_and_past_rejection(api, db):
    fx = _seed_fixtures(db)
    staff = _auth(["scheduling:read", "scheduling:write"], roles=["receptionist"])
    tz = service._clinic_tz()
    slot_dt = datetime.combine(fx["monday"], time(9, 0), tzinfo=tz)

    # Past appointment rejected -> 400
    past_dt = datetime(2020, 1, 6, 9, 0, tzinfo=tz)
    assert (
        api.post(
            f"{API}/appointments",
            json={
                "patient_id": str(fx["p1"].id),
                "doctor_user_id": fx["doc1"],
                "department_id": str(fx["dept"].id),
                "scheduled_at": past_dt.isoformat(),
            },
            headers=staff,
        ).status_code
        == 400
    )

    # Naive datetime -> 422
    assert (
        api.post(
            f"{API}/appointments",
            json={
                "patient_id": str(fx["p1"].id),
                "doctor_user_id": fx["doc1"],
                "department_id": str(fx["dept"].id),
                "scheduled_at": "2027-01-04T09:00:00",
            },
            headers=staff,
        ).status_code
        == 422
    )

    # Invalid patient / department -> 404
    assert (
        api.post(
            f"{API}/appointments",
            json={
                "patient_id": str(uuid4()),
                "doctor_user_id": fx["doc1"],
                "department_id": str(fx["dept"].id),
                "scheduled_at": slot_dt.isoformat(),
            },
            headers=staff,
        ).status_code
        == 404
    )
    assert (
        api.post(
            f"{API}/appointments",
            json={
                "patient_id": str(fx["p1"].id),
                "doctor_user_id": fx["doc1"],
                "department_id": str(uuid4()),
                "scheduled_at": slot_dt.isoformat(),
            },
            headers=staff,
        ).status_code
        == 404
    )

    # Successful booking -> 201
    booked = api.post(
        f"{API}/appointments",
        json={
            "patient_id": str(fx["p1"].id),
            "doctor_user_id": fx["doc1"],
            "doctor_name": "Dr. Dawit",
            "department_id": str(fx["dept"].id),
            "scheduled_at": slot_dt.isoformat(),
        },
        headers=staff,
    )
    assert booked.status_code == 201
    assert booked.json()["status"] == AppointmentStatus.BOOKED.value
    assert booked.json()["slot_minutes"] == 30

    # Doctor slot conflict -> 409
    assert (
        api.post(
            f"{API}/appointments",
            json={
                "patient_id": str(fx["p2"].id),
                "doctor_user_id": fx["doc1"],
                "department_id": str(fx["dept"].id),
                "scheduled_at": slot_dt.isoformat(),
            },
            headers=staff,
        ).status_code
        == 409
    )

    # Patient conflict with different doctor -> 409
    assert (
        api.post(
            f"{API}/appointments",
            json={
                "patient_id": str(fx["p1"].id),
                "doctor_user_id": fx["doc2"],
                "department_id": str(fx["dept2"].id),
                "scheduled_at": slot_dt.isoformat(),
            },
            headers=staff,
        ).status_code
        == 409
    )


def test_patient_ownership_with_empty_and_custom_roles_and_cancellation(api, db):
    fx = _seed_fixtures(db)
    tz = service._clinic_tz()
    slot1 = datetime.combine(fx["monday"], time(9, 0), tzinfo=tz)
    slot2 = datetime.combine(fx["monday"], time(9, 30), tzinfo=tz)

    p1_patient = _auth(["scheduling:read"], user_id=fx["p1"].user_id, roles=["patient"])
    p1_empty_role = _auth(["scheduling:read"], user_id=fx["p1"].user_id, roles=[])
    p2_custom_role = _auth(["scheduling:read"], user_id=fx["p2"].user_id, roles=["external_guest"])
    staff = _auth(["scheduling:read", "scheduling:write"], roles=["receptionist"])

    # Self-service booking with patient_id omitted works for p1 even with empty role
    r1 = api.post(
        f"{API}/appointments",
        json={
            "doctor_user_id": fx["doc1"],
            "department_id": str(fx["dept"].id),
            "scheduled_at": slot1.isoformat(),
        },
        headers=p1_empty_role,
    )
    assert r1.status_code == 201
    appt1_id = r1.json()["id"]

    # Staff books for p2
    r2 = api.post(
        f"{API}/appointments",
        json={
            "patient_id": str(fx["p2"].id),
            "doctor_user_id": fx["doc1"],
            "department_id": str(fx["dept"].id),
            "scheduled_at": slot2.isoformat(),
        },
        headers=staff,
    )
    assert r2.status_code == 201
    appt2_id = r2.json()["id"]

    # p2 with custom role cannot see p1's appointment via list, detail, or cancel
    list_p2 = api.get(f"{API}/appointments", headers=p2_custom_role)
    assert list_p2.status_code == 200
    assert [i["id"] for i in list_p2.json()["items"]] == [appt2_id]
    assert (
        api.get(
            f"{API}/appointments",
            params={"patient_id": str(fx["p1"].id)},
            headers=p2_custom_role,
        ).status_code
        == 403
    )
    assert api.get(f"{API}/appointments/{appt1_id}", headers=p2_custom_role).status_code == 403
    assert (
        api.post(f"{API}/appointments/{appt1_id}/cancel", headers=p2_custom_role).status_code == 403
    )

    # p1 cancels own appointment -> 200, preserved, audit log written, repeat -> 400
    c1 = api.post(
        f"{API}/appointments/{appt1_id}/cancel",
        json={"reason": "Cannot attend"},
        headers=p1_patient,
    )
    assert c1.status_code == 200
    assert c1.json()["status"] == AppointmentStatus.CANCELLED.value
    assert api.get(f"{API}/appointments/{appt1_id}", headers=p1_patient).status_code == 200
    assert api.get(f"{API}/appointments/{uuid4()}", headers=staff).status_code == 404
    assert api.post(f"{API}/appointments/{appt1_id}/cancel", headers=p1_patient).status_code == 400

    # Staff scope and date query filters on GET /appointments
    upcoming = api.get(
        f"{API}/appointments",
        params={"scope": "upcoming", "date": str(fx["monday"])},
        headers=staff,
    )
    assert upcoming.status_code == 200
    assert appt2_id in [i["id"] for i in upcoming.json()["items"]]
    assert appt1_id not in [i["id"] for i in upcoming.json()["items"]]

    previous = api.get(
        f"{API}/appointments",
        params={"scope": "previous", "date": str(fx["monday"])},
        headers=staff,
    )
    assert previous.status_code == 200
    assert appt1_id in [i["id"] for i in previous.json()["items"]]
    assert appt2_id not in [i["id"] for i in previous.json()["items"]]

    audits = list(db.scalars(select(AuditLog).where(AuditLog.resource_id == appt1_id)))
    assert any(a.action == "STATE_CHANGE" for a in audits)


def test_checked_in_appointment_cancellation_is_rejected(api, db):
    fx = _seed_fixtures(db)
    staff = _auth(["scheduling:read", "scheduling:write"], roles=["receptionist"])
    tz = service._clinic_tz()
    slot_dt = datetime.combine(fx["monday"], time(9, 0), tzinfo=tz)

    booked = api.post(
        f"{API}/appointments",
        json={
            "patient_id": str(fx["p1"].id),
            "doctor_user_id": fx["doc1"],
            "department_id": str(fx["dept"].id),
            "scheduled_at": slot_dt.isoformat(),
        },
        headers=staff,
    ).json()

    ci = api.post(f"{API}/appointments/{booked['id']}/check-in", headers=staff)
    assert ci.status_code == 200

    # Cancelling a checked_in appointment must be rejected so no orphaned QueueEntry is left
    cancel_resp = api.post(f"{API}/appointments/{booked['id']}/cancel", headers=staff)
    assert cancel_resp.status_code == 400


# ==============================================================================
# 2. WALK-IN, CHECK-IN, QUEUE PRIVACY, URGENCY SYNC, TRANSITIONS
# ==============================================================================


def test_walk_in_check_in_and_queue_privacy_across_roles(api, db):
    fx = _seed_fixtures(db)
    staff = _auth(["scheduling:read", "scheduling:write"], roles=["receptionist"])
    doctor = _auth(["scheduling:read", "clinical:read"], user_id=fx["doc1"], roles=["doctor"])
    p1_empty = _auth(["scheduling:read"], user_id=fx["p1"].user_id, roles=[])
    p2_custom = _auth(["scheduling:read"], user_id=fx["p2"].user_id, roles=["custom_patient"])

    # Walk-in for p1
    w1 = api.post(
        f"{API}/walk-ins",
        json={
            "patient_id": str(fx["p1"].id),
            "department_id": str(fx["dept"].id),
            "doctor_user_id": fx["doc1"],
        },
        headers=staff,
    )
    assert w1.status_code == 201
    q1_id = w1.json()["queue_entry"]["id"]

    # Duplicate walk-in for p1 -> 409
    assert (
        api.post(
            f"{API}/walk-ins",
            json={
                "patient_id": str(fx["p1"].id),
                "department_id": str(fx["dept"].id),
                "doctor_user_id": fx["doc1"],
            },
            headers=staff,
        ).status_code
        == 409
    )

    # Book & check-in for p2
    tz = service._clinic_tz()
    slot2 = datetime.combine(fx["monday"], time(9, 30), tzinfo=tz)
    b2 = api.post(
        f"{API}/appointments",
        json={
            "patient_id": str(fx["p2"].id),
            "doctor_user_id": fx["doc1"],
            "department_id": str(fx["dept"].id),
            "scheduled_at": slot2.isoformat(),
        },
        headers=staff,
    ).json()
    ci2 = api.post(f"{API}/appointments/{b2['id']}/check-in", headers=staff)
    assert ci2.status_code == 200
    q2_id = ci2.json()["queue_entry"]["id"]

    # Duplicate check-in -> 409
    assert api.post(f"{API}/appointments/{b2['id']}/check-in", headers=staff).status_code == 409

    # Staff & doctor see both entries
    assert api.get(f"{API}/queue", headers=staff).json()["total"] == 2
    assert api.get(f"{API}/queue", headers=doctor).json()["total"] == 2

    # Non-staff (empty role / custom role) ONLY see their own queue entry
    q_p1 = api.get(f"{API}/queue", headers=p1_empty).json()
    assert q_p1["total"] == 1
    assert q_p1["items"][0]["id"] == q1_id

    q_p2 = api.get(f"{API}/queue", headers=p2_custom).json()
    assert q_p2["total"] == 1
    assert q_p2["items"][0]["id"] == q2_id

    # Cross-patient single-entry access denied -> 403; own/staff GET /queue/{id} -> 200
    assert api.get(f"{API}/queue/{q1_id}", headers=p1_empty).status_code == 200
    assert api.get(f"{API}/queue/{q2_id}", headers=staff).status_code == 200
    assert api.get(f"{API}/queue/{q2_id}", headers=p1_empty).status_code == 403
    assert api.get(f"{API}/queue/{q1_id}", headers=p2_custom).status_code == 403

    # Secondary negative HTTP checks: 403 & 404 on walk-in, check-in, and queue status
    nurse_ro = _auth(["scheduling:read"], roles=["nurse"])
    assert (
        api.post(
            f"{API}/walk-ins",
            json={
                "patient_id": str(fx["p1"].id),
                "department_id": str(fx["dept"].id),
                "doctor_user_id": fx["doc1"],
            },
            headers=nurse_ro,
        ).status_code
        == 403
    )
    assert (
        api.post(
            f"{API}/walk-ins",
            json={
                "patient_id": str(uuid4()),
                "department_id": str(fx["dept"].id),
                "doctor_user_id": fx["doc1"],
            },
            headers=staff,
        ).status_code
        == 404
    )
    assert (
        api.post(
            f"{API}/walk-ins",
            json={
                "patient_id": str(fx["p1"].id),
                "department_id": str(uuid4()),
                "doctor_user_id": fx["doc1"],
            },
            headers=staff,
        ).status_code
        == 404
    )
    assert api.post(f"{API}/appointments/{b2['id']}/check-in", headers=nurse_ro).status_code == 403
    assert api.post(f"{API}/appointments/{uuid4()}/check-in", headers=staff).status_code == 404
    assert (
        api.patch(
            f"{API}/queue/{q1_id}/status",
            json={"status": QueueStatus.READY_FOR_DOCTOR.value},
            headers=nurse_ro,
        ).status_code
        == 403
    )
    assert (
        api.patch(
            f"{API}/queue/{uuid4()}/status",
            json={"status": QueueStatus.READY_FOR_DOCTOR.value},
            headers=staff,
        ).status_code
        == 404
    )


def test_queue_urgency_sync_ordering_and_transitions(api, db, monkeypatch):
    fx = _seed_fixtures(db)
    staff = _auth(["scheduling:read", "scheduling:write"], roles=["receptionist"])

    # Walk-in p1 and p2 with no triage yet (both rank 0, p1 arrived first)
    w1_resp = api.post(
        f"{API}/walk-ins",
        json={
            "patient_id": str(fx["p1"].id),
            "department_id": str(fx["dept"].id),
            "doctor_user_id": fx["doc1"],
        },
        headers=staff,
    ).json()
    q1_id = w1_resp["queue_entry"]["id"]
    w2_resp = api.post(
        f"{API}/walk-ins",
        json={
            "patient_id": str(fx["p2"].id),
            "department_id": str(fx["dept"].id),
            "doctor_user_id": fx["doc1"],
        },
        headers=staff,
    ).json()
    q2_id = w2_resp["queue_entry"]["id"]
    appt2_id = w2_resp["appointment"]["id"]

    # Track db.commit calls during GET /queue: unchanged GET should NOT commit
    commit_count = 0
    orig_commit = db.commit

    def _counting_commit():
        nonlocal commit_count
        commit_count += 1
        return orig_commit()

    monkeypatch.setattr(db, "commit", _counting_commit)

    # Initially p1 is ahead of p2 (same rank 0, earlier arrival) and no commit happens
    items_before = api.get(f"{API}/queue", headers=staff).json()["items"]
    assert [i["id"] for i in items_before] == [q1_id, q2_id]
    assert commit_count == 0

    # Later, p2 is triaged as emergency in triage_sessions
    ts = TriageSession(
        patient_id=fx["p2"].id,
        created_by_user_id="nurse-1",
        status="emergency_escalated",
        urgency_level="emergency",
        is_emergency=True,
    )
    db.add(ts)
    db.flush()

    # Queue listing syncs urgency from triage, commits once, and re-orders p2 first
    items_after = api.get(f"{API}/queue", headers=staff).json()["items"]
    assert [i["id"] for i in items_after] == [q2_id, q1_id]
    assert items_after[0]["urgency_level"] == "emergency"
    assert items_after[0]["urgency_rank"] == 4
    assert commit_count == 1

    # Subsequent unchanged GET /queue does NOT commit again
    assert api.get(f"{API}/queue", headers=staff).status_code == 200
    assert commit_count == 1

    # Soft-deleting the linked triage session does not break GET /queue
    ts.deleted_at = datetime.now(UTC)
    db.flush()
    still_ok = api.get(f"{API}/queue", headers=staff)
    assert still_ok.status_code == 200
    assert len(still_ok.json()["items"]) == 2

    # Minimal payload check
    forbidden_fields = {
        "notes",
        "clinical_notes",
        "diagnoses",
        "vitals",
        "prescriptions",
        "chief_complaint",
    }
    assert forbidden_fields.isdisjoint(items_after[0].keys())

    # Invalid direct transition waiting -> done -> 400
    assert (
        api.patch(
            f"{API}/queue/{q2_id}/status",
            json={"status": QueueStatus.DONE.value},
            headers=staff,
        ).status_code
        == 400
    )

    # Valid transitions: waiting -> ready_for_doctor -> in_consultation -> done
    for st in (
        QueueStatus.READY_FOR_DOCTOR.value,
        QueueStatus.IN_CONSULTATION.value,
        QueueStatus.DONE.value,
    ):
        resp = api.patch(
            f"{API}/queue/{q2_id}/status",
            json={"status": st},
            headers=staff,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == st

    # Linked checked_in appointment is completed when queue entry reaches done
    appt2 = api.get(f"{API}/appointments/{appt2_id}", headers=staff).json()
    assert appt2["status"] == AppointmentStatus.COMPLETED.value

    # Transition out of done rejected -> 400
    assert (
        api.patch(
            f"{API}/queue/{q2_id}/status",
            json={"status": QueueStatus.WAITING.value},
            headers=staff,
        ).status_code
        == 400
    )


# ==============================================================================
# 3. REAL POSTGRESQL CONSTRAINTS, CONCURRENCY, AND MIGRATION TESTS
# ==============================================================================


def test_postgres_partial_unique_index_enforced(db):
    fx = _seed_fixtures(db)
    now = datetime.now(UTC)

    q1 = QueueEntry(
        patient_id=fx["p1"].id,
        department_id=fx["dept"].id,
        doctor_user_id=fx["doc1"],
        status=QueueStatus.WAITING.value,
        urgency_rank=0,
        arrived_at=now,
    )
    db.add(q1)
    db.flush()

    # Second active QueueEntry for same patient violates uq_queue_entries_active_patient
    q_dup = QueueEntry(
        patient_id=fx["p1"].id,
        department_id=fx["dept2"].id,
        doctor_user_id=fx["doc2"],
        status=QueueStatus.WAITING.value,
        urgency_rank=0,
        arrived_at=now,
    )
    db.add(q_dup)
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_postgres_concurrent_booking_doctor_and_patient_locks():
    try:
        conn = engine.connect()
        conn.execute(text("SELECT 1 FROM queue_entries LIMIT 1"))
        conn.close()
    except Exception:
        pytest.skip("No migrated PostgreSQL available")

    suffix = uuid4().hex[:6]
    monday = _next_monday()
    slot_dt = datetime.combine(monday, time(10, 0), tzinfo=service._clinic_tz())
    doc1 = f"conc-doc1-{suffix}"
    doc2 = f"conc-doc2-{suffix}"

    with Session(bind=engine) as setup_db:
        dept = Department(code=f"CD{suffix[:4].upper()}", name="Concurrency Dept", is_active=True)
        setup_db.add(dept)
        setup_db.flush()
        p1 = Patient(
            mrn=f"MRN-C1-{suffix}",
            first_name="ConcOne",
            father_name="Test",
            date_of_birth=date(1990, 1, 1),
            sex="male",
            phone=f"+251922{int(suffix[:4], 16) % 10000:04d}01",
        )
        p2 = Patient(
            mrn=f"MRN-C2-{suffix}",
            first_name="ConcTwo",
            father_name="Test",
            date_of_birth=date(1991, 1, 1),
            sex="female",
            phone=f"+251922{int(suffix[:4], 16) % 10000:04d}02",
        )
        setup_db.add_all([p1, p2])
        setup_db.add_all(
            [
                Schedule(
                    doctor_user_id=doc1,
                    department_id=dept.id,
                    weekday=monday.weekday(),
                    start_time=time(9, 0),
                    end_time=time(12, 0),
                    slot_minutes=30,
                ),
                Schedule(
                    doctor_user_id=doc2,
                    department_id=dept.id,
                    weekday=monday.weekday(),
                    start_time=time(9, 0),
                    end_time=time(12, 0),
                    slot_minutes=30,
                ),
            ]
        )
        setup_db.commit()
        dept_id, p1_id, p2_id = dept.id, p1.id, p2.id

    actor = AuthenticatedUser(
        user_id="conc-staff",
        roles=["receptionist"],
        permissions={"scheduling:read", "scheduling:write"},
    )

    def _try_book(patient_id, doctor_id, dt):
        with Session(bind=engine) as sess:
            try:
                appt = service.book_appointment(
                    sess,
                    AppointmentBookRequest(
                        patient_id=patient_id,
                        doctor_user_id=doctor_id,
                        department_id=dept_id,
                        scheduled_at=dt,
                    ),
                    actor,
                )
                sess.commit()
                return ("ok", appt.id)
            except AppError as exc:
                sess.rollback()
                return ("err", exc.code)

    try:
        # 1. Two different patients concurrently booking same doctor & slot -> 1 ok, 1 SLOT_CONFLICT
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_try_book, p1_id, doc1, slot_dt)
            f2 = pool.submit(_try_book, p2_id, doc1, slot_dt)
            res_doc = sorted([f1.result(), f2.result()], key=lambda x: x[0])
        assert res_doc[0][0] == "err" and res_doc[0][1] == "SLOT_CONFLICT"
        assert res_doc[1][0] == "ok"

        # 2. Same patient concurrently booking two different doctors -> 1 ok, 1 PATIENT_CONFLICT
        slot_dt2 = datetime.combine(monday, time(10, 30), tzinfo=service._clinic_tz())
        with ThreadPoolExecutor(max_workers=2) as pool:
            f3 = pool.submit(_try_book, p2_id, doc1, slot_dt2)
            f4 = pool.submit(_try_book, p2_id, doc2, slot_dt2)
            res_pat = sorted([f3.result(), f4.result()], key=lambda x: x[0])
        assert res_pat[0][0] == "err" and res_pat[0][1] == "PATIENT_CONFLICT"
        assert res_pat[1][0] == "ok"
    finally:
        with Session(bind=engine) as cleanup_db:
            cleanup_db.execute(
                text("DELETE FROM appointments WHERE department_id = :d"), {"d": dept_id}
            )
            cleanup_db.execute(
                text("DELETE FROM schedules WHERE department_id = :d"), {"d": dept_id}
            )
            cleanup_db.execute(
                text("DELETE FROM patients WHERE id IN (:p1, :p2)"), {"p1": p1_id, "p2": p2_id}
            )
            cleanup_db.execute(text("DELETE FROM departments WHERE id = :d"), {"d": dept_id})
            cleanup_db.commit()


def test_postgres_migrations_upgrade_and_downgrade(monkeypatch):
    settings = get_settings()
    base_url = make_url(settings.direct_database_url)
    admin_url = base_url.set(database="postgres").render_as_string(hide_password=False)
    # psycopg.connect expects postgresql:// rather than postgresql+psycopg://
    pg_admin_url = admin_url.replace("postgresql+psycopg://", "postgresql://", 1)

    temp_db = f"test_mig_{uuid4().hex[:12]}"
    try:
        admin_conn = psycopg.connect(pg_admin_url, autocommit=True)
    except Exception:
        pytest.skip("PostgreSQL maintenance database unavailable for isolated migration test")

    created = False
    try:
        admin_conn.execute(f'CREATE DATABASE "{temp_db}"')
        created = True
    except Exception as exc:
        admin_conn.close()
        pytest.skip(f"Cannot create temporary PostgreSQL database for migration test: {exc}")

    temp_url = base_url.set(database=temp_db).render_as_string(hide_password=False)
    pg_temp_url = temp_url.replace("postgresql+psycopg://", "postgresql://", 1)
    monkeypatch.setenv("DIRECT_DATABASE_URL", temp_url)
    get_settings.cache_clear()

    cfg = Config("alembic.ini")
    try:
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "0004_scheduling_clinical")
        command.upgrade(cfg, "head")

        with psycopg.connect(pg_temp_url) as verify_conn:
            has_queue = verify_conn.execute("SELECT to_regclass('public.queue_entries')").fetchone()
            has_idx = verify_conn.execute(
                "SELECT to_regclass('public.ix_appointments_doctor_scheduled')"
            ).fetchone()
            assert has_queue is not None and has_queue[0] == "queue_entries"
            assert has_idx is not None and has_idx[0] == "ix_appointments_doctor_scheduled"
    finally:
        get_settings.cache_clear()
        if created:
            try:
                admin_conn.execute(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = %s AND pid <> pg_backend_pid()",
                    (temp_db,),
                )
                admin_conn.execute(f'DROP DATABASE IF EXISTS "{temp_db}"')
            finally:
                admin_conn.close()
        else:
            admin_conn.close()
