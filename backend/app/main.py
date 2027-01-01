import importlib
import pkgutil

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

import app.modules as modules_pkg
from app.core.config import get_settings
from app.core.db import get_db
from app.core.exceptions import register_exception_handlers
from app.core.security import AuthenticatedUser, create_local_dev_token, get_current_user


class DevTokenRequest(BaseModel):
    user_id: str = "dev-admin-1"
    roles: list[str] = ["administrator"]
    permissions: list[str] = ["*"]


def _register_module_routers(app: FastAPI, api_prefix: str) -> None:
    """Auto-discover and mount `router` from each module under `app/modules/`."""
    for module_info in pkgutil.iter_modules(modules_pkg.__path__):
        if not module_info.ispkg:
            continue
        module_name = f"app.modules.{module_info.name}.router"
        try:
            mod = importlib.import_module(module_name)
        except ModuleNotFoundError:
            continue
        router = getattr(mod, "router", None)
        if isinstance(router, APIRouter):
            app.include_router(router, prefix=api_prefix)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    @app.get("/health", tags=["system"])
    def healthcheck(db: Session = Depends(get_db)) -> dict[str, str]:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "env": settings.env}

    @app.get(f"{settings.api_v1_prefix}/auth/me", tags=["system"])
    def read_me(
        user: AuthenticatedUser = Depends(get_current_user),
    ) -> dict[str, object]:
        return {
            "user_id": user.user_id,
            "email": user.email,
            "full_name": user.full_name,
            "roles": user.roles,
            "permissions": sorted(user.permissions),
        }

    if settings.env == "local":

        @app.post(f"{settings.api_v1_prefix}/dev/token", tags=["dev"])
        def issue_dev_token(body: DevTokenRequest) -> dict[str, str]:
            token = create_local_dev_token(body.user_id, body.roles, body.permissions)
            return {"access_token": token, "token_type": "bearer"}

    _register_module_routers(app, settings.api_v1_prefix)
    return app


app = create_app()
