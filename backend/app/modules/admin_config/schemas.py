from datetime import date, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RoleCreate(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")
    description: str = Field(default="", max_length=200)
    permissions: list[str] = []


class RoleUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=200)
    permissions: list[str] | None = None


class RoleOut(BaseModel):
    id: UUID
    name: str
    description: str
    is_system: bool
    permissions: list[str]


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    key: str
    description: str


class UserRoleCreate(BaseModel):
    role_id: UUID
    department_id: UUID | None = None


class UserRoleOut(BaseModel):
    role_id: UUID
    role: str
    department_id: UUID | None


class DepartmentCreate(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9_]{2,16}$")
    name: str = Field(min_length=2, max_length=100)


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    name: str
    is_active: bool


class ScheduleIn(BaseModel):
    doctor_user_id: str = Field(min_length=1, max_length=128)
    department_id: UUID
    weekday: int = Field(ge=0, le=6, description="0 = Monday")
    start_time: time
    end_time: time
    slot_minutes: int = Field(default=30, ge=5, le=240)

    @model_validator(mode="after")
    def check_times(self):
        if self.start_time.tzinfo or self.end_time.tzinfo:
            raise ValueError("Use clinic local time without a timezone.")
        minutes = lambda t: t.hour * 60 + t.minute  # noqa: E731
        if minutes(self.end_time) - minutes(self.start_time) < self.slot_minutes:
            raise ValueError("The working period must fit at least one slot.")
        return self


class ScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    doctor_user_id: str
    department_id: UUID
    weekday: int
    start_time: time
    end_time: time
    slot_minutes: int


class HolidayIn(BaseModel):
    day: date
    name: str = Field(min_length=2, max_length=100)
    doctor_user_id: str | None = Field(default=None, max_length=128)


class HolidayOut(HolidayIn):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LocalizedText(BaseModel):
    """Multilingual text with English required and Amharic/Afan Oromo optional."""

    en: str = Field(min_length=1, max_length=255)
    am: str | None = Field(default=None, max_length=255)
    om: str | None = Field(default=None, max_length=255)


class DepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32, pattern=r"^[A-Z0-9_-]+$")
    name_i18n: LocalizedText
    description_i18n: LocalizedText | None = None
    is_active: bool = True


class DepartmentUpdate(BaseModel):
    name_i18n: LocalizedText | None = None
    description_i18n: LocalizedText | None = None
    is_active: bool | None = None


class DepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name_i18n: dict[str, str | None]
    description_i18n: dict[str, str | None] | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
