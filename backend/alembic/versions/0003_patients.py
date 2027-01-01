"""patients

Revision ID: 0003_patients
Revises: 0002_admin_config
Create Date: 2026-12-30 00:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_patients"
down_revision: str | None = "0002_admin_config"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid(), primary_key=True)


def _times() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    ]


def upgrade() -> None:
    op.execute(sa.schema.CreateSequence(sa.Sequence("patient_mrn_seq")))
    op.create_table(
        "patients",
        _id(),
        sa.Column("mrn", sa.String(20), nullable=False, unique=True),
        sa.Column("user_id", sa.String(128), nullable=True, unique=True),
        sa.Column("first_name", sa.String(80), nullable=False),
        sa.Column("father_name", sa.String(80), nullable=False),
        sa.Column("grandfather_name", sa.String(80), nullable=True),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("sex", sa.String(6), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("address", sa.String(200), nullable=True),
        sa.Column("emergency_contact_name", sa.String(120), nullable=True),
        sa.Column("emergency_contact_phone", sa.String(20), nullable=True),
        sa.Column("allergies", sa.Text(), nullable=True),
        sa.Column("chronic_conditions", sa.Text(), nullable=True),
        *_times(),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_patients_phone", "patients", ["phone"])
    # Supabase exposes public tables to its own API roles; no policies means deny.
    op.execute("ALTER TABLE patients ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("patients")
    op.execute(sa.schema.DropSequence(sa.Sequence("patient_mrn_seq")))
