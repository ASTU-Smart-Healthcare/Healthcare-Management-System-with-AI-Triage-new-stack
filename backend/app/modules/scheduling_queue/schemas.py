from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.scheduling_queue.models import QueueStatus


class DepartmentSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str


class AvailableSlotOut(BaseModel):
    start_at: datetime
    end_at: datetime
    slot_minutes: int
    doctor_user_id: str
    department_id: UUID
    is_available: bool


class AvailabilityResponse(BaseModel):
    date: date
    department_id: UUID | None = None
    doctor_user_id: str | None = None
    slots: list[AvailableSlotOut]


class AppointmentBookRequest(BaseModel):
    patient_id: UUID | None = None
    doctor_user_id: str = Field(min_length=1, max_length=128)
    doctor_name: str | None = Field(default=None, max_length=120)
    department_id: UUID
    scheduled_at: datetime
    slot_minutes: int | None = Field(default=None, ge=5, le=240)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("doctor_user_id")
    @classmethod
    def strip_doctor_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("doctor_user_id cannot be blank.")
        return cleaned

    @field_validator("scheduled_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("scheduled_at must be timezone-aware.")
        return value


class AppointmentCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    doctor_user_id: str
    doctor_name: str | None
    department_id: UUID
    department: DepartmentSummaryOut | None = None
    scheduled_at: datetime
    slot_minutes: int
    status: str
    source: str
    notes: str | None
    created_at: datetime
    updated_at: datetime


class AppointmentPage(BaseModel):
    total: int
    items: list[AppointmentOut]


class WalkInRequest(BaseModel):
    patient_id: UUID
    department_id: UUID
    doctor_user_id: str = Field(min_length=1, max_length=128)
    doctor_name: str | None = Field(default=None, max_length=120)
    triage_session_id: UUID | None = None
    slot_minutes: int = Field(default=15, ge=5, le=240)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("doctor_user_id")
    @classmethod
    def strip_doctor_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("doctor_user_id cannot be blank.")
        return cleaned


class CheckInRequest(BaseModel):
    triage_session_id: UUID | None = None


class QueueEntryOut(BaseModel):
    """Minimal operational queue payload (never exposes clinical notes, vitals, or diagnoses)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    appointment_id: UUID | None
    triage_session_id: UUID | None
    department_id: UUID
    department: DepartmentSummaryOut | None = None
    doctor_user_id: str | None
    status: str
    urgency_level: str | None
    urgency_rank: int
    arrived_at: datetime
    called_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class QueueEntryPage(BaseModel):
    total: int
    items: list[QueueEntryOut]


class QueueStatusUpdate(BaseModel):
    status: QueueStatus


class CheckInResponse(BaseModel):
    appointment: AppointmentOut
    queue_entry: QueueEntryOut
