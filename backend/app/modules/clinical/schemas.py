from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

ICD10_PATTERN = r"^[A-Z][0-9]{2}(\.[A-Z0-9]{1,4})?$"

VisitStatus = Literal["open", "in_progress", "closed", "cancelled"]
DiagnosisType = Literal["primary", "secondary", "differential", "working"]
NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class ICD10CodeCreate(BaseModel):
    code: str = Field(min_length=3, max_length=16, pattern=ICD10_PATTERN)
    title: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    chapter: str | None = Field(default=None, max_length=128)
    is_active: bool = True

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("ICD-10 title must be at least 2 non-whitespace characters.")
        return stripped


class ICD10CodeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    chapter: str | None = Field(default=None, max_length=128)
    is_active: bool | None = None

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("ICD-10 title must be at least 2 non-whitespace characters.")
        return stripped


class ICD10CodeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    title: str
    description: str | None
    chapter: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class DiagnosisCreate(BaseModel):
    icd10_code: str = Field(min_length=3, max_length=16, pattern=ICD10_PATTERN)
    diagnosis_type: DiagnosisType = "primary"
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("icd10_code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class DiagnosisUpdate(BaseModel):
    diagnosis_type: DiagnosisType | None = None
    notes: str | None = Field(default=None, max_length=2000)


class DiagnosisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    visit_id: UUID
    icd10_code_id: UUID
    icd10_code: str
    icd10_title: str
    diagnosis_type: str
    notes: str | None
    recorded_by_user_id: str
    recorded_at: datetime
    created_at: datetime
    updated_at: datetime


class VisitCreate(BaseModel):
    patient_id: UUID
    triage_session_id: UUID | None = None
    appointment_id: UUID | None = None
    department_id: UUID | None = None
    department_code: str | None = Field(
        default=None, min_length=2, max_length=32, pattern=r"^[A-Z0-9_-]+$"
    )
    chief_complaint: str | None = Field(default=None, max_length=2000)
    subjective_note: str | None = Field(default=None, max_length=5000)
    objective_note: str | None = Field(default=None, max_length=5000)
    assessment_note: str | None = Field(default=None, max_length=5000)
    plan_note: str | None = Field(default=None, max_length=5000)


class VisitUpdate(BaseModel):
    chief_complaint: str | None = Field(default=None, max_length=2000)
    subjective_note: str | None = Field(default=None, max_length=5000)
    objective_note: str | None = Field(default=None, max_length=5000)
    assessment_note: str | None = Field(default=None, max_length=5000)
    plan_note: str | None = Field(default=None, max_length=5000)


class VisitStatusUpdate(BaseModel):
    status: VisitStatus


class VisitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    doctor_user_id: str
    triage_session_id: UUID | None
    appointment_id: UUID | None
    department_id: UUID | None
    department_code: str | None
    status: str
    chief_complaint: str | None
    subjective_note: str | None
    objective_note: str | None
    assessment_note: str | None
    plan_note: str | None
    started_at: datetime
    closed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    diagnoses: list[DiagnosisRead] = Field(default_factory=list)


class LabOrderCreate(BaseModel):
    lab_test_id: UUID
    notes: str | None = Field(default=None, max_length=2000)


class LabOrderOut(BaseModel):
    id: UUID
    visit_id: UUID
    patient_id: UUID
    lab_test_id: UUID
    lab_test_name: str
    ordered_by_user_id: str
    ordered_at: datetime
    status: str
    notes: str | None = None


class PrescriptionItemCreate(BaseModel):
    drug_id: UUID
    dose: NonEmptyStr
    frequency: NonEmptyStr
    duration: NonEmptyStr
    quantity: int | None = Field(default=None, ge=1)
    instructions: str | None = Field(default=None, max_length=1000)


class PrescriptionCreate(BaseModel):
    notes: str | None = Field(default=None, max_length=2000)
    items: list[PrescriptionItemCreate] = Field(min_length=1)


class PrescriptionItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    drug_id: UUID | None = None
    drug_name: str
    dose: str
    frequency: str
    duration: str
    quantity: int | None = None
    instructions: str | None = None


class PrescriptionOut(BaseModel):
    id: UUID
    visit_id: UUID
    patient_id: UUID
    prescribed_by_user_id: str
    prescribed_at: datetime
    status: str
    notes: str | None = None
    items: list[PrescriptionItemOut]
