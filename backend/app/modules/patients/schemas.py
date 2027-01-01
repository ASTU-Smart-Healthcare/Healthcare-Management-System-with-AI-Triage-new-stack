from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9]{9,15}$")]


def _check_birth_date(value: date | None) -> date | None:
    if value and not date(1900, 1, 1) <= value <= date.today():
        raise ValueError("Date of birth must be between 1900 and today.")
    return value


class PatientCreate(BaseModel):
    first_name: Name
    father_name: Name
    grandfather_name: Name | None = None
    date_of_birth: date
    sex: Literal["male", "female"]
    phone: Phone
    address: str | None = Field(default=None, max_length=200)
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_phone: Phone | None = None
    allergies: str | None = Field(default=None, max_length=2000)
    chronic_conditions: str | None = Field(default=None, max_length=2000)

    _dob = field_validator("date_of_birth")(_check_birth_date)


class PatientUpdate(BaseModel):
    first_name: Name | None = None
    father_name: Name | None = None
    grandfather_name: Name | None = None
    date_of_birth: date | None = None
    sex: Literal["male", "female"] | None = None
    phone: Phone | None = None
    address: str | None = Field(default=None, max_length=200)
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_phone: Phone | None = None
    allergies: str | None = Field(default=None, max_length=2000)
    chronic_conditions: str | None = Field(default=None, max_length=2000)

    _dob = field_validator("date_of_birth")(_check_birth_date)

    @field_validator("first_name", "father_name", "date_of_birth", "sex", "phone")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be empty.")
        return value


class PatientOut(PatientCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    mrn: str


class PatientSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    mrn: str
    first_name: str
    father_name: str
    date_of_birth: date
    sex: str
    phone: str


class PatientPage(BaseModel):
    total: int
    items: list[PatientSummary]


class PortalDepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    name: str


class PortalDoctorOut(BaseModel):
    user_id: str
    name: str | None = None


class PatientAppointmentOut(BaseModel):
    id: UUID
    scheduled_at: datetime
    slot_minutes: int
    status: str
    source: str
    doctor: PortalDoctorOut
    department: PortalDepartmentOut


class PatientAppointmentPage(BaseModel):
    total: int
    items: list[PatientAppointmentOut]


class PortalDiagnosisOut(BaseModel):
    id: UUID
    icd10_code: str
    description: str
    is_primary: bool
    notes: str | None = None


class PortalPrescriptionItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    drug_name: str
    dose: str
    frequency: str
    duration: str
    instructions: str | None = None


class PortalPrescriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    status: str
    notes: str | None = None
    created_at: datetime
    items: list[PortalPrescriptionItemOut]


class PatientVisitOut(BaseModel):
    id: UUID
    visit_date: datetime
    status: str
    doctor: PortalDoctorOut
    department: PortalDepartmentOut | None = None
    chief_complaint: str | None = None
    clinical_notes: str | None = None
    diagnoses: list[PortalDiagnosisOut]
    prescriptions: list[PortalPrescriptionOut]


class PatientVisitPage(BaseModel):
    total: int
    items: list[PatientVisitOut]
