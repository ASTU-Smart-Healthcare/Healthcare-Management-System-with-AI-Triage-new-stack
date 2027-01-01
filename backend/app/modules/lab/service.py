"""Lab module business interface. Other modules call these functions."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import write_audit_log
from app.core.exceptions import AppError
from app.core.security import AuthenticatedUser
from app.modules.lab.models import LabOrder, LabOrderStatus, LabTest


def get_active_test(db: Session, lab_test_id: UUID) -> LabTest:
    test = db.scalar(
        select(LabTest).where(LabTest.id == lab_test_id, LabTest.is_active.is_(True))
    )
    if test is None:
        raise AppError("NOT_FOUND", "Laboratory test was not found in the active catalog.", 404)
    return test


def create_order(
    db: Session,
    *,
    visit_id: UUID,
    patient_id: UUID,
    lab_test_id: UUID,
    actor: AuthenticatedUser,
    notes: str | None = None,
) -> LabOrder:
    test = get_active_test(db, lab_test_id)
    order = LabOrder(
        visit_id=visit_id,
        patient_id=patient_id,
        lab_test_id=test.id,
        ordered_by_user_id=actor.user_id,
        status=LabOrderStatus.ORDERED.value,
        notes=notes,
    )
    db.add(order)
    db.flush()
    db.refresh(order)
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=(",".join(actor.roles) or "unknown")[:64],
        action="CREATE",
        resource_type="lab_order",
        resource_id=str(order.id),
        after_json={
            "visit_id": str(visit_id),
            "patient_id": str(patient_id),
            "lab_test_id": str(test.id),
            "status": order.status,
        },
    )
    return order


def list_orders_for_visit(db: Session, visit_id: UUID) -> list[LabOrder]:
    query = (
        select(LabOrder)
        .options(joinedload(LabOrder.lab_test))
        .where(LabOrder.visit_id == visit_id, LabOrder.deleted_at.is_(None))
        .order_by(LabOrder.ordered_at.asc())
    )
    return list(db.scalars(query).unique())
