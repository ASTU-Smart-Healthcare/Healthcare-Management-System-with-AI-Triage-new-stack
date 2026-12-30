from collections.abc import Callable

from fastapi import Depends

from app.core.exceptions import ForbiddenError
from app.core.security import AuthenticatedUser, get_current_user


def require_permission(permission_key: str) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    """FastAPI dependency enforcing that the authenticated user holds `permission_key`."""

    def _dependency(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if "*" in user.permissions or permission_key in user.permissions:
            return user
        raise ForbiddenError(f"Missing required permission: {permission_key}")

    return _dependency
