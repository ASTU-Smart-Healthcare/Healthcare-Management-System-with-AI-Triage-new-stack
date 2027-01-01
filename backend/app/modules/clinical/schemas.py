from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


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
