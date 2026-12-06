from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.domain import (
    AccountStatus,
    Asset,
    AuditEvent,
    Client,
    Order,
    OrderStatus,
    utc_now,
)
from app.schemas.domain import DashboardSummary


class QueryService:
    @staticmethod
    def dashboard(db: Session) -> DashboardSummary:
        capital_rows = db.execute(
            select(Client.currency, func.sum(Client.initial_capital)).group_by(Client.currency)
        )
        capital_by_currency = {
            currency: amount or Decimal("0") for currency, amount in capital_rows
        }
        return DashboardSummary(
            total_clients=db.scalar(select(func.count()).select_from(Client)) or 0,
            active_clients=db.scalar(
                select(func.count()).select_from(Client).where(
                    Client.account_status == AccountStatus.ACTIVE
                )
            ) or 0,
            active_assets=db.scalar(
                select(func.count()).select_from(Asset).where(Asset.is_active.is_(True))
            ) or 0,
            pending_orders=db.scalar(
                select(func.count()).select_from(Order).where(
                    Order.status == OrderStatus.PENDING
                )
            ) or 0,
            initial_capital_by_currency=capital_by_currency,
            as_of=utc_now(),
        )

    @staticmethod
    def list_orders(
        db: Session, *, offset: int, limit: int, client_id: int | None
    ) -> tuple[list[Order], int]:
        statement = select(Order)
        count_statement = select(func.count()).select_from(Order)
        if client_id is not None:
            statement = statement.where(Order.client_id == client_id)
            count_statement = count_statement.where(Order.client_id == client_id)
        orders = list(
            db.scalars(
                statement.order_by(Order.created_at.desc(), Order.id)
                .offset(offset)
                .limit(limit)
            ).all()
        )
        total = db.scalar(count_statement) or 0
        return orders, total

    @staticmethod
    def list_audit_events(
        db: Session, *, offset: int, limit: int, client_id: int | None
    ) -> tuple[list[AuditEvent], int]:
        statement = select(AuditEvent)
        count_statement = select(func.count()).select_from(AuditEvent)
        if client_id is not None:
            statement = statement.where(AuditEvent.client_id == client_id)
            count_statement = count_statement.where(AuditEvent.client_id == client_id)
        events = list(
            db.scalars(
                statement.order_by(AuditEvent.timestamp.desc(), AuditEvent.id.desc())
                .offset(offset)
                .limit(limit)
            ).all()
        )
        total = db.scalar(count_statement) or 0
        return events, total
