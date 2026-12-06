from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import (
    Asset,
    AuditEvent,
    Client,
    ComplianceDecision,
    Holding,
    InvestmentMandate,
    CashBalance,
)
from app.schemas.compliance import TradeProposal


class ComplianceService:
    @staticmethod
    def _value(value: object) -> str:
        return str(getattr(value, "value", value)).lower()

    @classmethod
    def validate_trade(
        cls,
        db: Session,
        *,
        client_id: int,
        proposal: TradeProposal,
        recompute_turnover: bool = True,
        commit: bool = True,
    ) -> ComplianceDecision:
        client = db.get(Client, client_id)
        reasons: list[str] = []
        details: dict[str, Any] = {}
        if client is None:
            reasons.append("Client not found")
            return cls._save(
                db,
                client_id,
                0,
                proposal,
                "reject",
                reasons,
                details,
                commit=commit,
            )

        mandate = db.scalar(
            select(InvestmentMandate)
            .where(InvestmentMandate.client_id == client_id)
            .order_by(InvestmentMandate.version.desc())
            .limit(1)
        )
        if mandate is None:
            reasons.append("Missing investment mandate")
            return cls._save(
                db,
                client_id,
                0,
                proposal,
                "reject",
                reasons,
                details,
                commit=commit,
            )
        if proposal.mandate_version != mandate.version:
            reasons.append(
                f"Stale mandate version: proposal={proposal.mandate_version}, latest={mandate.version}"
            )

        asset = db.scalar(select(Asset).where(Asset.symbol == proposal.asset_symbol.upper()))
        if asset is None or not asset.is_active:
            reasons.append("Asset does not exist or is inactive")
        else:
            symbol = asset.symbol.upper()
            asset_class = cls._value(asset.asset_class)
            permitted = {
                cls._value(item)
                for item in (mandate.permitted_asset_classes or [])
            }
            if symbol in {str(item).upper() for item in (mandate.restricted_assets or [])}:
                reasons.append("Restricted asset")
            if asset_class not in permitted:
                reasons.append(f"Asset class '{asset_class}' is not permitted")

            holdings = db.scalars(
                select(Holding).where(Holding.client_id == client_id)
            ).all()
            current_value = sum(
                (holding.quantity * holding.asset.current_price)
                for holding in holdings
                if holding.asset is not None
            )
            trade_price = proposal.limit_price or asset.current_price
            trade_value = proposal.quantity * trade_price
            portfolio_value = current_value or Decimal(str(client.initial_capital))

            if proposal.side == "sell":
                holding = next((item for item in holdings if item.asset_id == asset.id), None)
                if holding is None or holding.quantity < proposal.quantity:
                    reasons.append("Insufficient holdings for sell order")
            if proposal.side == "buy" and trade_price <= 0:
                reasons.append("Invalid buy price")

            details = {
                "symbol": symbol,
                "asset_class": asset_class,
                "sector": asset.sector,
                "issuer": asset.issuer,
                "trade_value": str(trade_value),
                "portfolio_value": str(portfolio_value),
            }

            existing_weight = Decimal("0")
            for holding in holdings:
                if holding.asset_id == asset.id:
                    existing_weight = (
                        holding.quantity * holding.asset.current_price
                    ) / portfolio_value
                    break
            post_quantity = (
                existing_weight * portfolio_value
                + (trade_value if proposal.side == "buy" else -trade_value)
            )
            post_asset_weight = post_quantity / portfolio_value
            if post_asset_weight < 0:
                reasons.append("Post-trade holding weight is negative")
            if post_asset_weight > mandate.maximum_single_asset_weight:
                reasons.append("Post-trade single-asset concentration exceeds mandate")

            sector_value = Decimal("0")
            for holding in holdings:
                if holding.asset is not None and holding.asset.sector == asset.sector:
                    sector_value += holding.quantity * holding.asset.current_price
            post_sector_weight = (
                sector_value + (trade_value if proposal.side == "buy" else -trade_value)
            ) / portfolio_value
            if post_sector_weight > mandate.maximum_sector_weight:
                reasons.append("Post-trade sector concentration exceeds mandate")

            cash_value = sum(
                holding.quantity * holding.asset.current_price
                for holding in holdings
                if holding.asset is not None and cls._value(holding.asset.asset_class) == "cash"
            )
            cash_balance = db.scalar(
                select(CashBalance).where(
                    CashBalance.client_id == client_id,
                    CashBalance.currency == client.currency,
                )
            )
            if cash_balance is not None:
                cash_value += cash_balance.balance
            if proposal.side == "buy" and cash_value - trade_value < portfolio_value * mandate.liquidity_requirement:
                reasons.append("Minimum cash/liquidity requirement would be violated")

        decision = "approve" if not reasons else "reject"
        return cls._save(
            db,
            client_id,
            mandate.version,
            proposal,
            decision,
            reasons,
            details,
            commit=commit,
        )

    @staticmethod
    def _save(
        db: Session,
        client_id: int,
        mandate_version: int,
        proposal: TradeProposal,
        decision: str,
        reasons: list[str],
        details: dict[str, Any],
        commit: bool = True,
    ) -> ComplianceDecision:
        record = ComplianceDecision(
            client_id=client_id,
            mandate_version=mandate_version,
            entity_type="trade",
            entity_id=f"{proposal.asset_symbol}:{proposal.side}:{proposal.quantity}",
            decision=decision,
            reasons=reasons,
            details=details,
        )
        db.add(record)
        db.flush()
        db.add(
            AuditEvent(
                client_id=client_id,
                event_type="compliance.decision",
                actor="compliance_engine",
                entity_type="compliance_decision",
                entity_id=str(record.id),
                details={
                    "decision": decision,
                    "mandate_version": mandate_version,
                    "reasons": reasons,
                },
            )
        )
        if commit:
            db.commit()
        return record
