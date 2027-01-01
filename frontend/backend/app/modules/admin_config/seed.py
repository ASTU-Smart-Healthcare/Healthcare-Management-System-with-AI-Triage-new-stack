"""Load the default permissions and roles. Safe to run many times.

Run from backend/:  python -m app.modules.admin_config.seed
"""

import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.modules.admin_config.models import Permission, Role

SEED_FILE = Path(__file__).parent / "seeds" / "roles.json"


def seed(db: Session) -> None:
    data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    permissions = {}
    for key, description in data["permissions"].items():
        permission = db.get(Permission, key) or Permission(key=key, description=description)
        permission.description = description
        db.add(permission)
        permissions[key] = permission
    for name, keys in data["roles"].items():
        # Existing roles are left alone, so an administrator's changes are kept.
        if db.scalar(select(Role).where(Role.name == name)) is None:
            db.add(Role(name=name, is_system=True, permissions=[permissions[k] for k in keys]))
    db.flush()


if __name__ == "__main__":
    with SessionLocal() as session:
        seed(session)
        session.commit()
    print("Roles and permissions are ready.")
