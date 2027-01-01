"""Scheduling and queue business interface. Other modules call these functions."""

from typing import Literal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.modules.scheduling_queue.models import (
    PREVIOUS_APPOINTMENT_STATUSES,
    UPCOMING_APPOINTMENT_STATUSES,
    Appointment,
)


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
