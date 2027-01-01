from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.models import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class LabOrderStatus(StrEnum):
    ORDERED = "ordered"
    SAMPLE_COLLECTED = "sample_collected"
    RESULT_ENTERED = "result_entered"
    REVIEWED = "reviewed"


class LabTest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "lab_tests"

    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class LabOrder(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "lab_orders"

    visit_id: Mapped[UUID] = mapped_column(
        ForeignKey("clinical_visits.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[UUID] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    lab_test_id: Mapped[UUID] = mapped_column(
        ForeignKey("lab_tests.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    ordered_by_user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    ordered_by_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ordered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=LabOrderStatus.ORDERED.value,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    lab_test: Mapped[LabTest] = relationship()
