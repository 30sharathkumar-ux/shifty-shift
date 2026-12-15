"""Audit event logging helper for ShiftShield ledger mutations."""

import re
import uuid
from sqlalchemy.orm import Session

from app.models.tables import AuditEvent


_PRIVATE_FIELD = re.compile(
    r"authorization|cookie|password|secret|token|api[_-]?key|\b(?:otp|pin)\b|raw_message|transcript",
    re.IGNORECASE,
)
_CREDENTIAL = re.compile(
    r"\bbearer\s+\S+|\beyJ[\w-]+\.[\w-]+\.[\w-]+"
    r"|\b(?:password|otp|pin|api[_-]?key|access_token)\s*[:=]\s*\S+"
    r"|\b(?:otp|pin)\s+(?:is\s+)?\d{4,8}\b",
    re.IGNORECASE,
)


def redact_metadata(value):
    """Omit credential fields and embedded secrets before audit persistence."""
    if isinstance(value, dict):
        return {
            key: "[redacted]" if _PRIVATE_FIELD.search(key) else redact_metadata(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_metadata(item) for item in value]
    if isinstance(value, str):
        return _CREDENTIAL.sub("[redacted]", value)
    return value


def record_audit_event(
    db: Session,
    *,
    worker_id: uuid.UUID,
    actor_type: str,
    event_type: str,
    resource_type: str,
    resource_id: str | None = None,
    event_metadata: dict | None = None,
) -> AuditEvent:
    """Append an audit event to the current database transaction."""
    event = AuditEvent(
        worker_id=worker_id,
        actor_type=actor_type,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=resource_id,
        event_metadata=redact_metadata(event_metadata or {}),
    )
    db.add(event)
    return event
