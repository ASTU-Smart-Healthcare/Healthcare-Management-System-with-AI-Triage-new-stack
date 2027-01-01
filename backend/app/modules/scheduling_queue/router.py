from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.exceptions import ForbiddenError
from app.core.permissions import require_permission
from app.core.security import AuthenticatedUser, get_current_user
from app.modules.scheduling_queue import schemas, service
from app.modules.scheduling_queue.models import QueueStatus

router = APIRouter(prefix="/scheduling", tags=["scheduling_queue"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _require_scheduling_read_or_write(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    if (
        "*" in user.permissions
        or "scheduling:read" in user.permissions
        or "scheduling:write" in user.permissions
    ):
        return user
    raise ForbiddenError("Missing required permission: scheduling:read")


SchedulingRead = Depends(_require_scheduling_read_or_write)
SchedulingWrite = Depends(require_permission("scheduling:write"))


# --- Appointment Availability & Booking ---


@router.get("/slots", response_model=schemas.AvailabilityResponse)
def get_available_slots(
    day: date = Query(..., alias="date"),
    doctor_user_id: str | None = Query(default=None),
    department_id: UUID | None = Query(default=None),
    include_unavailable: bool = Query(default=False),
    db: Session = Depends(get_db),
    _: AuthenticatedUser = SchedulingRead,
) -> schemas.AvailabilityResponse:
    return service.get_available_slots(
        db,
        day=day,
        doctor_user_id=doctor_user_id,
        department_id=department_id,
        include_unavailable=include_unavailable,
    )


@router.post(
    "/appointments",
    response_model=schemas.AppointmentOut,
    status_code=status.HTTP_201_CREATED,
)
def book_appointment(
    payload: schemas.AppointmentBookRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = SchedulingRead,
):
    appt = service.book_appointment(db, payload, actor, ip_address=_client_ip(request))
    db.commit()
    db.refresh(appt)
    return appt


@router.get("/appointments", response_model=schemas.AppointmentPage)
def list_appointments(
    patient_id: UUID | None = Query(default=None),
    doctor_user_id: str | None = Query(default=None),
    department_id: UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    scope: Literal["all", "upcoming", "previous"] = Query(default="all"),
    day: date | None = Query(default=None, alias="date"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = SchedulingRead,
) -> dict[str, object]:
    total, items = service.list_appointments(
        db,
        actor,
        patient_id=patient_id,
        doctor_user_id=doctor_user_id,
        department_id=department_id,
        status_filter=status_filter,
        scope=scope,
        day=day,
        limit=limit,
        offset=offset,
    )
    return {"total": total, "items": items}


@router.get("/appointments/{appointment_id}", response_model=schemas.AppointmentOut)
def get_appointment(
    appointment_id: UUID,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = SchedulingRead,
):
    return service.get_appointment(db, appointment_id, actor)


@router.post("/appointments/{appointment_id}/cancel", response_model=schemas.AppointmentOut)
def cancel_appointment(
    appointment_id: UUID,
    request: Request,
    payload: schemas.AppointmentCancelRequest | None = None,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = SchedulingRead,
):
    appt = service.cancel_appointment(
        db,
        appointment_id,
        actor,
        reason=payload.reason if payload else None,
        ip_address=_client_ip(request),
    )
    db.commit()
    db.refresh(appt)
    return appt


# --- Walk-in Registration & Check-in ---


@router.post(
    "/walk-ins",
    response_model=schemas.CheckInResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_walk_in(
    payload: schemas.WalkInRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = SchedulingWrite,
):
    appt, queue_entry = service.register_walk_in(db, payload, actor, ip_address=_client_ip(request))
    db.commit()
    db.refresh(appt)
    db.refresh(queue_entry)
    return {"appointment": appt, "queue_entry": queue_entry}


@router.post("/appointments/{appointment_id}/check-in", response_model=schemas.CheckInResponse)
def check_in_appointment(
    appointment_id: UUID,
    request: Request,
    payload: schemas.CheckInRequest | None = None,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = SchedulingWrite,
):
    appt, queue_entry = service.check_in_appointment(
        db,
        appointment_id,
        actor,
        triage_session_id=payload.triage_session_id if payload else None,
        ip_address=_client_ip(request),
    )
    db.commit()
    db.refresh(appt)
    db.refresh(queue_entry)
    return {"appointment": appt, "queue_entry": queue_entry}


# --- Priority Queue ---


@router.get("/queue", response_model=schemas.QueueEntryPage)
def list_queue(
    active_only: bool = Query(default=True),
    status_filter: QueueStatus | None = Query(default=None, alias="status"),
    doctor_user_id: str | None = Query(default=None),
    department_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = SchedulingRead,
) -> dict[str, object]:
    total, items, changed = service.list_queue_entries(
        db,
        actor,
        active_only=active_only,
        status_filter=status_filter,
        doctor_user_id=doctor_user_id,
        department_id=department_id,
        limit=limit,
        offset=offset,
    )
    if changed:
        db.commit()
    return {"total": total, "items": items}


@router.get("/queue/{queue_entry_id}", response_model=schemas.QueueEntryOut)
def get_queue_entry(
    queue_entry_id: UUID,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = SchedulingRead,
):
    entry, changed = service.get_queue_entry(db, queue_entry_id, actor)
    if changed:
        db.commit()
    return entry


@router.patch("/queue/{queue_entry_id}/status", response_model=schemas.QueueEntryOut)
def update_queue_status(
    queue_entry_id: UUID,
    payload: schemas.QueueStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = SchedulingWrite,
):
    entry = service.transition_queue_entry(
        db,
        queue_entry_id,
        payload.status,
        actor,
        ip_address=_client_ip(request),
    )
    db.commit()
    db.refresh(entry)
    return entry
