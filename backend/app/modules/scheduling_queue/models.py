from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.models import TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.admin_config.models import Department


class AppointmentStatus(StrEnum):
    BOOKED = "booked"
    CHECKED_IN = "checked_in"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class AppointmentSource(StrEnum):
    ONLINE = "online"
    WALK_IN = "walk_in"


UPCOMING_APPOINTMENT_STATUSES = (
    AppointmentStatus.BOOKED.value,
    AppointmentStatus.CHECKED_IN.value,
)
PREVIOUS_APPOINTMENT_STATUSES = (
    AppointmentStatus.COMPLETED.value,
    AppointmentStatus.CANCELLED.value,
    AppointmentStatus.NO_SHOW.value,
)


class Appointment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "appointments"

    patient_id: Mapped[UUID] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    doctor_user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    doctor_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    department_id: Mapped[UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    slot_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=AppointmentStatus.BOOKED.value,
        index=True,
    )
    source: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=AppointmentSource.ONLINE.value,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    department: Mapped[Department] = relationship()


class QueueStatus(StrEnum):
    WAITING = "waiting"
    READY_FOR_DOCTOR = "ready_for_doctor"
    IN_CONSULTATION = "in_consultation"
    DONE = "done"


ACTIVE_QUEUE_STATUSES = (
    QueueStatus.WAITING.value,
    QueueStatus.READY_FOR_DOCTOR.value,
    QueueStatus.IN_CONSULTATION.value,
)


class QueueEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "queue_entries"
    __table_args__ = (
        Index(
            "uq_queue_entries_active_patient",
            "patient_id",
            unique=True,
            postgresql_where=text("status IN ('waiting', 'ready_for_doctor', 'in_consultation')"),
        ),
    )

    patient_id: Mapped[UUID] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    appointment_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    # Logical reference only; triage_sessions is owned by the triage module.
    triage_session_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
        index=True,
    )
    department_id: Mapped[UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    doctor_user_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=QueueStatus.WAITING.value,
        index=True,
    )
    urgency_level: Mapped[str | None] = mapped_column(String(32), nullable=True)
    urgency_rank: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)
    arrived_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    department: Mapped[Department] = relationship()
    appointment: Mapped[Appointment | None] = relationship()
