from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import Asset, Client, Holding, InvestmentMandate
from app.schemas.compliance import RiskAnalysisResponse


class RiskService:
    @staticmethod
    def analyze(
        db: Session,
        *,
        client_id: int,
        expected_return: Decimal | None = None,
        expected_volatility: Decimal | None = None,
        turnover: Decimal | None = None,
    ) -> RiskAnalysisResponse | None:
        client = db.get(Client, client_id)
        if client is None:
            return None
        mandate = db.scalar(
            select(InvestmentMandate)
            .where(InvestmentMandate.client_id == client_id)
            .order_by(InvestmentMandate.version.desc())
            .limit(1)
        )
        if mandate is None:
            return RiskAnalysisResponse(
                client_id=client.id,
                mandate_version=0,
                portfolio_value=client.initial_capital,
                equity_weight=Decimal("0"),
                cash_weight=Decimal("0"),
                largest_asset_weight=Decimal("0"),
                largest_sector_weight=Decimal("0"),
                drawdown_limit=Decimal("0"),
                estimated_drawdown=Decimal("0"),
                expected_return=expected_return,
                expected_volatility=expected_volatility,
                risk_profile="unknown",
                compliant=False,
                reasons=["Missing investment mandate"],
            )

        holdings = db.scalars(select(Holding).where(Holding.client_id == client_id)).all()
        portfolio_value = sum(
            (
                holding.quantity * holding.asset.current_price
                for holding in holdings
                if holding.asset is not None
            ),
            Decimal("0"),
        ) or client.initial_capital

        equity_value = Decimal("0")
        cash_value = Decimal("0")
        sector_values: dict[str, Decimal] = {}
        asset_weights: list[Decimal] = []
        for holding in holdings:
            if holding.asset is None:
                continue
            value = holding.quantity * holding.asset.current_price
            asset_weights.append(value / portfolio_value)
            sector = holding.asset.sector or "Unclassified"
            sector_values[sector] = sector_values.get(sector, Decimal("0")) + value
            asset_class = str(getattr(holding.asset.asset_class, "value", holding.asset.asset_class)).lower()
            if asset_class == "equity":
                equity_value += value
            if asset_class == "cash":
                cash_value += value

        equity_weight = equity_value / portfolio_value
        cash_weight = cash_value / portfolio_value
        largest_asset_weight = max(asset_weights, default=Decimal("0"))
        largest_sector_weight = (
            max(sector_values.values(), default=Decimal("0")) / portfolio_value
        )
        estimated_drawdown = Decimal("0")
        reasons: list[str] = []
        if equity_weight < mandate.minimum_equity:
            reasons.append("Equity allocation below mandate minimum")
        if equity_weight > mandate.maximum_equity:
            reasons.append("Equity allocation above mandate maximum")
        if largest_asset_weight > mandate.maximum_single_asset_weight:
            reasons.append("Single-asset concentration exceeds mandate")
        if largest_sector_weight > mandate.maximum_sector_weight:
            reasons.append("Sector concentration exceeds mandate")
        if cash_weight < mandate.liquidity_requirement:
            reasons.append("Cash/liquidity allocation below mandate minimum")
        if turnover is not None and turnover < 0:
            reasons.append("Turnover cannot be negative")

        return RiskAnalysisResponse(
            client_id=client.id,
            mandate_version=mandate.version,
            portfolio_value=portfolio_value,
            equity_weight=equity_weight,
            cash_weight=cash_weight,
            largest_asset_weight=largest_asset_weight,
            largest_sector_weight=largest_sector_weight,
            drawdown_limit=mandate.maximum_drawdown_limit,
            estimated_drawdown=estimated_drawdown,
            expected_return=expected_return,
            expected_volatility=expected_volatility,
            risk_profile=str(getattr(mandate.risk_profile, "value", mandate.risk_profile)).lower(),
            compliant=not reasons,
            reasons=reasons,
        )
