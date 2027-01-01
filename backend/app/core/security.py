from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.db import get_db

ALLOWED_SUPABASE_ALGORITHMS = ["RS256", "ES256"]

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthenticatedUser:
    user_id: str
    email: str | None = None
    full_name: str | None = None
    roles: list[str] = field(default_factory=list)
    permissions: set[str] = field(default_factory=set)


def create_local_dev_token(user_id: str, roles: list[str], permissions: list[str]) -> str:
    """Issue a signed local-only JWT for offline development and testing."""
    settings = get_settings()
    if settings.env != "local":
        raise RuntimeError("Local dev token creation is disabled outside ENV=local.")
    if not settings.local_dev_jwt_secret:
        raise RuntimeError("LOCAL_DEV_JWT_SECRET must be set in ENV=local.")
    payload = {
        "sub": user_id,
        "roles": roles,
        "permissions": permissions,
        "exp": datetime.now(UTC) + timedelta(hours=12),
    }
    return jwt.encode(payload, settings.local_dev_jwt_secret, algorithm="HS256")


def _decode_token(token: str) -> dict:
    settings = get_settings()
    if settings.env == "local" and settings.auth_mode == "local_dev":
        return jwt.decode(
            token,
            settings.local_dev_jwt_secret,
            algorithms=["HS256"],
            options={"verify_signature": True, "verify_exp": True},
        )

    if not settings.supabase_jwks_url:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="SUPABASE_JWKS_URL is not configured.",
        )

    issuer = settings.resolved_supabase_issuer
    if not issuer:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="SUPABASE_JWT_ISSUER or SUPABASE_URL must be configured.",
        )

    jwk_client = PyJWKClient(settings.supabase_jwks_url)
    signing_key = jwk_client.get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        signing_key.key,
        algorithms=ALLOWED_SUPABASE_ALGORITHMS,
        audience=settings.supabase_jwt_audience,
        issuer=issuer,
        options={
            "verify_signature": True,
            "verify_exp": True,
            "verify_aud": True,
            "verify_iss": True,
            "require": ["exp", "sub"],
        },
    )


def _load_db_user(db: Session, auth_user_id: str) -> AuthenticatedUser | None:
    if not isinstance(db, Session):
        return None

    from app.modules.admin_config.models import Role, RolePermission, User, UserRole

    user_row = db.scalar(
        select(User)
        .options(
            selectinload(User.roles)
            .selectinload(UserRole.role)
            .selectinload(Role.permissions)
            .selectinload(RolePermission.permission)
        )
        .where(
            User.auth_user_id == auth_user_id,
            User.deleted_at.is_(None),
            User.is_active.is_(True),
        )
    )
    if user_row is None:
        return None

    roles: list[str] = []
    permissions: set[str] = set()
    for user_role in user_row.roles:
        role = user_role.role
        if role is None or role.deleted_at is not None:
            continue
        roles.append(role.code)
        for role_perm in role.permissions:
            if role_perm.permission is not None:
                permissions.add(role_perm.permission.key)

    return AuthenticatedUser(
        user_id=str(user_row.id),
        email=user_row.email,
        full_name=user_row.full_name,
        roles=roles,
        permissions=permissions,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token.",
        )
    try:
        claims = _decode_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
        ) from exc

    sub = str(claims.get("sub", ""))
    db_user = _load_db_user(db, sub)
    if db_user is not None:
        return db_user

    settings = get_settings()
    if settings.env == "local" and settings.auth_mode == "local_dev":
        return AuthenticatedUser(
            user_id=sub,
            email=claims.get("email"),
            roles=list(claims.get("roles", [])),
            permissions=set(claims.get("permissions", [])),
        )

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="User account is not provisioned or inactive.",
    )
