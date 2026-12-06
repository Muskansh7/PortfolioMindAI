from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.domain import Client, Holding, utc_now
from app.schemas.domain import (
    HoldingResponse,
    PortfolioCurrencyTotals,
    PortfolioResponse,
)


class PortfolioService:
    @staticmethod
    def get(db: Session, client_id: int) -> PortfolioResponse | None:
        client = db.get(Client, client_id)
        if client is None:
            return None

        holdings = db.scalars(
            select(Holding)
            .options(joinedload(Holding.asset))
            .where(Holding.client_id == client_id)
            .order_by(Holding.id)
        ).all()
        totals: dict[str, dict[str, Decimal]] = defaultdict(
            lambda: {
                "total_market_value": Decimal("0"),
                "total_cost_basis": Decimal("0"),
                "unrealized_pnl": Decimal("0"),
            }
        )
        holding_responses = []
        for holding in holdings:
            asset = holding.asset
            market_value = holding.quantity * asset.current_price
            cost_basis = holding.quantity * holding.average_cost
            totals[asset.currency]["total_market_value"] += market_value
            totals[asset.currency]["total_cost_basis"] += cost_basis
            totals[asset.currency]["unrealized_pnl"] += market_value - cost_basis
            holding_responses.append(
                HoldingResponse(
                    id=holding.id,
                    asset_id=asset.id,
                    symbol=asset.symbol,
                    name=asset.name,
                    asset_class=asset.asset_class,
                    sector=asset.sector,
                    currency=asset.currency,
                    quantity=holding.quantity,
                    average_cost=holding.average_cost,
                    current_price=asset.current_price,
                    market_value=market_value,
                    cost_basis=cost_basis,
                    updated_at=holding.updated_at,
                )
            )
        return PortfolioResponse(
            client_id=client.id,
            currency=client.currency,
            holdings=holding_responses,
            totals_by_currency={
                currency: PortfolioCurrencyTotals(**amounts)
                for currency, amounts in totals.items()
            },
            as_of=utc_now(),
        )
