from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.permissions import require_permission
from app.core.security import AuthenticatedUser
from app.modules.admin_config import service
from app.modules.admin_config.schemas import (
    DepartmentCreate,
    DepartmentRead,
    DepartmentUpdate,
)

router = APIRouter(prefix="/admin", tags=["admin_config"])


@router.get("/departments", response_model=list[DepartmentRead])
def list_departments(
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("admin:departments:read")),
) -> list[DepartmentRead]:
    return service.list_departments(db, include_inactive=include_inactive)


@router.get("/departments/{department_id}", response_model=DepartmentRead)
def get_department(
    department_id: UUID,
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission("admin:departments:read")),
) -> DepartmentRead:
    return service.get_department(db, department_id)


@router.post("/departments", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("admin:departments:write")),
) -> DepartmentRead:
    client_ip = request.client.host if request.client else None
    return service.create_department(db, payload, user, ip_address=client_ip)


@router.patch("/departments/{department_id}", response_model=DepartmentRead)
def update_department(
    department_id: UUID,
    payload: DepartmentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("admin:departments:write")),
) -> DepartmentRead:
    client_ip = request.client.host if request.client else None
    return service.update_department(db, department_id, payload, user, ip_address=client_ip)


@router.delete("/departments/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(
    department_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("admin:departments:write")),
) -> None:
    client_ip = request.client.host if request.client else None
    service.delete_department(db, department_id, user, ip_address=client_ip)
