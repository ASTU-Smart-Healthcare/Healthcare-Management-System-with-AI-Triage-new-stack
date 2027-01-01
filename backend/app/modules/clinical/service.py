"""Clinical business interface. Other modules call these functions."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload, with_loader_criteria

from app.core.audit import write_audit_log
from app.core.exceptions import AppError
from app.core.security import AuthenticatedUser
from app.core.transition_engine import TransitionEngine, TransitionRule
from app.modules.clinical.models import (
    Diagnosis,
    ICD10Code,
    Prescription,
    PrescriptionItem,
    PrescriptionStatus,
    Visit,
)
from app.modules.clinical.schemas import (
    DiagnosisCreate,
    DiagnosisUpdate,
    ICD10CodeCreate,
    ICD10CodeUpdate,
    LabOrderCreate,
    LabOrderOut,
    PrescriptionCreate,
    PrescriptionItemOut,
    PrescriptionOut,
    VisitCreate,
    VisitUpdate,
)
from app.modules.lab import service as lab_service
from app.modules.lab.models import LabOrder
from app.modules.pharmacy import service as pharmacy_service
from app.modules.triage import service as triage_service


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
            selectinload(Visit.diagnoses).joinedload(Diagnosis.catalog_entry),
            selectinload(Visit.prescriptions).selectinload(Prescription.items),
        )
        .where(*conditions)
        .order_by(Visit.started_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return total, list(db.scalars(query).unique())


def get_patient_visit(db: Session, patient_id: UUID, visit_id: UUID) -> Visit:
    """Return a single visit only if it exists, is not deleted, and belongs to `patient_id`."""
    query = (
        select(Visit)
        .options(
            selectinload(Visit.diagnoses).joinedload(Diagnosis.catalog_entry),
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


VISIT_TRANSITION_ENGINE = TransitionEngine(
    resource_type="clinical_visit",
    rules=[
        TransitionRule("open", "in_progress", "clinical:write"),
        TransitionRule("open", "closed", "clinical:write"),
        TransitionRule("in_progress", "closed", "clinical:write"),
        TransitionRule("open", "cancelled", "clinical:write"),
        TransitionRule("in_progress", "cancelled", "clinical:write"),
    ],
)


def _actor_role(actor: AuthenticatedUser) -> str:
    return ",".join(actor.roles) or "unknown"


def _ensure_visit_editable(visit: Visit) -> None:
    if visit.status in ("closed", "cancelled"):
        raise AppError(
            code="VISIT_CLOSED",
            message=f"Cannot modify visit when status is '{visit.status}'.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


def _active_diagnoses(visit: Visit) -> list[Diagnosis]:
    return [d for d in (visit.diagnoses or []) if getattr(d, "deleted_at", None) is None]


# --- ICD-10 catalog ---


def search_icd10_codes(
    db: Session,
    *,
    query: str | None = None,
    chapter: str | None = None,
    include_inactive: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> list[ICD10Code]:
    stmt = select(ICD10Code).where(ICD10Code.deleted_at.is_(None))
    if not include_inactive:
        stmt = stmt.where(ICD10Code.is_active.is_(True))
    if chapter:
        stmt = stmt.where(ICD10Code.chapter == chapter)
    if query and query.strip():
        needle = query.strip()
        stmt = stmt.where(
            or_(
                ICD10Code.code.ilike(f"{needle}%"),
                ICD10Code.title.ilike(f"%{needle}%"),
                ICD10Code.description.ilike(f"%{needle}%"),
            )
        )
    stmt = stmt.order_by(ICD10Code.code.asc()).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


def get_icd10_by_code(db: Session, code: str) -> ICD10Code:
    normalized = code.strip().upper()
    entry = db.scalar(
        select(ICD10Code).where(
            ICD10Code.code == normalized,
            ICD10Code.deleted_at.is_(None),
        )
    )
    if entry is None:
        raise AppError(
            code="ICD10_NOT_FOUND",
            message=f"ICD-10 code '{normalized}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return entry


def get_icd10_by_id(db: Session, icd10_id: UUID) -> ICD10Code:
    entry = db.scalar(
        select(ICD10Code).where(
            ICD10Code.id == icd10_id,
            ICD10Code.deleted_at.is_(None),
        )
    )
    if entry is None:
        raise AppError(
            code="ICD10_NOT_FOUND",
            message="ICD-10 code not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return entry


def create_icd10_code(
    db: Session,
    payload: ICD10CodeCreate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> ICD10Code:
    existing = db.scalar(select(ICD10Code).where(ICD10Code.code == payload.code))
    if existing is not None:
        raise AppError(
            code="ICD10_CODE_EXISTS",
            message=f"ICD-10 code '{payload.code}' already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )
    entry = ICD10Code(
        code=payload.code,
        title=payload.title,
        description=payload.description,
        chapter=payload.chapter,
        is_active=payload.is_active,
    )
    db.add(entry)
    db.flush()
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="CREATE",
        resource_type="icd10_code",
        resource_id=str(entry.id),
        after_json={"code": entry.code, "title": entry.title},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(entry)
    return entry


def update_icd10_code(
    db: Session,
    icd10_id: UUID,
    payload: ICD10CodeUpdate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> ICD10Code:
    entry = get_icd10_by_id(db, icd10_id)
    before = {"title": entry.title, "is_active": entry.is_active, "chapter": entry.chapter}
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field in ("title", "is_active") and value is None:
            raise AppError(
                code="INVALID_ICD10_UPDATE",
                message=f"Field '{field}' cannot be null.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        setattr(entry, field, value)
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="UPDATE",
        resource_type="icd10_code",
        resource_id=str(entry.id),
        before_json=before,
        after_json={"title": entry.title, "is_active": entry.is_active, "chapter": entry.chapter},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(entry)
    return entry


# --- Doctor visits ---


def create_visit(
    db: Session,
    payload: VisitCreate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> Visit:
    # Read-only cross-module check via triage service interface (never writes to triage tables).
    if payload.triage_session_id is not None:
        triage_service.get_session(db, payload.triage_session_id)

    visit = Visit(
        patient_id=payload.patient_id,
        doctor_user_id=actor.user_id,
        triage_session_id=payload.triage_session_id,
        appointment_id=payload.appointment_id,
        department_id=payload.department_id,
        department_code=payload.department_code,
        status="open",
        chief_complaint=payload.chief_complaint,
        subjective_note=payload.subjective_note,
        objective_note=payload.objective_note,
        assessment_note=payload.assessment_note,
        plan_note=payload.plan_note,
        started_at=datetime.now(UTC),
    )
    db.add(visit)
    db.flush()
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="CREATE",
        resource_type="clinical_visit",
        resource_id=str(visit.id),
        after_json={
            "patient_id": str(visit.patient_id),
            "triage_session_id": str(visit.triage_session_id) if visit.triage_session_id else None,
            "status": visit.status,
        },
        ip_address=ip_address,
    )
    db.commit()
    return get_visit(db, visit.id)


def list_visits(
    db: Session,
    *,
    patient_id: UUID | None = None,
    doctor_user_id: str | None = None,
    status_filter: str | None = None,
    triage_session_id: UUID | None = None,
) -> list[Visit]:
    stmt = (
        select(Visit)
        .options(
            selectinload(Visit.diagnoses),
            with_loader_criteria(Diagnosis, Diagnosis.deleted_at.is_(None)),
        )
        .where(Visit.deleted_at.is_(None))
    )
    if patient_id is not None:
        stmt = stmt.where(Visit.patient_id == patient_id)
    if doctor_user_id is not None:
        stmt = stmt.where(Visit.doctor_user_id == doctor_user_id)
    if status_filter is not None:
        stmt = stmt.where(Visit.status == status_filter)
    if triage_session_id is not None:
        stmt = stmt.where(Visit.triage_session_id == triage_session_id)
    stmt = stmt.order_by(Visit.started_at.desc())
    return list(db.scalars(stmt).all())


def get_visit(db: Session, visit_id: UUID) -> Visit:
    visit = db.scalar(
        select(Visit)
        .options(
            selectinload(Visit.diagnoses),
            with_loader_criteria(Diagnosis, Diagnosis.deleted_at.is_(None)),
        )
        .where(Visit.id == visit_id, Visit.deleted_at.is_(None))
    )
    if visit is None:
        raise AppError(
            code="VISIT_NOT_FOUND",
            message="Clinical visit not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return visit


def update_visit(
    db: Session,
    visit_id: UUID,
    payload: VisitUpdate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> Visit:
    visit = get_visit(db, visit_id)
    _ensure_visit_editable(visit)
    updates = payload.model_dump(exclude_unset=True)
    before = {field: getattr(visit, field) for field in updates}
    for field, value in updates.items():
        setattr(visit, field, value)
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="UPDATE",
        resource_type="clinical_visit",
        resource_id=str(visit.id),
        before_json=before,
        after_json=updates,
        ip_address=ip_address,
    )
    db.commit()
    return get_visit(db, visit.id)


def transition_visit_status(
    db: Session,
    visit_id: UUID,
    target_status: str,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> Visit:
    visit = get_visit(db, visit_id)
    VISIT_TRANSITION_ENGINE.apply(
        db,
        entity=visit,
        entity_id=str(visit.id),
        target_status=target_status,
        actor=actor,
        ip_address=ip_address,
    )
    if target_status == "closed":
        visit.closed_at = datetime.now(UTC)
    db.commit()
    return get_visit(db, visit.id)


# --- Diagnoses linked to a visit ---


def add_diagnosis(
    db: Session,
    visit_id: UUID,
    payload: DiagnosisCreate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> Diagnosis:
    visit = get_visit(db, visit_id)
    _ensure_visit_editable(visit)

    icd_entry = get_icd10_by_code(db, payload.icd10_code)
    if not icd_entry.is_active:
        raise AppError(
            code="ICD10_INACTIVE",
            message=f"ICD-10 code '{icd_entry.code}' is inactive and cannot be selected.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    active = _active_diagnoses(visit)
    if any(d.icd10_code_id == icd_entry.id for d in active):
        raise AppError(
            code="DUPLICATE_DIAGNOSIS",
            message=f"Diagnosis '{icd_entry.code}' is already recorded on this visit.",
            status_code=status.HTTP_409_CONFLICT,
        )
    if payload.diagnosis_type == "primary" and any(d.diagnosis_type == "primary" for d in active):
        raise AppError(
            code="PRIMARY_DIAGNOSIS_EXISTS",
            message="Visit already has an active primary diagnosis.",
            status_code=status.HTTP_409_CONFLICT,
        )

    diagnosis = Diagnosis(
        visit_id=visit.id,
        icd10_code_id=icd_entry.id,
        icd10_code=icd_entry.code,
        icd10_title=icd_entry.title,
        diagnosis_type=payload.diagnosis_type,
        notes=payload.notes,
        recorded_by_user_id=actor.user_id,
        recorded_at=datetime.now(UTC),
    )
    db.add(diagnosis)
    db.flush()
    visit.diagnoses.append(diagnosis)
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="DIAGNOSIS_RECORDED",
        resource_type="clinical_visit",
        resource_id=str(visit.id),
        after_json={
            "diagnosis_id": str(diagnosis.id),
            "icd10_code": diagnosis.icd10_code,
            "icd10_title": diagnosis.icd10_title,
            "diagnosis_type": diagnosis.diagnosis_type,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(diagnosis)
    return diagnosis


def list_diagnoses(db: Session, visit_id: UUID) -> list[Diagnosis]:
    get_visit(db, visit_id)
    stmt = (
        select(Diagnosis)
        .where(Diagnosis.visit_id == visit_id, Diagnosis.deleted_at.is_(None))
        .order_by(Diagnosis.recorded_at.asc())
    )
    return list(db.scalars(stmt).all())


def update_diagnosis(
    db: Session,
    visit_id: UUID,
    diagnosis_id: UUID,
    payload: DiagnosisUpdate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> Diagnosis:
    visit = get_visit(db, visit_id)
    _ensure_visit_editable(visit)

    diagnosis = next(
        (d for d in _active_diagnoses(visit) if d.id == diagnosis_id),
        None,
    )
    if diagnosis is None:
        raise AppError(
            code="DIAGNOSIS_NOT_FOUND",
            message="Diagnosis not found on this visit.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if (
        payload.diagnosis_type == "primary"
        and diagnosis.diagnosis_type != "primary"
        and any(
            d.diagnosis_type == "primary" and d.id != diagnosis.id
            for d in _active_diagnoses(visit)
        )
    ):
        raise AppError(
            code="PRIMARY_DIAGNOSIS_EXISTS",
            message="Visit already has an active primary diagnosis.",
            status_code=status.HTTP_409_CONFLICT,
        )

    before = {"diagnosis_type": diagnosis.diagnosis_type, "notes": diagnosis.notes}
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field == "diagnosis_type" and value is None:
            raise AppError(
                code="INVALID_DIAGNOSIS_UPDATE",
                message="Field 'diagnosis_type' cannot be null.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        setattr(diagnosis, field, value)

    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="DIAGNOSIS_UPDATED",
        resource_type="clinical_visit",
        resource_id=str(visit.id),
        before_json=before,
        after_json={
            "diagnosis_id": str(diagnosis.id),
            "icd10_code": diagnosis.icd10_code,
            "diagnosis_type": diagnosis.diagnosis_type,
            "notes": diagnosis.notes,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(diagnosis)
    return diagnosis


def delete_diagnosis(
    db: Session,
    visit_id: UUID,
    diagnosis_id: UUID,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> None:
    visit = get_visit(db, visit_id)
    _ensure_visit_editable(visit)

    diagnosis = next(
        (d for d in _active_diagnoses(visit) if d.id == diagnosis_id),
        None,
    )
    if diagnosis is None:
        raise AppError(
            code="DIAGNOSIS_NOT_FOUND",
            message="Diagnosis not found on this visit.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    diagnosis.deleted_at = datetime.now(UTC)
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=_actor_role(actor),
        action="DIAGNOSIS_REMOVED",
        resource_type="clinical_visit",
        resource_id=str(visit.id),
        before_json={
            "diagnosis_id": str(diagnosis.id),
            "icd10_code": diagnosis.icd10_code,
            "diagnosis_type": diagnosis.diagnosis_type,
        },
        ip_address=ip_address,
    )
    db.commit()


# --- Lab orders and prescriptions on a doctor visit ---


def _get_visit_or_404(db: Session, visit_id: UUID) -> Visit:
    visit = db.scalar(select(Visit).where(Visit.id == visit_id, Visit.deleted_at.is_(None)))
    if visit is None:
        raise AppError("NOT_FOUND", "Visit was not found.", 404)
    return visit


def _get_open_visit_or_error(db: Session, visit_id: UUID) -> Visit:
    visit = _get_visit_or_404(db, visit_id)
    _ensure_visit_editable(visit)
    return visit


def _to_lab_order_out(order: LabOrder) -> LabOrderOut:
    return LabOrderOut(
        id=order.id,
        visit_id=order.visit_id,
        patient_id=order.patient_id,
        lab_test_id=order.lab_test_id,
        lab_test_name=order.lab_test.name,
        ordered_by_user_id=order.ordered_by_user_id,
        ordered_at=order.ordered_at,
        status=order.status,
        notes=order.notes,
    )


def _to_prescription_out(rx: Prescription) -> PrescriptionOut:
    return PrescriptionOut(
        id=rx.id,
        visit_id=rx.visit_id,
        patient_id=rx.patient_id,
        prescribed_by_user_id=rx.prescribed_by_user_id,
        prescribed_at=rx.created_at,
        status=rx.status,
        notes=rx.notes,
        items=[PrescriptionItemOut.model_validate(item) for item in rx.items],
    )


def create_visit_lab_order(
    db: Session,
    visit_id: UUID,
    data: LabOrderCreate,
    actor: AuthenticatedUser,
) -> LabOrderOut:
    visit = _get_open_visit_or_error(db, visit_id)
    order = lab_service.create_order(
        db,
        visit_id=visit.id,
        patient_id=visit.patient_id,
        lab_test_id=data.lab_test_id,
        actor=actor,
        notes=data.notes,
    )
    return _to_lab_order_out(order)


def list_visit_lab_orders(db: Session, visit_id: UUID) -> list[LabOrderOut]:
    _get_visit_or_404(db, visit_id)
    orders = lab_service.list_orders_for_visit(db, visit_id)
    return [_to_lab_order_out(order) for order in orders]


def create_visit_prescription(
    db: Session,
    visit_id: UUID,
    data: PrescriptionCreate,
    actor: AuthenticatedUser,
) -> PrescriptionOut:
    visit = _get_open_visit_or_error(db, visit_id)
    resolved_items: list[PrescriptionItem] = []
    for item in data.items:
        drug = pharmacy_service.get_active_drug(db, item.drug_id)
        resolved_items.append(
            PrescriptionItem(
                drug_id=drug.id,
                drug_name=drug.name,
                dose=item.dose,
                frequency=item.frequency,
                duration=item.duration,
                quantity=item.quantity,
                instructions=item.instructions,
            )
        )

    rx = Prescription(
        visit_id=visit.id,
        patient_id=visit.patient_id,
        prescribed_by_user_id=actor.user_id,
        status=PrescriptionStatus.ISSUED.value,
        notes=data.notes,
        items=resolved_items,
    )
    db.add(rx)
    db.flush()
    db.refresh(rx)
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=(",".join(actor.roles) or "unknown")[:64],
        action="CREATE",
        resource_type="prescription",
        resource_id=str(rx.id),
        after_json={
            "visit_id": str(visit.id),
            "patient_id": str(visit.patient_id),
            "item_count": len(resolved_items),
            "status": rx.status,
        },
    )
    return _to_prescription_out(rx)


def list_visit_prescriptions(db: Session, visit_id: UUID) -> list[PrescriptionOut]:
    _get_visit_or_404(db, visit_id)
    query = (
        select(Prescription)
        .options(selectinload(Prescription.items))
        .where(Prescription.visit_id == visit_id, Prescription.deleted_at.is_(None))
        .order_by(Prescription.created_at.asc())
    )
    return [_to_prescription_out(rx) for rx in db.scalars(query).unique()]
