from typing import Any

from sqlalchemy.orm import Session

from app.models.domain import AuditEvent


class AuditEventService:
    @staticmethod
    def record(
        db: Session,
        *,
        event_type: str,
        actor: str,
        entity_type: str,
        entity_id: int | str,
        client_id: int | None = None,
        details: dict[str, Any] | None = None,
        correlation_id: str | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            client_id=client_id,
            event_type=event_type,
            actor=actor,
            entity_type=entity_type,
            entity_id=str(entity_id),
            details=details or {},
            correlation_id=correlation_id,
        )
        db.add(event)
        return event
