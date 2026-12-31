from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.models import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class ICD10Code(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Database-driven ICD-10 diagnosis code catalog (no hardcoded entries)."""

    __tablename__ = "icd10_codes"

    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    chapter: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Visit(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Doctor consultation visit record with SOAP notes and lifecycle tracking."""

    __tablename__ = "clinical_visits"

    # Logical UUID references only; other modules own patients/scheduling/departments.
    patient_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    doctor_user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    triage_session_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    appointment_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    department_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    department_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open", index=True)
    chief_complaint: Mapped[str | None] = mapped_column(Text, nullable=True)
    subjective_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    objective_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    assessment_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    plan_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    diagnoses: Mapped[list["Diagnosis"]] = relationship(
        back_populates="visit",
        cascade="all, delete-orphan",
    )


class Diagnosis(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Diagnosis linked to a doctor visit and an ICD-10 catalog entry."""

    __tablename__ = "clinical_diagnoses"

    visit_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinical_visits.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    icd10_code_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("icd10_codes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # Snapshots preserve the recorded code/title even if the catalog entry is later updated.
    icd10_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    icd10_title: Mapped[str] = mapped_column(String(255), nullable=False)
    diagnosis_type: Mapped[str] = mapped_column(String(32), nullable=False, default="primary")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by_user_id: Mapped[str] = mapped_column(String(128), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    visit: Mapped[Visit] = relationship(back_populates="diagnoses")
    catalog_entry: Mapped[ICD10Code] = relationship()
