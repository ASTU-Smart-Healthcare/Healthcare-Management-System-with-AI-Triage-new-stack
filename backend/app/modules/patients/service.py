"""Business rules. Other modules call these functions, never the table."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.audit import write_audit_log
from app.core.exceptions import AppError
from app.core.security import AuthenticatedUser
from app.modules.patients.models import Patient, mrn_sequence
from app.modules.patients.schemas import PatientCreate, PatientUpdate


def _audit(db: Session, actor: AuthenticatedUser, action: str, patient: Patient, fields=None):
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=(",".join(actor.roles) or "unknown")[:64],
        action=action,
        resource_type="patient",
        resource_id=str(patient.id),
        # Field names only, so the log does not copy medical details.
        after_json={"fields": sorted(fields)} if fields else None,
    )


def next_mrn(db: Session) -> str:
    return f"MRN-{db.scalar(mrn_sequence.next_value()):06d}"


def register(
    db: Session, data: PatientCreate, actor: AuthenticatedUser, user_id: str | None = None
) -> Patient:
    if user_id and db.scalar(select(Patient).where(Patient.user_id == user_id)):
        raise AppError("CONFLICT", "You already have a patient record.", 409)
    # Same person registered twice: same phone, first name and date of birth.
    if db.scalar(
        select(Patient).where(
            Patient.phone == data.phone,
            func.lower(Patient.first_name) == data.first_name.lower(),
            Patient.date_of_birth == data.date_of_birth,
            Patient.deleted_at.is_(None),
        )
    ):
        raise AppError("DUPLICATE_PATIENT", "This patient seems to be registered already.", 409)
    patient = Patient(**data.model_dump(), mrn=next_mrn(db), user_id=user_id)
    db.add(patient)
    db.flush()
    _audit(db, actor, "CREATE", patient)
    return patient


def get(db: Session, patient_id: UUID) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None or patient.is_deleted:
        raise AppError("NOT_FOUND", "Patient was not found.", 404)
    return patient


def read(db: Session, patient_id: UUID, actor: AuthenticatedUser) -> Patient:
    patient = get(db, patient_id)
    _audit(db, actor, "READ", patient)
    return patient


def read_own(db: Session, actor: AuthenticatedUser) -> Patient:
    patient = db.scalar(
        select(Patient).where(Patient.user_id == actor.user_id, Patient.deleted_at.is_(None))
    )
    if patient is None:
        raise AppError("NOT_FOUND", "You have no patient record yet.", 404)
    _audit(db, actor, "READ", patient)
    return patient


def update(db: Session, patient_id: UUID, data: PatientUpdate, actor) -> Patient:
    patient = get(db, patient_id)
    changes = data.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(patient, key, value)
    db.flush()
    _audit(db, actor, "UPDATE", patient, changes.keys())
    return patient


def search(db: Session, q: str | None, limit: int, offset: int) -> tuple[int, list[Patient]]:
    conditions = [Patient.deleted_at.is_(None)]
    if q:
        full_name = func.concat_ws(
            " ", Patient.first_name, Patient.father_name, Patient.grandfather_name
        )
        conditions.append(
            or_(
                full_name.icontains(q, autoescape=True),
                Patient.phone.contains(q, autoescape=True),
                Patient.mrn.icontains(q, autoescape=True),
            )
        )
    total = db.scalar(select(func.count()).select_from(Patient).where(*conditions))
    query = select(Patient).where(*conditions).order_by(Patient.mrn).limit(limit).offset(offset)
    return total, list(db.scalars(query))
