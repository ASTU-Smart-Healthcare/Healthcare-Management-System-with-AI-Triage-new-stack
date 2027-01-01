"""Clinical business interface. Other modules call these functions."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.audit import write_audit_log
from app.core.exceptions import AppError
from app.core.security import AuthenticatedUser
from app.modules.clinical.models import (
    Prescription,
    PrescriptionItem,
    PrescriptionStatus,
    Visit,
    VisitDiagnosis,
    VisitStatus,
)
from app.modules.clinical.schemas import (
    LabOrderCreate,
    LabOrderOut,
    PrescriptionCreate,
    PrescriptionItemOut,
    PrescriptionOut,
)
from app.modules.lab import service as lab_service
from app.modules.lab.models import LabOrder
from app.modules.pharmacy import service as pharmacy_service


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


def _get_visit_or_404(db: Session, visit_id: UUID) -> Visit:
    visit = db.scalar(select(Visit).where(Visit.id == visit_id, Visit.deleted_at.is_(None)))
    if visit is None:
        raise AppError("NOT_FOUND", "Visit was not found.", 404)
    return visit


def _get_open_visit_or_error(db: Session, visit_id: UUID) -> Visit:
    visit = _get_visit_or_404(db, visit_id)
    if visit.status == VisitStatus.CLOSED.value:
        raise AppError("VISIT_CLOSED", "Cannot add orders to a closed visit.", 400)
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
