from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import write_audit_log
from app.core.exceptions import AppError
from app.core.security import AuthenticatedUser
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
