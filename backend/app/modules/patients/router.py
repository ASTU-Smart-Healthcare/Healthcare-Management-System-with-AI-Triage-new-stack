from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.permissions import require_permission
from app.core.security import AuthenticatedUser, get_current_user
from app.modules.patients import schemas, service

router = APIRouter(prefix="/patients", tags=["patients"])

PatientRead = Depends(require_permission("patient.read"))
PatientWrite = Depends(require_permission("patient.write"))


@router.post("", response_model=schemas.PatientOut, status_code=201)
def register_patient(
    data: schemas.PatientCreate,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = PatientWrite,
):
    """Reception registers a walk-in patient."""
    patient = service.register(db, data, actor)
    db.commit()
    return patient


@router.post("/me", response_model=schemas.PatientOut, status_code=201)
def self_register(
    data: schemas.PatientCreate,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    """A logged-in patient creates their own record."""
    patient = service.register(db, data, actor, user_id=actor.user_id)
    db.commit()
    return patient


@router.get("/me", response_model=schemas.PatientOut)
def my_record(db: Session = Depends(get_db), actor: AuthenticatedUser = Depends(get_current_user)):
    patient = service.read_own(db, actor)
    db.commit()
    return patient


@router.get("/me/appointments", response_model=schemas.PatientAppointmentPage)
def my_appointments(
    scope: Literal["all", "upcoming", "previous"] = Query(default="all"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    """Retrieve appointments belonging to the currently authenticated patient."""
    total, items = service.list_own_appointments(
        db, actor, scope=scope, limit=limit, offset=offset
    )
    return {"total": total, "items": items}


@router.get("/me/visits", response_model=schemas.PatientVisitPage)
def my_visits(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    """Retrieve visit history belonging to the currently authenticated patient."""
    total, items = service.list_own_visits(db, actor, limit=limit, offset=offset)
    return {"total": total, "items": items}


@router.get("/me/visits/{visit_id}", response_model=schemas.PatientVisitOut)
def my_visit_detail(
    visit_id: UUID,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    """Retrieve a single visit summary belonging to the currently authenticated patient."""
    visit = service.read_own_visit(db, actor, visit_id)
    db.commit()
    return visit


@router.get("", response_model=schemas.PatientPage)
def search_patients(
    q: str | None = Query(default=None, min_length=2, max_length=80),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: AuthenticatedUser = PatientRead,
):
    total, items = service.search(db, q, limit, offset)
    return {"total": total, "items": items}


@router.get("/{patient_id}", response_model=schemas.PatientOut)
def get_patient(
    patient_id: UUID, db: Session = Depends(get_db), actor: AuthenticatedUser = PatientRead
):
    patient = service.read(db, patient_id, actor)
    db.commit()
    return patient


@router.patch("/{patient_id}", response_model=schemas.PatientOut)
def update_patient(
    patient_id: UUID,
    data: schemas.PatientUpdate,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = PatientWrite,
):
    patient = service.update(db, patient_id, data, actor)
    db.commit()
    return patient
