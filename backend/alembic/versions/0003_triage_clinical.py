"""create triage and clinical tables

Revision ID: 0003_triage_clinical
Revises: 0001_baseline
Create Date: 2026-12-31 10:25:00+00:00

Note: Revision ID uses the 0003_ prefix to avoid colliding with the unmerged
origin/auth migration (0002_auth_rbac_departments). When origin/auth is merged,
update `down_revision` to "0002_auth_rbac_departments" to preserve a single head.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_triage_clinical"
down_revision: str | None = "0004_scheduling_clinical"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- Triage tables ---

    op.create_table(
        "triage_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("prompt_i18n", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("question_type", sa.String(length=32), nullable=False),
        sa.Column("options_i18n", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False, server_default="general"),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_required", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("min_value", sa.Float(), nullable=True),
        sa.Column("max_value", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_triage_questions_code", "triage_questions", ["code"], unique=True)

    op.create_table(
        "red_flag_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name_i18n", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("description_i18n", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("condition_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False, server_default="emergency"),
        sa.Column(
            "target_urgency", sa.String(length=32), nullable=False, server_default="emergency"
        ),
        sa.Column("recommended_department_code", sa.String(length=32), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_red_flag_rules_code", "red_flag_rules", ["code"], unique=True)

    op.create_table(
        "triage_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("appointment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by_user_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="in_progress"),
        sa.Column("urgency_level", sa.String(length=32), nullable=True),
        sa.Column("is_emergency", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("emergency_locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "matched_red_flag_codes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("recommended_department_code", sa.String(length=32), nullable=True),
        sa.Column("recommended_department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("chief_complaint", sa.Text(), nullable=True),
        sa.Column("ai_suggestion_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_triage_sessions_patient_id", "triage_sessions", ["patient_id"])
    op.create_index("ix_triage_sessions_appointment_id", "triage_sessions", ["appointment_id"])
    op.create_index(
        "ix_triage_sessions_created_by_user_id", "triage_sessions", ["created_by_user_id"]
    )
    op.create_index("ix_triage_sessions_status", "triage_sessions", ["status"])
    op.create_index("ix_triage_sessions_urgency_level", "triage_sessions", ["urgency_level"])
    op.create_index("ix_triage_sessions_is_emergency", "triage_sessions", ["is_emergency"])

    op.create_table(
        "triage_answers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("triage_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("triage_questions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("question_code", sa.String(length=64), nullable=False),
        sa.Column("answer_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("answered_by_user_id", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("session_id", "question_id", name="uq_triage_session_question"),
    )
    op.create_index("ix_triage_answers_session_id", "triage_answers", ["session_id"])
    op.create_index("ix_triage_answers_question_id", "triage_answers", ["question_id"])
    op.create_index("ix_triage_answers_question_code", "triage_answers", ["question_code"])

    op.create_table(
        "triage_vitals_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("triage_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recorded_by_user_id", sa.String(length=128), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("heart_rate_bpm", sa.Integer(), nullable=False),
        sa.Column("respiratory_rate", sa.Integer(), nullable=False),
        sa.Column("systolic_bp", sa.Integer(), nullable=False),
        sa.Column("diastolic_bp", sa.Integer(), nullable=False),
        sa.Column("spo2_pct", sa.Float(), nullable=False),
        sa.Column("pain_score", sa.Integer(), nullable=True),
        sa.Column("gcs_score", sa.Integer(), nullable=True),
        sa.Column("blood_glucose_mg_dl", sa.Float(), nullable=True),
        sa.Column("weight_kg", sa.Float(), nullable=True),
        sa.Column("height_cm", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_triage_vitals_records_session_id", "triage_vitals_records", ["session_id"])
    op.create_index("ix_triage_vitals_records_patient_id", "triage_vitals_records", ["patient_id"])
    op.create_index(
        "ix_triage_vitals_records_recorded_by_user_id",
        "triage_vitals_records",
        ["recorded_by_user_id"],
    )

    op.create_table(
        "triage_overrides",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("triage_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("overridden_by_user_id", sa.String(length=128), nullable=False),
        sa.Column("previous_urgency", sa.String(length=32), nullable=True),
        sa.Column("new_urgency", sa.String(length=32), nullable=False),
        sa.Column("previous_department_code", sa.String(length=32), nullable=True),
        sa.Column("new_department_code", sa.String(length=32), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_triage_overrides_session_id", "triage_overrides", ["session_id"])
    op.create_index(
        "ix_triage_overrides_overridden_by_user_id",
        "triage_overrides",
        ["overridden_by_user_id"],
    )

    # --- Clinical tables ---

    op.create_table(
        "icd10_codes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("chapter", sa.String(length=128), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_icd10_codes_code", "icd10_codes", ["code"], unique=True)
    op.create_index("ix_icd10_codes_title", "icd10_codes", ["title"])
    op.create_index("ix_icd10_codes_chapter", "icd10_codes", ["chapter"])

    op.create_table(
        "clinical_visits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.String(length=128), nullable=False),
        sa.Column("triage_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("appointment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("department_code", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="open"),
        sa.Column("chief_complaint", sa.Text(), nullable=True),
        sa.Column("subjective_note", sa.Text(), nullable=True),
        sa.Column("objective_note", sa.Text(), nullable=True),
        sa.Column("assessment_note", sa.Text(), nullable=True),
        sa.Column("plan_note", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_clinical_visits_patient_id", "clinical_visits", ["patient_id"])
    op.create_index("ix_clinical_visits_doctor_user_id", "clinical_visits", ["doctor_user_id"])
    op.create_index(
        "ix_clinical_visits_triage_session_id", "clinical_visits", ["triage_session_id"]
    )
    op.create_index("ix_clinical_visits_appointment_id", "clinical_visits", ["appointment_id"])
    op.create_index("ix_clinical_visits_department_id", "clinical_visits", ["department_id"])
    op.create_index("ix_clinical_visits_status", "clinical_visits", ["status"])

    op.create_table(
        "clinical_diagnoses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "visit_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("clinical_visits.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "icd10_code_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("icd10_codes.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("icd10_code", sa.String(length=16), nullable=False),
        sa.Column("icd10_title", sa.String(length=255), nullable=False),
        sa.Column("diagnosis_type", sa.String(length=32), nullable=False, server_default="primary"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("recorded_by_user_id", sa.String(length=128), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_clinical_diagnoses_visit_id", "clinical_diagnoses", ["visit_id"])
    op.create_index("ix_clinical_diagnoses_icd10_code_id", "clinical_diagnoses", ["icd10_code_id"])
    op.create_index("ix_clinical_diagnoses_icd10_code", "clinical_diagnoses", ["icd10_code"])


def downgrade() -> None:
    op.drop_table("clinical_diagnoses")
    op.drop_table("clinical_visits")
    op.drop_table("icd10_codes")
    op.drop_table("triage_overrides")
    op.drop_table("triage_vitals_records")
    op.drop_table("triage_answers")
    op.drop_table("triage_sessions")
    op.drop_table("red_flag_rules")
    op.drop_table("triage_questions")
