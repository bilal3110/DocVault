import uuid

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.user import User


def record_audit_event(
    db: Session,
    *,
    action: str,
    outcome: str,
    actor: User | None = None,
    actor_username: str | None = None,
    target_type: str | None = None,
    target_id: uuid.UUID | str | None = None,
    detail: str | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Create an immutable audit log record inside the current database session."""
    safe_detail = detail[:500] if detail else None
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_username=actor.username if actor else actor_username,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        outcome=outcome,
        detail=safe_detail,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
