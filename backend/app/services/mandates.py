from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.domain import Client, InvestmentMandate, utc_now
from app.schemas.domain import MandateCreate
from app.services.audit import AuditEventService


class MandateVersionConflict(Exception):
    pass


class MandateService:
    @staticmethod
    def get_current(db: Session, client_id: int) -> InvestmentMandate | None:
        return db.scalar(
            select(InvestmentMandate)
            .where(InvestmentMandate.client_id == client_id)
            .order_by(InvestmentMandate.version.desc())
            .limit(1)
        )

    @staticmethod
    def create(db: Session, client: Client, payload: MandateCreate) -> InvestmentMandate:
        version = (
            db.scalar(
                select(func.max(InvestmentMandate.version)).where(
                    InvestmentMandate.client_id == client.id
                )
            )
            or 0
        ) + 1
        mandate = InvestmentMandate(
            **payload.model_dump(),
            client_id=client.id,
            version=version,
            effective_at=utc_now(),
        )
        try:
            db.add(mandate)
            db.flush()
            AuditEventService.record(
                db,
                client_id=client.id,
                event_type="mandate.created",
                actor="api",
                entity_type="investment_mandate",
                entity_id=mandate.id,
                details={"version": version},
            )
            db.commit()
        except IntegrityError as error:
            db.rollback()
            raise MandateVersionConflict("A mandate version was created concurrently") from error
        return mandate
