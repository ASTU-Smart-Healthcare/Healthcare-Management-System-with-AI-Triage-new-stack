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
