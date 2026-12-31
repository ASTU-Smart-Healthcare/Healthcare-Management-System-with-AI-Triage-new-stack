"""Clinical business interface. Other modules call these functions."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.exceptions import AppError
from app.modules.clinical.models import Prescription, Visit, VisitDiagnosis


def list_patient_visits(
    db: Session,
    patient_id: UUID,
    *,
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[Visit]]:
    """Return paginated non-deleted visits owned by `patient_id`."""
    conditions = [Visit.patient_id == patient_id, Visit.deleted_at.is_(None)]
    total = db.scalar(select(func.count()).select_from(Visit).where(*conditions)) or 0
    query = (
        select(Visit)
        .options(
            joinedload(Visit.department),
            selectinload(Visit.diagnoses).joinedload(VisitDiagnosis.icd10),
            selectinload(Visit.prescriptions).selectinload(Prescription.items),
        )
        .where(*conditions)
        .order_by(Visit.visit_date.desc())
        .limit(limit)
        .offset(offset)
    )
    return total, list(db.scalars(query).unique())


def get_patient_visit(db: Session, patient_id: UUID, visit_id: UUID) -> Visit:
    """Return a single visit only if it exists, is not deleted, and belongs to `patient_id`."""
    query = (
        select(Visit)
        .options(
            joinedload(Visit.department),
            selectinload(Visit.diagnoses).joinedload(VisitDiagnosis.icd10),
            selectinload(Visit.prescriptions).selectinload(Prescription.items),
        )
        .where(
            Visit.id == visit_id,
            Visit.patient_id == patient_id,
            Visit.deleted_at.is_(None),
        )
    )
    visit = db.scalar(query)
    if visit is None:
        raise AppError("NOT_FOUND", "Visit was not found.", 404)
    return visit
