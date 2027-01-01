from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.models import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.admin_config.models import Department


class VisitStatus(StrEnum):
    OPEN = "open"
    IN_CONSULTATION = "in_consultation"
    AWAITING_LAB = "awaiting_lab"
    CLOSED = "closed"


class PrescriptionStatus(StrEnum):
    ISSUED = "issued"
    PARTIALLY_DISPENSED = "partially_dispensed"
    DISPENSED = "dispensed"
    CANCELLED = "cancelled"


class ICD10Code(Base):
    __tablename__ = "icd10_codes"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    description: Mapped[str] = mapped_column(String(300), nullable=False)


class Visit(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "visits"

    patient_id: Mapped[UUID] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    appointment_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    doctor_user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    doctor_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    department_id: Mapped[UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    visit_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=VisitStatus.OPEN.value,
        index=True,
    )
    chief_complaint: Mapped[str | None] = mapped_column(Text, nullable=True)
    clinical_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    department: Mapped[Department] = relationship()
    diagnoses: Mapped[list["VisitDiagnosis"]] = relationship(
        back_populates="visit",
        order_by="VisitDiagnosis.is_primary.desc(), VisitDiagnosis.created_at.asc()",
    )
    prescriptions: Mapped[list["Prescription"]] = relationship(
        back_populates="visit",
        primaryjoin=(
            "and_(Visit.id == Prescription.visit_id, Prescription.deleted_at.is_(None))"
        ),
        order_by="Prescription.created_at.asc()",
    )


class VisitDiagnosis(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "visit_diagnoses"

    visit_id: Mapped[UUID] = mapped_column(
        ForeignKey("visits.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    icd10_code: Mapped[str] = mapped_column(
        ForeignKey("icd10_codes.code", ondelete="RESTRICT"),
        nullable=False,
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    visit: Mapped[Visit] = relationship(back_populates="diagnoses")
    icd10: Mapped[ICD10Code] = relationship()


class Prescription(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "prescriptions"

    visit_id: Mapped[UUID] = mapped_column(
        ForeignKey("visits.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[UUID] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    prescribed_by_user_id: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PrescriptionStatus.ISSUED.value,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    visit: Mapped[Visit] = relationship(back_populates="prescriptions")
    items: Mapped[list["PrescriptionItem"]] = relationship(
        back_populates="prescription",
        order_by="PrescriptionItem.created_at.asc()",
    )


class PrescriptionItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "prescription_items"

    prescription_id: Mapped[UUID] = mapped_column(
        ForeignKey("prescriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    drug_name: Mapped[str] = mapped_column(String(160), nullable=False)
    dose: Mapped[str] = mapped_column(String(80), nullable=False)
    frequency: Mapped[str] = mapped_column(String(80), nullable=False)
    duration: Mapped[str] = mapped_column(String(80), nullable=False)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)

    prescription: Mapped[Prescription] = relationship(back_populates="items")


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
