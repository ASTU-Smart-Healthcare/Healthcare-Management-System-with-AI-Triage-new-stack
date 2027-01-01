"""lab_tests, lab_orders, drugs, and prescription_items catalog link

Revision ID: 0005_lab_pharmacy_stubs
Revises: 0004_scheduling_clinical
Create Date: 2026-12-31 00:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_lab_pharmacy_stubs"
down_revision: str | None = "0004_scheduling_clinical"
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
    op.create_table(
        "lab_tests",
        _id(),
        sa.Column("code", sa.String(length=32), nullable=False, unique=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        *_times(),
    )

    op.create_table(
        "lab_orders",
        _id(),
        sa.Column(
            "visit_id",
            sa.Uuid(),
            sa.ForeignKey("clinical_visits.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patients.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "lab_test_id",
            sa.Uuid(),
            sa.ForeignKey("lab_tests.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("ordered_by_user_id", sa.String(length=128), nullable=False),
        sa.Column("ordered_by_name", sa.String(length=120), nullable=True),
        sa.Column("ordered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        *_times(),
    )
    op.create_index("ix_lab_orders_visit_id", "lab_orders", ["visit_id"])
    op.create_index("ix_lab_orders_patient_id", "lab_orders", ["patient_id"])
    op.create_index("ix_lab_orders_lab_test_id", "lab_orders", ["lab_test_id"])
    op.create_index("ix_lab_orders_ordered_by_user_id", "lab_orders", ["ordered_by_user_id"])
    op.create_index("ix_lab_orders_status", "lab_orders", ["status"])

    op.create_table(
        "drugs",
        _id(),
        sa.Column("code", sa.String(length=32), nullable=False, unique=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("form", sa.String(length=60), nullable=True),
        sa.Column("strength", sa.String(length=60), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        *_times(),
    )

    op.add_column(
        "prescription_items",
        sa.Column(
            "drug_id",
            sa.Uuid(),
            sa.ForeignKey("drugs.id", ondelete="RESTRICT"),
            nullable=True,
        ),
    )
    op.add_column(
        "prescription_items",
        sa.Column("quantity", sa.Integer(), nullable=True),
    )
    op.create_index("ix_prescription_items_drug_id", "prescription_items", ["drug_id"])


def downgrade() -> None:
    op.drop_index("ix_prescription_items_drug_id", table_name="prescription_items")
    op.drop_column("prescription_items", "quantity")
    op.drop_column("prescription_items", "drug_id")
    op.drop_table("drugs")
    op.drop_table("lab_orders")
    op.drop_table("lab_tests")
