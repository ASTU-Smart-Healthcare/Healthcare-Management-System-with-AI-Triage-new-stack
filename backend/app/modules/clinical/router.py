from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.permissions import require_permission
from app.core.security import AuthenticatedUser
from app.modules.clinical import schemas, service

router = APIRouter(tags=["clinical"])

LabOrderRead = Depends(require_permission("lab_order.read"))
LabOrderWrite = Depends(require_permission("lab_order.write"))
PrescriptionRead = Depends(require_permission("prescription.read"))
PrescriptionWrite = Depends(require_permission("prescription.write"))


@router.post(
    "/visits/{visit_id}/lab-orders",
    response_model=schemas.LabOrderOut,
    status_code=201,
)
def create_lab_order(
    visit_id: UUID,
    data: schemas.LabOrderCreate,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = LabOrderWrite,
):
    """Create a laboratory order during a patient visit."""
    order = service.create_visit_lab_order(db, visit_id, data, actor)
    db.commit()
    return order


@router.get("/visits/{visit_id}/lab-orders", response_model=list[schemas.LabOrderOut])
def list_lab_orders(
    visit_id: UUID,
    db: Session = Depends(get_db),
    _: AuthenticatedUser = LabOrderRead,
):
    """Retrieve laboratory orders associated with a visit."""
    return service.list_visit_lab_orders(db, visit_id)


@router.post(
    "/visits/{visit_id}/prescriptions",
    response_model=schemas.PrescriptionOut,
    status_code=201,
)
def create_prescription(
    visit_id: UUID,
    data: schemas.PrescriptionCreate,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = PrescriptionWrite,
):
    """Create a prescription during a patient visit."""
    rx = service.create_visit_prescription(db, visit_id, data, actor)
    db.commit()
    return rx


@router.get("/visits/{visit_id}/prescriptions", response_model=list[schemas.PrescriptionOut])
def list_prescriptions(
    visit_id: UUID,
    db: Session = Depends(get_db),
    _: AuthenticatedUser = PrescriptionRead,
):
    """Retrieve prescriptions associated with a visit."""
    return service.list_visit_prescriptions(db, visit_id)
