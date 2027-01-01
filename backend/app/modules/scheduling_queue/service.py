"""Scheduling and queue business interface. Other modules call these functions."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import write_audit_log
from app.core.config import get_settings
from app.core.exceptions import AppError, ForbiddenError
from app.core.security import AuthenticatedUser
from app.core.transition_engine import TransitionEngine, TransitionRule
from app.modules.admin_config import service as admin_service
from app.modules.admin_config.models import Department, Schedule
from app.modules.patients import service as patient_service
from app.modules.patients.models import Patient
from app.modules.scheduling_queue.models import (
    ACTIVE_QUEUE_STATUSES,
    PREVIOUS_APPOINTMENT_STATUSES,
    UPCOMING_APPOINTMENT_STATUSES,
    Appointment,
    AppointmentSource,
    AppointmentStatus,
    QueueEntry,
    QueueStatus,
)
from app.modules.scheduling_queue.schemas import (
    AppointmentBookRequest,
    AvailabilityResponse,
    AvailableSlotOut,
    WalkInRequest,
)
from app.modules.triage import service as triage_service
from app.modules.triage.red_flags import URGENCY_RANK

NON_BLOCKING_APPOINTMENT_STATUSES = (
    AppointmentStatus.CANCELLED.value,
    AppointmentStatus.NO_SHOW.value,
)

STAFF_READ_ROLES = frozenset({"administrator", "receptionist", "doctor", "nurse"})
STAFF_READ_PERMISSIONS = frozenset({"*", "scheduling:write", "clinical:read", "triage:read"})

APPOINTMENT_TRANSITION_ENGINE = TransitionEngine(
    resource_type="appointment",
    rules=[
        TransitionRule(
            AppointmentStatus.BOOKED.value,
            AppointmentStatus.CHECKED_IN.value,
            "scheduling:write",
        ),
        TransitionRule(
            AppointmentStatus.BOOKED.value,
            AppointmentStatus.CANCELLED.value,
            "scheduling:write",
        ),
        TransitionRule(
            AppointmentStatus.CHECKED_IN.value,
            AppointmentStatus.COMPLETED.value,
            "scheduling:write",
        ),
        TransitionRule(
            AppointmentStatus.BOOKED.value,
            AppointmentStatus.NO_SHOW.value,
            "scheduling:write",
        ),
    ],
)

# Allows an owning patient with `scheduling:read` to cancel their own booked appointment.
PATIENT_APPOINTMENT_CANCEL_ENGINE = TransitionEngine(
    resource_type="appointment",
    rules=[
        TransitionRule(
            AppointmentStatus.BOOKED.value,
            AppointmentStatus.CANCELLED.value,
            "scheduling:read",
        ),
    ],
)

QUEUE_TRANSITION_ENGINE = TransitionEngine(
    resource_type="queue_entry",
    rules=[
        TransitionRule(
            QueueStatus.WAITING.value,
            QueueStatus.READY_FOR_DOCTOR.value,
            "scheduling:write",
        ),
        TransitionRule(
            QueueStatus.READY_FOR_DOCTOR.value,
            QueueStatus.IN_CONSULTATION.value,
            "scheduling:write",
        ),
        TransitionRule(
            QueueStatus.IN_CONSULTATION.value,
            QueueStatus.DONE.value,
            "scheduling:write",
        ),
    ],
)


def _clinic_tz() -> ZoneInfo:
    return ZoneInfo(get_settings().clinic_timezone)


def _actor_role(actor: AuthenticatedUser) -> str:
    return (",".join(actor.roles) or "unknown")[:64]


def _has_staff_write(actor: AuthenticatedUser) -> bool:
    return "*" in actor.permissions or "scheduling:write" in actor.permissions


def _is_staff_reader(actor: AuthenticatedUser) -> bool:
    """Return True only for explicitly authorized staff roles or staff-level permissions."""
    if actor.permissions & STAFF_READ_PERMISSIONS:
        return True
    if "scheduling:read" in actor.permissions and set(actor.roles) & STAFF_READ_ROLES:
        return True
    return False


def _audit(
    db: Session,
    actor: AuthenticatedUser,
    action: str,
    resource_type: str,
    resource_id: str,
    *,
    before_json: dict | None = None,
    after_json: dict | None = None,
    ip_address: str | None = None,
) -> None:
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        before_json=before_json,
        after_json=after_json,
        ip_address=ip_address,
    )


def _advisory_lock(db: Session, key: str) -> None:
    """Serialize concurrent requests on PostgreSQL without breaking unit-test doubles."""
    bind = getattr(db, "bind", None)
    dialect_name = getattr(getattr(bind, "dialect", None), "name", None)
    if dialect_name == "postgresql":
        db.execute(select(func.pg_advisory_xact_lock(func.hashtext(key))))


def _get_active_department(db: Session, department_id: UUID) -> Department:
    dept = db.get(Department, department_id)
    if dept is None or not dept.is_active:
        raise AppError("NOT_FOUND", "Department was not found.", status.HTTP_404_NOT_FOUND)
    return dept


def _get_own_patient_or_none(db: Session, actor: AuthenticatedUser) -> Patient | None:
    return db.scalar(
        select(Patient).where(Patient.user_id == actor.user_id, Patient.deleted_at.is_(None))
    )


def _resolve_patient_for_booking(
    db: Session,
    actor: AuthenticatedUser,
    requested_patient_id: UUID | None,
) -> Patient:
    if _has_staff_write(actor):
        if requested_patient_id is None:
            raise AppError(
                "PATIENT_REQUIRED",
                "patient_id is required when booking on behalf of a patient.",
                status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        return patient_service.get(db, requested_patient_id)

    if requested_patient_id is not None:
        patient = patient_service.get(db, requested_patient_id)
        if patient.user_id != actor.user_id:
            raise ForbiddenError("You can only book appointments for your own patient record.")
        return patient

    patient = _get_own_patient_or_none(db, actor)
    if patient is None:
        raise AppError("NOT_FOUND", "You have no patient record yet.", status.HTTP_404_NOT_FOUND)
    return patient


def _resolve_triage_urgency(
    db: Session,
    patient_id: UUID,
    *,
    triage_session_id: UUID | None = None,
    appointment_id: UUID | None = None,
) -> tuple[UUID | None, str | None, int]:
    """Read urgency from the triage module without writing to triage tables."""
    if triage_session_id is not None:
        session = triage_service.get_session(db, triage_session_id)
        if session.patient_id != patient_id:
            raise AppError(
                "TRIAGE_PATIENT_MISMATCH",
                "Triage session does not belong to this patient.",
                status.HTTP_400_BAD_REQUEST,
            )
        urgency = session.urgency_level
        return session.id, urgency, URGENCY_RANK.get(urgency, 0) if urgency else 0

    sessions = triage_service.list_sessions(db, patient_id=patient_id)
    evaluated = [s for s in sessions if s.urgency_level is not None]
    if appointment_id is not None:
        for sess in evaluated:
            if sess.appointment_id == appointment_id:
                return sess.id, sess.urgency_level, URGENCY_RANK.get(sess.urgency_level, 0)
    if evaluated:
        latest = evaluated[0]
        return latest.id, latest.urgency_level, URGENCY_RANK.get(latest.urgency_level, 0)
    return None, None, 0


def _sync_active_queue_urgency(db: Session, entries: list[QueueEntry]) -> bool:
    """Refresh urgency on active queue entries in a single batch read from triage."""
    active_entries = [e for e in entries if e.status in ACTIVE_QUEUE_STATUSES]
    if not active_entries:
        return False

    patient_ids = [e.patient_id for e in active_entries]
    session_ids = [e.triage_session_id for e in active_entries if e.triage_session_id is not None]
    rows = triage_service.list_evaluated_urgencies_batch(
        db, patient_ids=patient_ids, session_ids=session_ids
    )
    if not rows:
        return False

    by_session: dict[UUID, tuple[UUID, UUID, UUID | None, str]] = {
        sess_id: (sess_id, pat_id, appt_id, urg) for sess_id, pat_id, appt_id, urg in rows
    }
    by_patient: dict[UUID, list[tuple[UUID, UUID, UUID | None, str]]] = {}
    for row in rows:
        by_patient.setdefault(row[1], []).append(row)

    changed = False
    for entry in active_entries:
        match: tuple[UUID, UUID, UUID | None, str] | None = None
        if entry.triage_session_id is not None and entry.triage_session_id in by_session:
            candidate = by_session[entry.triage_session_id]
            if candidate[1] == entry.patient_id:
                match = candidate
        if match is None:
            pat_rows = by_patient.get(entry.patient_id, [])
            if entry.appointment_id is not None:
                for row in pat_rows:
                    if row[2] == entry.appointment_id:
                        match = row
                        break
            if match is None and pat_rows:
                match = pat_rows[0]
        if match is None:
            continue

        triage_id, _pat_id, _appt_id, urgency_level = match
        urgency_rank = URGENCY_RANK.get(urgency_level, 0)
        if (
            entry.triage_session_id != triage_id
            or entry.urgency_level != urgency_level
            or entry.urgency_rank != urgency_rank
        ):
            entry.triage_session_id = triage_id
            entry.urgency_level = urgency_level
            entry.urgency_rank = urgency_rank
            changed = True

    if changed:
        db.flush()
    return changed


def _overlaps(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    return start_a < end_b and end_a > start_b


def _iter_period_slots(
    day: date, period: Schedule, tz: ZoneInfo
) -> list[tuple[datetime, datetime]]:
    cur = datetime.combine(day, period.start_time, tzinfo=tz)
    period_end = datetime.combine(day, period.end_time, tzinfo=tz)
    step = timedelta(minutes=period.slot_minutes)
    slots: list[tuple[datetime, datetime]] = []
    while cur + step <= period_end:
        slots.append((cur, cur + step))
        cur += step
    return slots


def list_patient_appointments(
    db: Session,
    patient_id: UUID,
    *,
    scope: Literal["all", "upcoming", "previous"] = "all",
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[Appointment]]:
    """Return paginated appointments owned by `patient_id`."""
    conditions = [Appointment.patient_id == patient_id]
    if scope == "upcoming":
        conditions.append(Appointment.status.in_(UPCOMING_APPOINTMENT_STATUSES))
        order_by = Appointment.scheduled_at.asc()
    elif scope == "previous":
        conditions.append(Appointment.status.in_(PREVIOUS_APPOINTMENT_STATUSES))
        order_by = Appointment.scheduled_at.desc()
    else:
        order_by = Appointment.scheduled_at.desc()

    total = db.scalar(select(func.count()).select_from(Appointment).where(*conditions)) or 0
    query = (
        select(Appointment)
        .options(joinedload(Appointment.department))
        .where(*conditions)
        .order_by(order_by)
        .limit(limit)
        .offset(offset)
    )
    return total, list(db.scalars(query).unique())


def get_available_slots(
    db: Session,
    *,
    day: date,
    doctor_user_id: str | None = None,
    department_id: UUID | None = None,
    include_unavailable: bool = False,
) -> AvailabilityResponse:
    """Compute available appointment slots from admin_config schedules and holidays."""
    if doctor_user_id is None and department_id is None:
        raise AppError(
            "FILTER_REQUIRED",
            "Provide doctor_user_id or department_id to query available slots.",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    if department_id is not None:
        _get_active_department(db, department_id)

    if doctor_user_id is not None:
        doctor_ids = [doctor_user_id]
    else:
        doctor_ids = list(
            db.scalars(
                select(Schedule.doctor_user_id)
                .where(
                    Schedule.department_id == department_id,
                    Schedule.weekday == day.weekday(),
                )
                .distinct()
                .order_by(Schedule.doctor_user_id)
            )
        )

    tz = _clinic_tz()
    day_start = datetime.combine(day, time.min, tzinfo=tz)
    day_end = day_start + timedelta(days=1)

    slots: list[AvailableSlotOut] = []
    for doc_id in doctor_ids:
        periods = admin_service.working_periods(db, doc_id, day)
        if department_id is not None:
            periods = [p for p in periods if p.department_id == department_id]
        if not periods:
            continue

        existing = list(
            db.scalars(
                select(Appointment).where(
                    Appointment.doctor_user_id == doc_id,
                    Appointment.status.notin_(NON_BLOCKING_APPOINTMENT_STATUSES),
                    Appointment.scheduled_at < day_end,
                    Appointment.scheduled_at >= day_start - timedelta(hours=4),
                )
            )
        )
        existing_windows = [
            (appt.scheduled_at, appt.scheduled_at + timedelta(minutes=appt.slot_minutes))
            for appt in existing
        ]

        for period in periods:
            for slot_start, slot_end in _iter_period_slots(day, period, tz):
                is_free = not any(
                    _overlaps(slot_start, slot_end, b_start, b_end)
                    for b_start, b_end in existing_windows
                )
                if is_free or include_unavailable:
                    slots.append(
                        AvailableSlotOut(
                            start_at=slot_start,
                            end_at=slot_end,
                            slot_minutes=period.slot_minutes,
                            doctor_user_id=doc_id,
                            department_id=period.department_id,
                            is_available=is_free,
                        )
                    )

    slots.sort(key=lambda s: (s.start_at, s.doctor_user_id))
    return AvailabilityResponse(
        date=day,
        department_id=department_id,
        doctor_user_id=doctor_user_id,
        slots=slots,
    )


def _match_working_slot(
    db: Session,
    *,
    doctor_user_id: str,
    department_id: UUID,
    scheduled_at: datetime,
    requested_slot_minutes: int | None,
) -> int:
    tz = _clinic_tz()
    local_start = scheduled_at.astimezone(tz)
    periods = [
        p
        for p in admin_service.working_periods(db, doctor_user_id, local_start.date())
        if p.department_id == department_id
    ]
    if not periods:
        raise AppError(
            "NO_SCHEDULE",
            "Doctor has no working schedule for this department on the selected date.",
            status.HTTP_400_BAD_REQUEST,
        )

    for period in periods:
        slot_minutes = requested_slot_minutes or period.slot_minutes
        if slot_minutes != period.slot_minutes:
            continue
        for slot_start, _slot_end in _iter_period_slots(local_start.date(), period, tz):
            if slot_start == local_start:
                return slot_minutes

    raise AppError(
        "INVALID_SLOT",
        "Requested time and duration do not match an available schedule slot.",
        status.HTTP_400_BAD_REQUEST,
    )


def _ensure_no_overlapping_appointment(
    db: Session,
    *,
    doctor_user_id: str,
    patient_id: UUID,
    start_at: datetime,
    slot_minutes: int,
) -> None:
    end_at = start_at + timedelta(minutes=slot_minutes)
    window_start = start_at - timedelta(hours=4)

    doc_appts = list(
        db.scalars(
            select(Appointment).where(
                Appointment.doctor_user_id == doctor_user_id,
                Appointment.status.notin_(NON_BLOCKING_APPOINTMENT_STATUSES),
                Appointment.scheduled_at < end_at,
                Appointment.scheduled_at >= window_start,
            )
        )
    )
    for appt in doc_appts:
        if _overlaps(
            start_at,
            end_at,
            appt.scheduled_at,
            appt.scheduled_at + timedelta(minutes=appt.slot_minutes),
        ):
            raise AppError(
                "SLOT_CONFLICT",
                "This doctor already has an appointment overlapping the requested time.",
                status.HTTP_409_CONFLICT,
            )

    pat_appts = list(
        db.scalars(
            select(Appointment).where(
                Appointment.patient_id == patient_id,
                Appointment.status.notin_(NON_BLOCKING_APPOINTMENT_STATUSES),
                Appointment.scheduled_at < end_at,
                Appointment.scheduled_at >= window_start,
            )
        )
    )
    for appt in pat_appts:
        if _overlaps(
            start_at,
            end_at,
            appt.scheduled_at,
            appt.scheduled_at + timedelta(minutes=appt.slot_minutes),
        ):
            raise AppError(
                "PATIENT_CONFLICT",
                "Patient already has an appointment overlapping the requested time.",
                status.HTTP_409_CONFLICT,
            )


def book_appointment(
    db: Session,
    payload: AppointmentBookRequest,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> Appointment:
    if payload.scheduled_at.astimezone(UTC) < datetime.now(UTC):
        raise AppError(
            "PAST_APPOINTMENT",
            "Cannot book an appointment in the past.",
            status.HTTP_400_BAD_REQUEST,
        )

    patient = _resolve_patient_for_booking(db, actor, payload.patient_id)
    department = _get_active_department(db, payload.department_id)

    # Acquire doctor and patient advisory locks in deterministic sorted order to prevent deadlocks.
    for lock_key in sorted((f"sched_doc:{payload.doctor_user_id}", f"sched_pat:{patient.id}")):
        _advisory_lock(db, lock_key)

    slot_minutes = _match_working_slot(
        db,
        doctor_user_id=payload.doctor_user_id,
        department_id=department.id,
        scheduled_at=payload.scheduled_at,
        requested_slot_minutes=payload.slot_minutes,
    )
    _ensure_no_overlapping_appointment(
        db,
        doctor_user_id=payload.doctor_user_id,
        patient_id=patient.id,
        start_at=payload.scheduled_at,
        slot_minutes=slot_minutes,
    )

    appt = Appointment(
        patient_id=patient.id,
        doctor_user_id=payload.doctor_user_id,
        doctor_name=payload.doctor_name,
        department_id=department.id,
        scheduled_at=payload.scheduled_at,
        slot_minutes=slot_minutes,
        status=AppointmentStatus.BOOKED.value,
        source=AppointmentSource.ONLINE.value,
        notes=payload.notes,
    )
    db.add(appt)
    db.flush()
    _audit(
        db,
        actor,
        "CREATE",
        "appointment",
        str(appt.id),
        after_json={
            "patient_id": str(appt.patient_id),
            "doctor_user_id": appt.doctor_user_id,
            "department_id": str(appt.department_id),
            "scheduled_at": appt.scheduled_at.isoformat(),
            "status": appt.status,
            "source": appt.source,
        },
        ip_address=ip_address,
    )
    return appt


def list_appointments(
    db: Session,
    actor: AuthenticatedUser,
    *,
    patient_id: UUID | None = None,
    doctor_user_id: str | None = None,
    department_id: UUID | None = None,
    status_filter: str | None = None,
    scope: Literal["all", "upcoming", "previous"] = "all",
    day: date | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[Appointment]]:
    conditions = []
    if not _is_staff_reader(actor):
        own_patient = _get_own_patient_or_none(db, actor)
        if own_patient is None:
            return 0, []
        if patient_id is not None and patient_id != own_patient.id:
            raise ForbiddenError("You can only view your own appointments.")
        conditions.append(Appointment.patient_id == own_patient.id)
    elif patient_id is not None:
        conditions.append(Appointment.patient_id == patient_id)

    if doctor_user_id is not None:
        conditions.append(Appointment.doctor_user_id == doctor_user_id)
    if department_id is not None:
        conditions.append(Appointment.department_id == department_id)
    if status_filter is not None:
        conditions.append(Appointment.status == status_filter)
    if scope == "upcoming":
        conditions.append(Appointment.status.in_(UPCOMING_APPOINTMENT_STATUSES))
    elif scope == "previous":
        conditions.append(Appointment.status.in_(PREVIOUS_APPOINTMENT_STATUSES))
    if day is not None:
        tz = _clinic_tz()
        day_start = datetime.combine(day, time.min, tzinfo=tz)
        conditions.append(Appointment.scheduled_at >= day_start)
        conditions.append(Appointment.scheduled_at < day_start + timedelta(days=1))

    total = db.scalar(select(func.count()).select_from(Appointment).where(*conditions)) or 0
    query = (
        select(Appointment)
        .options(joinedload(Appointment.department))
        .where(*conditions)
        .order_by(Appointment.scheduled_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return total, list(db.scalars(query).unique())


def get_appointment(
    db: Session,
    appointment_id: UUID,
    actor: AuthenticatedUser,
) -> Appointment:
    appt = db.scalar(
        select(Appointment)
        .options(joinedload(Appointment.department))
        .where(Appointment.id == appointment_id)
    )
    if appt is None:
        raise AppError("NOT_FOUND", "Appointment was not found.", status.HTTP_404_NOT_FOUND)
    if not _is_staff_reader(actor):
        patient = patient_service.get(db, appt.patient_id)
        if patient.user_id != actor.user_id:
            raise ForbiddenError("You can only view your own appointments.")
    return appt


def cancel_appointment(
    db: Session,
    appointment_id: UUID,
    actor: AuthenticatedUser,
    *,
    reason: str | None = None,
    ip_address: str | None = None,
) -> Appointment:
    appt = db.scalar(
        select(Appointment)
        .options(joinedload(Appointment.department))
        .where(Appointment.id == appointment_id)
    )
    if appt is None:
        raise AppError("NOT_FOUND", "Appointment was not found.", status.HTTP_404_NOT_FOUND)

    if _has_staff_write(actor):
        engine = APPOINTMENT_TRANSITION_ENGINE
    else:
        patient = patient_service.get(db, appt.patient_id)
        if patient.user_id != actor.user_id:
            raise ForbiddenError("You can only cancel your own appointments.")
        engine = PATIENT_APPOINTMENT_CANCEL_ENGINE

    engine.apply(
        db,
        entity=appt,
        entity_id=str(appt.id),
        target_status=AppointmentStatus.CANCELLED.value,
        actor=actor,
        ip_address=ip_address,
    )
    if reason:
        _audit(
            db,
            actor,
            "CANCEL_NOTE",
            "appointment",
            str(appt.id),
            after_json={"reason": reason},
            ip_address=ip_address,
        )
    return appt


def _ensure_no_active_queue_entry(db: Session, patient_id: UUID) -> None:
    existing = db.scalar(
        select(QueueEntry).where(
            QueueEntry.patient_id == patient_id,
            QueueEntry.status.in_(ACTIVE_QUEUE_STATUSES),
        )
    )
    if existing is not None:
        raise AppError(
            "DUPLICATE_QUEUE_ENTRY",
            "Patient already has an active queue entry.",
            status.HTTP_409_CONFLICT,
        )


def register_walk_in(
    db: Session,
    payload: WalkInRequest,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> tuple[Appointment, QueueEntry]:
    patient = patient_service.get(db, payload.patient_id)
    department = _get_active_department(db, payload.department_id)

    _advisory_lock(db, f"queue:{patient.id}")
    _ensure_no_active_queue_entry(db, patient.id)

    triage_id, urgency_level, urgency_rank = _resolve_triage_urgency(
        db,
        patient.id,
        triage_session_id=payload.triage_session_id,
    )
    now = datetime.now(UTC)

    appt = Appointment(
        patient_id=patient.id,
        doctor_user_id=payload.doctor_user_id,
        doctor_name=payload.doctor_name,
        department_id=department.id,
        scheduled_at=now,
        slot_minutes=payload.slot_minutes,
        status=AppointmentStatus.CHECKED_IN.value,
        source=AppointmentSource.WALK_IN.value,
        notes=payload.notes,
    )
    db.add(appt)
    db.flush()

    queue_entry = QueueEntry(
        patient_id=patient.id,
        appointment_id=appt.id,
        triage_session_id=triage_id,
        department_id=department.id,
        doctor_user_id=payload.doctor_user_id,
        status=QueueStatus.WAITING.value,
        urgency_level=urgency_level,
        urgency_rank=urgency_rank,
        arrived_at=now,
    )
    db.add(queue_entry)
    db.flush()

    _audit(
        db,
        actor,
        "CREATE",
        "appointment",
        str(appt.id),
        after_json={
            "patient_id": str(appt.patient_id),
            "source": appt.source,
            "status": appt.status,
            "department_id": str(appt.department_id),
        },
        ip_address=ip_address,
    )
    _audit(
        db,
        actor,
        "CREATE",
        "queue_entry",
        str(queue_entry.id),
        after_json={
            "patient_id": str(queue_entry.patient_id),
            "appointment_id": str(appt.id),
            "status": queue_entry.status,
            "urgency_level": queue_entry.urgency_level,
            "urgency_rank": queue_entry.urgency_rank,
        },
        ip_address=ip_address,
    )
    return appt, queue_entry


def check_in_appointment(
    db: Session,
    appointment_id: UUID,
    actor: AuthenticatedUser,
    *,
    triage_session_id: UUID | None = None,
    ip_address: str | None = None,
) -> tuple[Appointment, QueueEntry]:
    appt = db.scalar(
        select(Appointment)
        .options(joinedload(Appointment.department))
        .where(Appointment.id == appointment_id)
    )
    if appt is None:
        raise AppError("NOT_FOUND", "Appointment was not found.", status.HTTP_404_NOT_FOUND)

    if appt.status == AppointmentStatus.CHECKED_IN.value:
        raise AppError(
            "DUPLICATE_CHECK_IN",
            "Appointment is already checked in.",
            status.HTTP_409_CONFLICT,
        )

    _advisory_lock(db, f"queue:{appt.patient_id}")
    _ensure_no_active_queue_entry(db, appt.patient_id)

    APPOINTMENT_TRANSITION_ENGINE.apply(
        db,
        entity=appt,
        entity_id=str(appt.id),
        target_status=AppointmentStatus.CHECKED_IN.value,
        actor=actor,
        ip_address=ip_address,
    )

    triage_id, urgency_level, urgency_rank = _resolve_triage_urgency(
        db,
        appt.patient_id,
        triage_session_id=triage_session_id,
        appointment_id=appt.id,
    )
    now = datetime.now(UTC)

    queue_entry = QueueEntry(
        patient_id=appt.patient_id,
        appointment_id=appt.id,
        triage_session_id=triage_id,
        department_id=appt.department_id,
        doctor_user_id=appt.doctor_user_id,
        status=QueueStatus.WAITING.value,
        urgency_level=urgency_level,
        urgency_rank=urgency_rank,
        arrived_at=now,
    )
    db.add(queue_entry)
    db.flush()

    _audit(
        db,
        actor,
        "CREATE",
        "queue_entry",
        str(queue_entry.id),
        after_json={
            "patient_id": str(queue_entry.patient_id),
            "appointment_id": str(appt.id),
            "status": queue_entry.status,
            "urgency_level": queue_entry.urgency_level,
            "urgency_rank": queue_entry.urgency_rank,
        },
        ip_address=ip_address,
    )
    return appt, queue_entry


def list_queue_entries(
    db: Session,
    actor: AuthenticatedUser,
    *,
    active_only: bool = True,
    status_filter: QueueStatus | None = None,
    doctor_user_id: str | None = None,
    department_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[int, list[QueueEntry], bool]:
    conditions = []
    if not _is_staff_reader(actor):
        own_patient = _get_own_patient_or_none(db, actor)
        if own_patient is None:
            return 0, [], False
        conditions.append(QueueEntry.patient_id == own_patient.id)

    if status_filter is not None:
        conditions.append(QueueEntry.status == status_filter.value)
    elif active_only:
        conditions.append(QueueEntry.status.in_(ACTIVE_QUEUE_STATUSES))

    if doctor_user_id is not None:
        conditions.append(QueueEntry.doctor_user_id == doctor_user_id)
    if department_id is not None:
        conditions.append(QueueEntry.department_id == department_id)

    query = (
        select(QueueEntry)
        .options(joinedload(QueueEntry.department))
        .where(*conditions)
        .order_by(
            QueueEntry.urgency_rank.desc(),
            QueueEntry.arrived_at.asc(),
            QueueEntry.created_at.asc(),
        )
    )
    items = list(db.scalars(query).unique())
    changed = _sync_active_queue_urgency(db, items)
    if changed:
        items.sort(key=lambda e: (-e.urgency_rank, e.arrived_at, e.created_at))

    total = len(items)
    return total, items[offset : offset + limit], changed


def get_queue_entry(
    db: Session,
    queue_entry_id: UUID,
    actor: AuthenticatedUser,
) -> tuple[QueueEntry, bool]:
    entry = db.scalar(
        select(QueueEntry)
        .options(joinedload(QueueEntry.department))
        .where(QueueEntry.id == queue_entry_id)
    )
    if entry is None:
        raise AppError("NOT_FOUND", "Queue entry was not found.", status.HTTP_404_NOT_FOUND)
    if not _is_staff_reader(actor):
        patient = patient_service.get(db, entry.patient_id)
        if patient.user_id != actor.user_id:
            raise ForbiddenError("You can only view your own queue entry.")
    changed = _sync_active_queue_urgency(db, [entry])
    return entry, changed


def transition_queue_entry(
    db: Session,
    queue_entry_id: UUID,
    target_status: QueueStatus,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> QueueEntry:
    entry = db.scalar(
        select(QueueEntry)
        .options(joinedload(QueueEntry.department), joinedload(QueueEntry.appointment))
        .where(QueueEntry.id == queue_entry_id)
    )
    if entry is None:
        raise AppError("NOT_FOUND", "Queue entry was not found.", status.HTTP_404_NOT_FOUND)

    _advisory_lock(db, f"queue:{entry.patient_id}")
    QUEUE_TRANSITION_ENGINE.apply(
        db,
        entity=entry,
        entity_id=str(entry.id),
        target_status=target_status.value,
        actor=actor,
        ip_address=ip_address,
    )

    now = datetime.now(UTC)
    if target_status == QueueStatus.READY_FOR_DOCTOR and entry.called_at is None:
        entry.called_at = now
    elif target_status == QueueStatus.IN_CONSULTATION and entry.started_at is None:
        entry.started_at = now
    elif target_status == QueueStatus.DONE:
        if entry.completed_at is None:
            entry.completed_at = now
        if (
            entry.appointment is not None
            and entry.appointment.status == AppointmentStatus.CHECKED_IN.value
        ):
            APPOINTMENT_TRANSITION_ENGINE.apply(
                db,
                entity=entry.appointment,
                entity_id=str(entry.appointment.id),
                target_status=AppointmentStatus.COMPLETED.value,
                actor=actor,
                ip_address=ip_address,
            )

    db.flush()
    return entry
