from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.models import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class TriageQuestion(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Database-driven guided triage question (no hardcoded prompts or options)."""

    __tablename__ = "triage_questions"

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    prompt_i18n: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False)
    options_i18n: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    min_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_value: Mapped[float | None] = mapped_column(Float, nullable=True)


class RedFlagRule(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Database-driven deterministic emergency/urgent red-flag rule."""

    __tablename__ = "red_flag_rules"

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name_i18n: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    description_i18n: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    condition_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="emergency")
    target_urgency: Mapped[str] = mapped_column(String(32), nullable=False, default="emergency")
    recommended_department_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class TriageSession(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Tracks a patient's triage encounter, answers, and deterministic classification."""

    __tablename__ = "triage_sessions"

    # Logical UUID references only; patients & scheduling_queue tables are owned by other modules.
    patient_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    appointment_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    created_by_user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="in_progress", index=True
    )
    urgency_level: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    is_emergency: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    emergency_locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    matched_red_flag_codes: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    recommended_department_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    recommended_department_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    chief_complaint: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_suggestion_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    answers: Mapped[list["TriageAnswer"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )
    vitals_records: Mapped[list["TriageVitalsRecord"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )
    overrides: Mapped[list["TriageOverride"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )


class TriageAnswer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Single answer submitted for a guided triage question within a session."""

    __tablename__ = "triage_answers"
    __table_args__ = (
        UniqueConstraint("session_id", "question_id", name="uq_triage_session_question"),
    )

    session_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("triage_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("triage_questions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    question_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # Stored as {"value": <scalar|list>} for unambiguous JSONB handling.
    answer_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    answered_by_user_id: Mapped[str] = mapped_column(String(128), nullable=False)

    session: Mapped[TriageSession] = relationship(back_populates="answers")
    question: Mapped[TriageQuestion] = relationship()


class TriageVitalsRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Nurse-recorded physiological vital signs linked to a triage session."""

    __tablename__ = "triage_vitals_records"

    session_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("triage_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Logical UUID reference only; patients table is owned by another module.
    patient_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    recorded_by_user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    heart_rate_bpm: Mapped[int] = mapped_column(Integer, nullable=False)
    respiratory_rate: Mapped[int] = mapped_column(Integer, nullable=False)
    systolic_bp: Mapped[int] = mapped_column(Integer, nullable=False)
    diastolic_bp: Mapped[int] = mapped_column(Integer, nullable=False)
    spo2_pct: Mapped[float] = mapped_column(Float, nullable=False)
    pain_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gcs_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blood_glucose_mg_dl: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    height_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    session: Mapped[TriageSession] = relationship(back_populates="vitals_records")


class TriageOverride(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable record of a nurse/doctor clinical override of triage classification."""

    __tablename__ = "triage_overrides"

    session_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("triage_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    overridden_by_user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    previous_urgency: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_urgency: Mapped[str] = mapped_column(String(32), nullable=False)
    previous_department_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_department_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)

    session: Mapped[TriageSession] = relationship(back_populates="overrides")
