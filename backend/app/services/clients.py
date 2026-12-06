from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.domain import Client, InvestmentMandate, utc_now
from app.schemas.domain import ClientCreate
from app.services.audit import AuditEventService


class DuplicateEmailError(Exception):
    pass


class ClientService:
    @staticmethod
    def create(db: Session, payload: ClientCreate) -> Client:
        client = Client(
            name=payload.name,
            email=str(payload.email),
            initial_capital=payload.initial_capital,
            currency=payload.currency,
        )
        mandate_data = payload.initial_mandate.model_dump()
        mandate = InvestmentMandate(
            **mandate_data,
            version=1,
            effective_at=utc_now(),
        )
        client.mandates.append(mandate)
        try:
            with db.begin():
                db.add(client)
                db.flush()
                AuditEventService.record(
                    db,
                    client_id=client.id,
                    event_type="client.created",
                    actor="api",
                    entity_type="client",
                    entity_id=client.id,
                    details={"email": client.email, "initial_mandate_version": 1},
                )
        except IntegrityError as error:
            db.rollback()
            exists = db.scalar(select(Client.id).where(Client.email == str(payload.email)))
            if exists is not None:
                raise DuplicateEmailError(str(payload.email)) from error
            raise
        return client

    @staticmethod
    def get(db: Session, client_id: int) -> Client | None:
        return db.scalar(
            select(Client).options(selectinload(Client.mandates)).where(Client.id == client_id)
        )

    @staticmethod
    def list(db: Session, *, offset: int, limit: int) -> tuple[list[Client], int]:
        statement = select(Client).order_by(Client.id).offset(offset).limit(limit)
        clients = list(db.scalars(statement).all())
        total = db.scalar(select(func.count()).select_from(Client)) or 0
        return clients, total
