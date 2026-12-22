"""Audit logging helper for security-sensitive operations."""

from typing import Any

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def log_audit_event(
    db: Session,
    *,
    action: str,
    resource_type: str,
    user_id: int | None = None,
    resource_id: str | int | None = None,
    source: str = "api",
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Stage an audit log record in the active session (caller commits)."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        source=source,
        details=details,
    )
    db.add(entry)
    return entry
