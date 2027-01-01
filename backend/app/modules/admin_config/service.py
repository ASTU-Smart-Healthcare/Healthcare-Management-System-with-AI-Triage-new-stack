"""Business rules. Other modules call these functions, never the tables."""

from datetime import date
from uuid import UUID

from sqlalchemy import func, or_, select
from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import write_audit_log
from app.core.exceptions import AppError
from app.core.security import AuthenticatedUser
from app.modules.admin_config import schemas
from app.modules.admin_config.models import (
    Department,
    Holiday,
    Permission,
    Role,
    Schedule,
    UserRole,
)


def _not_found(what: str) -> AppError:
    return AppError("NOT_FOUND", f"{what} was not found.", 404)


def _conflict(message: str) -> AppError:
    return AppError("CONFLICT", message, 409)


def _audit(db: Session, actor: AuthenticatedUser, action: str, kind: str, key, after=None):
    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=(",".join(actor.roles) or "unknown")[:64],
        action=action,
        resource_type=kind,
        resource_id=str(key),
        after_json=after,
    )


# ---- roles and permissions ----
def role_out(role: Role) -> schemas.RoleOut:
    return schemas.RoleOut(
        id=role.id,
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        permissions=sorted(p.key for p in role.permissions),
    )


def _permissions(db: Session, keys: list[str]) -> list[Permission]:
    found = list(db.scalars(select(Permission).where(Permission.key.in_(keys))))
    unknown = set(keys) - {p.key for p in found}
    if unknown:
        raise AppError("UNKNOWN_PERMISSION", f"Unknown permissions: {sorted(unknown)}")
    return found


def list_roles(db: Session) -> list[schemas.RoleOut]:
    return [role_out(r) for r in db.scalars(select(Role).order_by(Role.name))]


def create_role(db: Session, data: schemas.RoleCreate, actor) -> schemas.RoleOut:
    if db.scalar(select(Role).where(Role.name == data.name)):
        raise _conflict("A role with this name already exists.")
    role = Role(name=data.name, description=data.description)
    role.permissions = _permissions(db, data.permissions)
    db.add(role)
    db.flush()
    _audit(db, actor, "CREATE", "role", role.id, role_out(role).model_dump(mode="json"))
    return role_out(role)


def update_role(db: Session, role_id: UUID, data: schemas.RoleUpdate, actor) -> schemas.RoleOut:
    role = db.get(Role, role_id)
    if role is None:
        raise _not_found("Role")
    if data.description is not None:
        role.description = data.description
    if data.permissions is not None:
        if role.name == "administrator" and "role.manage" not in data.permissions:
            raise _conflict("The administrator role must keep role.manage.")
        role.permissions = _permissions(db, data.permissions)
    db.flush()
    _audit(db, actor, "UPDATE", "role", role.id, role_out(role).model_dump(mode="json"))
    return role_out(role)


def delete_role(db: Session, role_id: UUID, actor) -> None:
    role = db.get(Role, role_id)
    if role is None:
        raise _not_found("Role")
    if role.is_system:
        raise _conflict("Default roles cannot be deleted.")
    if db.scalar(select(func.count()).select_from(UserRole).where(UserRole.role_id == role.id)):
        raise _conflict("Remove this role from its users first.")
    _audit(db, actor, "DELETE", "role", role.id, {"name": role.name})
    db.delete(role)


def user_roles(db: Session, user_id: str) -> list[schemas.UserRoleOut]:
    rows = db.scalars(select(UserRole).where(UserRole.user_id == user_id))
    return [
        schemas.UserRoleOut(role_id=r.role_id, role=r.role.name, department_id=r.department_id)
        for r in rows
    ]


def assign_role(db: Session, user_id: str, data: schemas.UserRoleCreate, actor) -> None:
    if db.get(Role, data.role_id) is None:
        raise _not_found("Role")
    if data.department_id and db.get(Department, data.department_id) is None:
        raise _not_found("Department")
    if db.scalar(
        select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == data.role_id)
    ):
        raise _conflict("The user already has this role.")
    db.add(UserRole(user_id=user_id, **data.model_dump()))
    db.flush()
    _audit(db, actor, "ASSIGN_ROLE", "user", user_id, data.model_dump(mode="json"))


def remove_role(db: Session, user_id: str, role_id: UUID, actor) -> None:
    row = db.scalar(
        select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role_id)
    )
    if row is None:
        raise _not_found("Role assignment")
    if actor.user_id == user_id and row.role.name == "administrator":
        raise _conflict("You cannot remove your own administrator role.")
    db.delete(row)
    _audit(db, actor, "REMOVE_ROLE", "user", user_id, {"role_id": str(role_id)})


def permissions_for_user(db: Session, user_id: str) -> tuple[list[str], set[str]]:
    """For the auth module: (role names, permission keys) of a user."""
    roles = [r.role for r in db.scalars(select(UserRole).where(UserRole.user_id == user_id))]
    return sorted(r.name for r in roles), {p.key for r in roles for p in r.permissions}


# ---- departments, schedules, holidays ----
def create_department(db: Session, data: schemas.DepartmentCreate, actor) -> Department:
    if db.scalar(select(Department).where(Department.code == data.code)):
        raise _conflict("A department with this code already exists.")
    department = Department(**data.model_dump())
    db.add(department)
    db.flush()
    _audit(db, actor, "CREATE", "department", department.id, data.model_dump(mode="json"))
    return department


def _check_schedule(db: Session, data: schemas.ScheduleIn, ignore: UUID | None = None):
    department = db.get(Department, data.department_id)
    if department is None or not department.is_active:
        raise _not_found("Department")
    # Stops two requests from saving overlapping periods for one doctor at the same time.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(data.doctor_user_id))))
    query = select(Schedule).where(
        Schedule.doctor_user_id == data.doctor_user_id,
        Schedule.weekday == data.weekday,
        Schedule.start_time < data.end_time,
        Schedule.end_time > data.start_time,
    )
    if ignore:
        query = query.where(Schedule.id != ignore)
    if db.scalar(query):
        raise _conflict("This doctor already has a schedule that overlaps this time.")


def create_schedule(db: Session, data: schemas.ScheduleIn, actor) -> Schedule:
    _check_schedule(db, data)
    schedule = Schedule(**data.model_dump())
    db.add(schedule)
    db.flush()
    _audit(db, actor, "CREATE", "schedule", schedule.id, data.model_dump(mode="json"))
    return schedule


def update_schedule(db: Session, schedule_id: UUID, data: schemas.ScheduleIn, actor) -> Schedule:
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        raise _not_found("Schedule")
    _check_schedule(db, data, ignore=schedule_id)
    for key, value in data.model_dump().items():
        setattr(schedule, key, value)
    db.flush()
    _audit(db, actor, "UPDATE", "schedule", schedule.id, data.model_dump(mode="json"))
    return schedule


def delete_schedule(db: Session, schedule_id: UUID, actor) -> None:
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        raise _not_found("Schedule")
    db.delete(schedule)
    _audit(db, actor, "DELETE", "schedule", schedule_id)


def working_periods(db: Session, doctor_user_id: str, day: date) -> list[Schedule]:
    """For scheduling_queue: when the doctor works on a date (empty on closed days)."""
    closed = db.scalar(
        select(Holiday).where(
            Holiday.day == day,
            or_(Holiday.doctor_user_id.is_(None), Holiday.doctor_user_id == doctor_user_id),
        )
    )
    if closed:
        return []
    return list(
        db.scalars(
            select(Schedule)
            .join(Department, Department.id == Schedule.department_id)
            .where(
                Schedule.doctor_user_id == doctor_user_id,
                Schedule.weekday == day.weekday(),
                Department.is_active,
            )
            .order_by(Schedule.start_time)
        )
    )


def create_holiday(db: Session, data: schemas.HolidayIn, actor) -> Holiday:
    same_doctor = (
        Holiday.doctor_user_id.is_(None)
        if data.doctor_user_id is None
        else Holiday.doctor_user_id == data.doctor_user_id
    )
    if db.scalar(select(Holiday).where(Holiday.day == data.day, same_doctor)):
        raise _conflict("This day is already marked as closed.")
    holiday = Holiday(**data.model_dump())
    db.add(holiday)
    db.flush()
    _audit(db, actor, "CREATE", "holiday", holiday.id, data.model_dump(mode="json"))
    return holiday


def delete_holiday(db: Session, holiday_id: UUID, actor) -> None:
    holiday = db.get(Holiday, holiday_id)
    if holiday is None:
        raise _not_found("Holiday")
    db.delete(holiday)
    _audit(db, actor, "DELETE", "holiday", holiday_id)
from app.modules.admin_config.models import Department
from app.modules.admin_config.schemas import DepartmentCreate, DepartmentUpdate


def _snapshot(dept: Department) -> dict[str, object]:
    return {
        "code": dept.code,
        "name_i18n": dept.name_i18n,
        "description_i18n": dept.description_i18n,
        "is_active": dept.is_active,
        "deleted_at": dept.deleted_at.isoformat() if dept.deleted_at else None,
    }


def list_departments(db: Session, *, include_inactive: bool = False) -> list[Department]:
    stmt = select(Department).where(Department.deleted_at.is_(None))
    if not include_inactive:
        stmt = stmt.where(Department.is_active.is_(True))
    stmt = stmt.order_by(Department.code.asc())
    return list(db.scalars(stmt).all())


def get_department(db: Session, department_id: UUID) -> Department:
    dept = db.scalar(
        select(Department).where(
            Department.id == department_id,
            Department.deleted_at.is_(None),
        )
    )
    if dept is None:
        raise AppError(
            code="DEPARTMENT_NOT_FOUND",
            message="Department not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return dept


def create_department(
    db: Session,
    payload: DepartmentCreate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> Department:
    existing = db.scalar(select(Department).where(Department.code == payload.code))
    if existing is not None:
        raise AppError(
            code="DEPARTMENT_CODE_EXISTS",
            message=f"Department code '{payload.code}' already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    dept = Department(
        code=payload.code,
        name_i18n=payload.name_i18n.model_dump(exclude_none=True),
        description_i18n=(
            payload.description_i18n.model_dump(exclude_none=True)
            if payload.description_i18n
            else None
        ),
        is_active=payload.is_active,
    )
    db.add(dept)
    db.flush()

    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=",".join(actor.roles) or "unknown",
        action="CREATE",
        resource_type="department",
        resource_id=str(dept.id),
        after_json=_snapshot(dept),
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(dept)
    return dept


def update_department(
    db: Session,
    department_id: UUID,
    payload: DepartmentUpdate,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> Department:
    dept = get_department(db, department_id)
    before = _snapshot(dept)

    if payload.name_i18n is not None:
        dept.name_i18n = payload.name_i18n.model_dump(exclude_none=True)
    if payload.description_i18n is not None:
        dept.description_i18n = payload.description_i18n.model_dump(exclude_none=True)
    if payload.is_active is not None:
        dept.is_active = payload.is_active

    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=",".join(actor.roles) or "unknown",
        action="UPDATE",
        resource_type="department",
        resource_id=str(dept.id),
        before_json=before,
        after_json=_snapshot(dept),
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(dept)
    return dept


def delete_department(
    db: Session,
    department_id: UUID,
    actor: AuthenticatedUser,
    *,
    ip_address: str | None = None,
) -> None:
    dept = get_department(db, department_id)
    before = _snapshot(dept)
    dept.deleted_at = datetime.now(UTC)
    dept.is_active = False

    write_audit_log(
        db,
        actor_id=actor.user_id,
        actor_role=",".join(actor.roles) or "unknown",
        action="DELETE",
        resource_type="department",
        resource_id=str(dept.id),
        before_json=before,
        after_json=_snapshot(dept),
        ip_address=ip_address,
    )
    db.commit()
