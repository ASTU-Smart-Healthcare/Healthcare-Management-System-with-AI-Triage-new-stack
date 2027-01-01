from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.permissions import require_permission
from app.core.security import AuthenticatedUser
from app.modules.admin_config import schemas, service
from app.modules.admin_config.models import Department, Holiday, Permission, Schedule

router = APIRouter(prefix="/admin", tags=["admin_config"])

RoleRead = Depends(require_permission("role.read"))
RoleManage = Depends(require_permission("role.manage"))
ScheduleRead = Depends(require_permission("schedule.read"))
ScheduleManage = Depends(require_permission("schedule.manage"))


def _done() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/permissions", response_model=list[schemas.PermissionOut])
def list_permissions(db: Session = Depends(get_db), _: AuthenticatedUser = RoleRead):
    return db.scalars(select(Permission).order_by(Permission.key)).all()


@router.get("/roles", response_model=list[schemas.RoleOut])
def list_roles(db: Session = Depends(get_db), _: AuthenticatedUser = RoleRead):
    return service.list_roles(db)


@router.post("/roles", response_model=schemas.RoleOut, status_code=201)
def create_role(
    data: schemas.RoleCreate,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = RoleManage,
):
    result = service.create_role(db, data, actor)
    db.commit()
    return result


@router.patch("/roles/{role_id}", response_model=schemas.RoleOut)
def update_role(
    role_id: UUID,
    data: schemas.RoleUpdate,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = RoleManage,
):
    result = service.update_role(db, role_id, data, actor)
    db.commit()
    return result


@router.delete("/roles/{role_id}", status_code=204)
def delete_role(
    role_id: UUID, db: Session = Depends(get_db), actor: AuthenticatedUser = RoleManage
):
    service.delete_role(db, role_id, actor)
    db.commit()
    return _done()


@router.get("/users/{user_id}/roles", response_model=list[schemas.UserRoleOut])
def get_user_roles(user_id: str, db: Session = Depends(get_db), _: AuthenticatedUser = RoleRead):
    return service.user_roles(db, user_id)


@router.post("/users/{user_id}/roles", response_model=list[schemas.UserRoleOut], status_code=201)
def assign_role(
    user_id: str,
    data: schemas.UserRoleCreate,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = RoleManage,
):
    service.assign_role(db, user_id, data, actor)
    db.commit()
    return service.user_roles(db, user_id)


@router.delete("/users/{user_id}/roles/{role_id}", status_code=204)
def remove_role(
    user_id: str,
    role_id: UUID,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = RoleManage,
):
    service.remove_role(db, user_id, role_id, actor)
    db.commit()
    return _done()


@router.get("/departments", response_model=list[schemas.DepartmentOut])
def list_departments(
    db: Session = Depends(get_db),
    _: AuthenticatedUser = Depends(require_permission("department.read")),
):
    return db.scalars(select(Department).order_by(Department.name)).all()


@router.post("/departments", response_model=schemas.DepartmentOut, status_code=201)
def create_department(
    data: schemas.DepartmentCreate,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = ScheduleManage,
):
    department = service.create_department(db, data, actor)
    db.commit()
    return department


@router.get("/schedules", response_model=list[schemas.ScheduleOut])
def list_schedules(
    doctor_user_id: str | None = None,
    department_id: UUID | None = None,
    db: Session = Depends(get_db),
    _: AuthenticatedUser = ScheduleRead,
):
    query = select(Schedule).order_by(Schedule.weekday, Schedule.start_time)
    if doctor_user_id:
        query = query.where(Schedule.doctor_user_id == doctor_user_id)
    if department_id:
        query = query.where(Schedule.department_id == department_id)
    return db.scalars(query).all()


@router.post("/schedules", response_model=schemas.ScheduleOut, status_code=201)
def create_schedule(
    data: schemas.ScheduleIn,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = ScheduleManage,
):
    schedule = service.create_schedule(db, data, actor)
    db.commit()
    return schedule


@router.put("/schedules/{schedule_id}", response_model=schemas.ScheduleOut)
def update_schedule(
    schedule_id: UUID,
    data: schemas.ScheduleIn,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = ScheduleManage,
):
    schedule = service.update_schedule(db, schedule_id, data, actor)
    db.commit()
    return schedule


@router.delete("/schedules/{schedule_id}", status_code=204)
def delete_schedule(
    schedule_id: UUID,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = ScheduleManage,
):
    service.delete_schedule(db, schedule_id, actor)
    db.commit()
    return _done()


@router.get("/holidays", response_model=list[schemas.HolidayOut])
def list_holidays(
    from_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    _: AuthenticatedUser = ScheduleRead,
):
    query = select(Holiday).order_by(Holiday.day)
    if from_date:
        query = query.where(Holiday.day >= from_date)
    return db.scalars(query).all()


@router.post("/holidays", response_model=schemas.HolidayOut, status_code=201)
def create_holiday(
    data: schemas.HolidayIn,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = ScheduleManage,
):
    holiday = service.create_holiday(db, data, actor)
    db.commit()
    return holiday


@router.delete("/holidays/{holiday_id}", status_code=204)
def delete_holiday(
    holiday_id: UUID,
    db: Session = Depends(get_db),
    actor: AuthenticatedUser = ScheduleManage,
):
    service.delete_holiday(db, holiday_id, actor)
    db.commit()
    return _done()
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
