"""Business rules. Other modules call these functions, never the table."""

from typing import Literal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.audit import write_audit_log
from app.core.exceptions import AppError
from app.core.security import AuthenticatedUser
from app.modules.patients.models import Patient, mrn_sequence
from app.modules.patients.schemas import PatientCreate, PatientUpdate


def _audit(db: Session, actor: AuthenticatedUser, action: str, patient: Patient, fields=None):
from app.modules.clinical import service as clinical_service
from app.modules.clinical.models import Visit
from app.modules.patients.models import Patient, mrn_sequence
from app.modules.patients.schemas import (
    PatientAppointmentOut,
    PatientCreate,
    PatientUpdate,
    PatientVisitOut,
    PortalDepartmentOut,
    PortalDiagnosisOut,
    PortalDoctorOut,
    PortalPrescriptionOut,
)
from app.modules.scheduling_queue import service as scheduling_service


def _audit(
    db: Session,
    actor: AuthenticatedUser,
    action: str,
    resource_id: str,
    *,
    resource_type: str = "patient",
    fields=None,
):
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=(",".join(actor.roles) or "unknown")[:64],
        action=action,
        resource_type="patient",
        resource_id=str(patient.id),
        resource_type=resource_type,
        resource_id=resource_id,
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
    _audit(db, actor, "CREATE", str(patient.id))
    return patient


def get(db: Session, patient_id: UUID) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None or patient.is_deleted:
        raise AppError("NOT_FOUND", "Patient was not found.", 404)
    return patient


def read(db: Session, patient_id: UUID, actor: AuthenticatedUser) -> Patient:
    patient = get(db, patient_id)
    _audit(db, actor, "READ", patient)
def _get_own_patient(db: Session, actor: AuthenticatedUser) -> Patient:
    patient = db.scalar(
        select(Patient).where(Patient.user_id == actor.user_id, Patient.deleted_at.is_(None))
    )
    if patient is None:
        raise AppError("NOT_FOUND", "You have no patient record yet.", 404)
    return patient


def read(db: Session, patient_id: UUID, actor: AuthenticatedUser) -> Patient:
    patient = get(db, patient_id)
    _audit(db, actor, "READ", str(patient.id))
    return patient


def read_own(db: Session, actor: AuthenticatedUser) -> Patient:
    patient = db.scalar(
        select(Patient).where(Patient.user_id == actor.user_id, Patient.deleted_at.is_(None))
    )
    if patient is None:
        raise AppError("NOT_FOUND", "You have no patient record yet.", 404)
    _audit(db, actor, "READ", patient)
    patient = _get_own_patient(db, actor)
    _audit(db, actor, "READ", str(patient.id))
    return patient


def update(db: Session, patient_id: UUID, data: PatientUpdate, actor) -> Patient:
    patient = get(db, patient_id)
    changes = data.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(patient, key, value)
    db.flush()
    _audit(db, actor, "UPDATE", patient, changes.keys())
    _audit(db, actor, "UPDATE", str(patient.id), fields=changes.keys())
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


def _to_visit_out(visit: Visit) -> PatientVisitOut:
    return PatientVisitOut(
        id=visit.id,
        visit_date=visit.visit_date,
        status=visit.status,
        doctor=PortalDoctorOut(user_id=visit.doctor_user_id, name=visit.doctor_name),
        department=PortalDepartmentOut.model_validate(visit.department),
        chief_complaint=visit.chief_complaint,
        clinical_notes=visit.clinical_notes,
        diagnoses=[
            PortalDiagnosisOut(
                id=diag.id,
                icd10_code=diag.icd10_code,
                description=diag.icd10.description,
                is_primary=diag.is_primary,
                notes=diag.notes,
            )
            for diag in visit.diagnoses
        ],
        prescriptions=[PortalPrescriptionOut.model_validate(rx) for rx in visit.prescriptions],
    )


def list_own_appointments(
    db: Session,
    actor: AuthenticatedUser,
    *,
    scope: Literal["all", "upcoming", "previous"] = "all",
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[PatientAppointmentOut]]:
    patient = _get_own_patient(db, actor)
    total, appointments = scheduling_service.list_patient_appointments(
        db,
        patient.id,
        scope=scope,
        limit=limit,
        offset=offset,
    )
    items = [
        PatientAppointmentOut(
            id=appt.id,
            scheduled_at=appt.scheduled_at,
            slot_minutes=appt.slot_minutes,
            status=appt.status,
            source=appt.source,
            doctor=PortalDoctorOut(user_id=appt.doctor_user_id, name=appt.doctor_name),
            department=PortalDepartmentOut.model_validate(appt.department),
        )
        for appt in appointments
    ]
    return total, items


def list_own_visits(
    db: Session,
    actor: AuthenticatedUser,
    *,
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[PatientVisitOut]]:
    patient = _get_own_patient(db, actor)
    total, visits = clinical_service.list_patient_visits(
        db,
        patient.id,
        limit=limit,
        offset=offset,
    )
    return total, [_to_visit_out(visit) for visit in visits]


def read_own_visit(
    db: Session,
    actor: AuthenticatedUser,
    visit_id: UUID,
) -> PatientVisitOut:
    patient = _get_own_patient(db, actor)
    visit = clinical_service.get_patient_visit(db, patient.id, visit_id)
    _audit(db, actor, "READ", str(visit.id), resource_type="visit")
    return _to_visit_out(visit)
