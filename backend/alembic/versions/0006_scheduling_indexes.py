"""add composite index on appointments for doctor schedule queries

Revision ID: 0006_scheduling_indexes
Revises: 0005_scheduling_queue
Create Date: 2027-01-01 01:00:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006_scheduling_indexes"
down_revision: str | None = "0005_scheduling_queue"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_appointments_doctor_scheduled",
        "appointments",
        ["doctor_user_id", "scheduled_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_appointments_doctor_scheduled", table_name="appointments")
