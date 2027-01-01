"""priority queue entries and scheduling indexes

Revision ID: 0005_scheduling_queue
Revises: 0004_scheduling_clinical
Create Date: 2027-01-01 00:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_scheduling_queue"
down_revision: str | None = "0004_scheduling_clinical"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "queue_entries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patients.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "appointment_id",
            sa.Uuid(),
            sa.ForeignKey("appointments.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("triage_session_id", sa.Uuid(), nullable=True),
        sa.Column(
            "department_id",
            sa.Uuid(),
            sa.ForeignKey("departments.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("doctor_user_id", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("urgency_level", sa.String(length=32), nullable=True),
        sa.Column("urgency_rank", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("arrived_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("called_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_queue_entries_patient_id", "queue_entries", ["patient_id"])
    op.create_index("ix_queue_entries_appointment_id", "queue_entries", ["appointment_id"])
    op.create_index("ix_queue_entries_triage_session_id", "queue_entries", ["triage_session_id"])
    op.create_index("ix_queue_entries_department_id", "queue_entries", ["department_id"])
    op.create_index("ix_queue_entries_doctor_user_id", "queue_entries", ["doctor_user_id"])
    op.create_index("ix_queue_entries_status", "queue_entries", ["status"])
    op.create_index("ix_queue_entries_urgency_rank", "queue_entries", ["urgency_rank"])
    op.create_index("ix_queue_entries_arrived_at", "queue_entries", ["arrived_at"])
    op.create_index(
        "uq_queue_entries_active_patient",
        "queue_entries",
        ["patient_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('waiting', 'ready_for_doctor', 'in_consultation')"),
    )


def downgrade() -> None:
    op.drop_index("uq_queue_entries_active_patient", table_name="queue_entries")
    op.drop_index("ix_queue_entries_arrived_at", table_name="queue_entries")
    op.drop_index("ix_queue_entries_urgency_rank", table_name="queue_entries")
    op.drop_index("ix_queue_entries_status", table_name="queue_entries")
    op.drop_index("ix_queue_entries_doctor_user_id", table_name="queue_entries")
    op.drop_index("ix_queue_entries_department_id", table_name="queue_entries")
    op.drop_index("ix_queue_entries_triage_session_id", table_name="queue_entries")
    op.drop_index("ix_queue_entries_appointment_id", table_name="queue_entries")
    op.drop_index("ix_queue_entries_patient_id", table_name="queue_entries")
    op.drop_table("queue_entries")
