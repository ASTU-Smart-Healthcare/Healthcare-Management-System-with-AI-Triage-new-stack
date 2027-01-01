from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.permissions import require_permission
from app.core.security import AuthenticatedUser
from app.modules.clinical import schemas, service
from app.modules.clinical.schemas import (
    DiagnosisCreate,
    DiagnosisRead,
    DiagnosisUpdate,
    ICD10CodeCreate,
    ICD10CodeRead,
    ICD10CodeUpdate,
    VisitCreate,
    VisitRead,
    VisitStatusUpdate,
    VisitUpdate,
)

router = APIRouter(tags=["clinical"])
clinical_router = APIRouter(prefix="/clinical", tags=["clinical"])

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


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


# --- ICD-10 catalog search and management ---


@clinical_router.get("/icd10", response_model=list[ICD10CodeRead])
def search_icd10_codes(
    q: str | None = Query(default=None, max_length=128),
    chapter: str | None = Query(default=None, max_length=128),
    include_inactive: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("clinical:read")),
) -> list[ICD10CodeRead]:
    return service.search_icd10_codes(
        db,
        query=q,
        chapter=chapter,
        include_inactive=include_inactive,
        limit=limit,
        offset=offset,
    )


@clinical_router.get("/icd10/{code}", response_model=ICD10CodeRead)
def get_icd10_by_code(
    code: str,
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("clinical:read")),
) -> ICD10CodeRead:
    return service.get_icd10_by_code(db, code)


@clinical_router.post("/icd10", response_model=ICD10CodeRead, status_code=status.HTTP_201_CREATED)
def create_icd10_code(
    payload: ICD10CodeCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("clinical:write")),
) -> ICD10CodeRead:
    return service.create_icd10_code(db, payload, user, ip_address=_client_ip(request))


@clinical_router.patch("/icd10/{icd10_id}", response_model=ICD10CodeRead)
def update_icd10_code(
    icd10_id: UUID,
    payload: ICD10CodeUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("clinical:write")),
) -> ICD10CodeRead:
    return service.update_icd10_code(db, icd10_id, payload, user, ip_address=_client_ip(request))


# --- Doctor visits ---


@clinical_router.post("/visits", response_model=VisitRead, status_code=status.HTTP_201_CREATED)
def create_visit(
    payload: VisitCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("clinical:write")),
) -> VisitRead:
    return service.create_visit(db, payload, user, ip_address=_client_ip(request))


@clinical_router.get("/visits", response_model=list[VisitRead])
def list_visits(
    patient_id: UUID | None = Query(default=None),
    doctor_user_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    triage_session_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("clinical:read")),
) -> list[VisitRead]:
    return service.list_visits(
        db,
        patient_id=patient_id,
        doctor_user_id=doctor_user_id,
        status_filter=status_filter,
        triage_session_id=triage_session_id,
    )


@clinical_router.get("/visits/{visit_id}", response_model=VisitRead)
def get_visit(
    visit_id: UUID,
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("clinical:read")),
) -> VisitRead:
    return service.get_visit(db, visit_id)


@clinical_router.patch("/visits/{visit_id}", response_model=VisitRead)
def update_visit(
    visit_id: UUID,
    payload: VisitUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("clinical:write")),
) -> VisitRead:
    return service.update_visit(db, visit_id, payload, user, ip_address=_client_ip(request))


@clinical_router.post("/visits/{visit_id}/status", response_model=VisitRead)
def transition_visit_status(
    visit_id: UUID,
    payload: VisitStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("clinical:write")),
) -> VisitRead:
    return service.transition_visit_status(
        db, visit_id, payload.status, user, ip_address=_client_ip(request)
    )


# --- Diagnoses ---


@clinical_router.post(
    "/visits/{visit_id}/diagnoses",
    response_model=DiagnosisRead,
    status_code=status.HTTP_201_CREATED,
)
def add_diagnosis(
    visit_id: UUID,
    payload: DiagnosisCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("clinical:write")),
) -> DiagnosisRead:
    return service.add_diagnosis(db, visit_id, payload, user, ip_address=_client_ip(request))


@clinical_router.get("/visits/{visit_id}/diagnoses", response_model=list[DiagnosisRead])
def list_diagnoses(
    visit_id: UUID,
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("clinical:read")),
) -> list[DiagnosisRead]:
    return service.list_diagnoses(db, visit_id)


@clinical_router.patch("/visits/{visit_id}/diagnoses/{diagnosis_id}", response_model=DiagnosisRead)
def update_diagnosis(
    visit_id: UUID,
    diagnosis_id: UUID,
    payload: DiagnosisUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("clinical:write")),
) -> DiagnosisRead:
    return service.update_diagnosis(
        db, visit_id, diagnosis_id, payload, user, ip_address=_client_ip(request)
    )


@clinical_router.delete(
    "/visits/{visit_id}/diagnoses/{diagnosis_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_diagnosis(
    visit_id: UUID,
    diagnosis_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("clinical:write")),
) -> None:
    service.delete_diagnosis(db, visit_id, diagnosis_id, user, ip_address=_client_ip(request))


router.include_router(clinical_router)
