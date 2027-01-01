"""Pharmacy catalog interface (stub for visit prescription creation)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.pharmacy.models import Drug


def get_active_drug(db: Session, drug_id: UUID) -> Drug:
    drug = db.scalar(select(Drug).where(Drug.id == drug_id, Drug.is_active.is_(True)))
    if drug is None:
        raise AppError("NOT_FOUND", "Drug was not found in the active catalog.", 404)
    return drug
