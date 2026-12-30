from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.core.audit import write_audit_log
from app.core.exceptions import ForbiddenError, InvalidTransitionError
from app.core.security import AuthenticatedUser


@dataclass(frozen=True)
class TransitionRule:
    from_status: str
    to_status: str
    required_permission: str


class TransitionEngine:
    """Declarative state-machine validator that logs every state change atomically."""

    def __init__(self, resource_type: str, rules: list[TransitionRule]):
        self.resource_type = resource_type
        self._rules = {(r.from_status, r.to_status): r for r in rules}

    def apply(
        self,
        db: Session,
        *,
        entity: Any,
        entity_id: str,
        target_status: str,
        actor: AuthenticatedUser,
        status_attr: str = "status",
        ip_address: str | None = None,
    ) -> str:
        current_status = getattr(entity, status_attr)
        rule = self._rules.get((current_status, target_status))
        if rule is None:
            raise InvalidTransitionError(
                f"Cannot transition {self.resource_type} from {current_status} to {target_status}."
            )

        if "*" not in actor.permissions and rule.required_permission not in actor.permissions:
            raise ForbiddenError(
                f"Missing permission '{rule.required_permission}' for transition "
                f"{current_status} -> {target_status}."
            )

        setattr(entity, status_attr, target_status)
        write_audit_log(
            db,
            actor_id=actor.user_id,
            actor_role=",".join(actor.roles) or "unknown",
            action="STATE_CHANGE",
            resource_type=self.resource_type,
            resource_id=entity_id,
            before_json={status_attr: current_status},
            after_json={status_attr: target_status},
            ip_address=ip_address,
        )
        return target_status
