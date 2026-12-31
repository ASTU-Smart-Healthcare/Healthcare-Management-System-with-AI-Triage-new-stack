from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.triage.red_flags import validate_condition_tree

QuestionType = Literal["boolean", "single_choice", "multi_choice", "number", "text"]
RuleSeverity = Literal["urgent", "emergency"]
UrgencyLevel = Literal["low", "moderate", "urgent", "emergency"]
TriageStatus = Literal["in_progress", "triaged", "emergency_escalated", "completed", "cancelled"]


class LocalizedText(BaseModel):
    """Multilingual text with English required and Amharic/Afan Oromo optional."""

    en: str = Field(min_length=1, max_length=500)
    am: str | None = Field(default=None, max_length=500)
    om: str | None = Field(default=None, max_length=500)


class QuestionOption(BaseModel):
    value: str = Field(min_length=1, max_length=64)
    label_i18n: LocalizedText


class TriageQuestionCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z0-9_]+$")
    prompt_i18n: LocalizedText
    question_type: QuestionType
    options_i18n: list[QuestionOption] | None = None
    category: str = Field(default="general", min_length=1, max_length=64)
    display_order: int = Field(default=0, ge=0)
    is_required: bool = False
    is_active: bool = True
    min_value: float | None = None
    max_value: float | None = None

    @model_validator(mode="after")
    def _validate_options_and_bounds(self) -> "TriageQuestionCreate":
        if self.question_type in ("single_choice", "multi_choice"):
            if not self.options_i18n:
                raise ValueError("Choice questions must define at least one option.")
            values = [opt.value for opt in self.options_i18n]
            if len(values) != len(set(values)):
                raise ValueError("Option values must be unique.")
        elif self.options_i18n:
            raise ValueError("options_i18n is only allowed for choice questions.")

        if (
            self.min_value is not None
            and self.max_value is not None
            and self.min_value > self.max_value
        ):
            raise ValueError("min_value cannot exceed max_value.")
        if self.question_type != "number" and (
            self.min_value is not None or self.max_value is not None
        ):
            raise ValueError("min_value/max_value are only valid for number questions.")
        return self


class TriageQuestionUpdate(BaseModel):
    prompt_i18n: LocalizedText | None = None
    options_i18n: list[QuestionOption] | None = None
    category: str | None = Field(default=None, min_length=1, max_length=64)
    display_order: int | None = Field(default=None, ge=0)
    is_required: bool | None = None
    is_active: bool | None = None
    min_value: float | None = None
    max_value: float | None = None


class TriageQuestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    prompt_i18n: dict[str, Any]
    question_type: str
    options_i18n: list[dict[str, Any]] | None
    category: str
    display_order: int
    is_required: bool
    is_active: bool
    min_value: float | None
    max_value: float | None
    created_at: datetime
    updated_at: datetime


class RedFlagRuleCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z0-9_]+$")
    name_i18n: LocalizedText
    description_i18n: LocalizedText | None = None
    condition_json: dict[str, Any]
    severity: RuleSeverity = "emergency"
    target_urgency: UrgencyLevel = "emergency"
    recommended_department_code: str | None = Field(
        default=None, min_length=2, max_length=32, pattern=r"^[A-Z0-9_-]+$"
    )
    priority: int = Field(default=100, ge=0, le=10000)
    is_active: bool = True

    @field_validator("condition_json")
    @classmethod
    def _validate_condition(cls, value: dict[str, Any]) -> dict[str, Any]:
        validate_condition_tree(value)
        return value


class RedFlagRuleUpdate(BaseModel):
    name_i18n: LocalizedText | None = None
    description_i18n: LocalizedText | None = None
    condition_json: dict[str, Any] | None = None
    severity: RuleSeverity | None = None
    target_urgency: UrgencyLevel | None = None
    recommended_department_code: str | None = Field(
        default=None, min_length=2, max_length=32, pattern=r"^[A-Z0-9_-]+$"
    )
    priority: int | None = Field(default=None, ge=0, le=10000)
    is_active: bool | None = None

    @field_validator("condition_json")
    @classmethod
    def _validate_condition(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is not None:
            validate_condition_tree(value)
        return value


class RedFlagRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name_i18n: dict[str, Any]
    description_i18n: dict[str, Any] | None
    condition_json: dict[str, Any]
    severity: str
    target_urgency: str
    recommended_department_code: str | None
    priority: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TriageSessionCreate(BaseModel):
    patient_id: UUID
    appointment_id: UUID | None = None
    chief_complaint: str | None = Field(default=None, max_length=1000)


class TriageAnswerItem(BaseModel):
    question_code: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z0-9_]+$")
    value: Any


class TriageAnswersSubmit(BaseModel):
    answers: list[TriageAnswerItem] = Field(min_length=1, max_length=100)


class TriageAnswerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    question_id: UUID
    question_code: str
    answer_json: dict[str, Any]
    answered_by_user_id: str
    created_at: datetime
    updated_at: datetime


class AISuggestionInput(BaseModel):
    """Optional advisory AI triage output. Can never downgrade an emergency classification."""

    urgency_level: UrgencyLevel | None = None
    recommended_department_code: str | None = Field(default=None, max_length=32)
    summary: str | None = Field(default=None, max_length=2000)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class TriageEvaluateRequest(BaseModel):
    ai_suggestion: AISuggestionInput | None = None


class VitalsRecordCreate(BaseModel):
    """Validated physiological vitals input recorded during triage."""

    temperature_c: float = Field(ge=25.0, le=45.0)
    heart_rate_bpm: int = Field(ge=20, le=300)
    respiratory_rate: int = Field(ge=4, le=80)
    systolic_bp: int = Field(ge=40, le=300)
    diastolic_bp: int = Field(ge=20, le=200)
    spo2_pct: float = Field(ge=0.0, le=100.0)
    pain_score: int | None = Field(default=None, ge=0, le=10)
    gcs_score: int | None = Field(default=None, ge=3, le=15)
    blood_glucose_mg_dl: float | None = Field(default=None, ge=10.0, le=1500.0)
    weight_kg: float | None = Field(default=None, ge=0.3, le=500.0)
    height_cm: float | None = Field(default=None, ge=20.0, le=280.0)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _validate_bp_order(self) -> "VitalsRecordCreate":
        if self.diastolic_bp >= self.systolic_bp:
            raise ValueError("diastolic_bp must be lower than systolic_bp.")
        return self


class VitalsRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    patient_id: UUID
    recorded_by_user_id: str
    temperature_c: float
    heart_rate_bpm: int
    respiratory_rate: int
    systolic_bp: int
    diastolic_bp: int
    spo2_pct: float
    pain_score: int | None
    gcs_score: int | None
    blood_glucose_mg_dl: float | None
    weight_kg: float | None
    height_cm: float | None
    notes: str | None
    recorded_at: datetime
    created_at: datetime
    updated_at: datetime


class TriageOverrideCreate(BaseModel):
    """Clinical override request; emergency classifications cannot be removed."""

    new_urgency: UrgencyLevel
    new_department_code: str | None = Field(
        default=None, min_length=2, max_length=32, pattern=r"^[A-Z0-9_-]+$"
    )
    reason: str = Field(min_length=5, max_length=1000)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 5:
            raise ValueError("Override reason must be at least 5 non-whitespace characters.")
        return stripped


class TriageOverrideRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    overridden_by_user_id: str
    previous_urgency: str | None
    new_urgency: str
    previous_department_code: str | None
    new_department_code: str | None
    reason: str
    created_at: datetime
    updated_at: datetime


class TriageSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    appointment_id: UUID | None
    created_by_user_id: str
    status: str
    urgency_level: str | None
    is_emergency: bool
    emergency_locked_at: datetime | None
    matched_red_flag_codes: list[str]
    recommended_department_code: str | None
    recommended_department_id: UUID | None
    chief_complaint: str | None
    ai_suggestion_json: dict[str, Any] | None
    evaluated_at: datetime | None
    created_at: datetime
    updated_at: datetime
    answers: list[TriageAnswerRead] = Field(default_factory=list)
    vitals_records: list[VitalsRecordRead] = Field(default_factory=list)
    overrides: list[TriageOverrideRead] = Field(default_factory=list)


class TriageEvaluationResponse(BaseModel):
    session: TriageSessionRead
    matched_red_flag_codes: list[str]
    is_emergency: bool
    urgency_level: str | None
    recommended_department_code: str | None
    ai_downgrade_blocked: bool = False
