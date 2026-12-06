from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.domain import (
    Asset,
    AuditEvent,
    CashBalance,
    Client,
    Holding,
    Order,
    OrderStatus,
    OptimizationRecommendation,
    Transaction,
)
from app.schemas.execution import OrderCreateRequest
from app.schemas.compliance import TradeProposal
from app.services.compliance import ComplianceService


class ExecutionValidationError(ValueError):
    pass


class DuplicateOrderError(ExecutionValidationError):
    pass


class ExecutionService:
    @staticmethod
    def create_and_execute(
        db: Session,
        *,
        client_id: int,
        payload: OrderCreateRequest,
    ) -> dict:
        duplicate = db.scalar(
            select(Order.id).where(Order.idempotency_key == payload.idempotency_key)
        )
        if duplicate is not None:
            raise DuplicateOrderError("An order with this idempotency key already exists")

        client = db.get(Client, client_id)
        if client is None:
            raise ExecutionValidationError("Client not found")
        asset = db.scalar(
            select(Asset).where(Asset.symbol == payload.asset_symbol.upper())
        )
        if asset is None or not asset.is_active:
            raise ExecutionValidationError("Asset does not exist or is inactive")

        if payload.optimization_recommendation_id is not None:
            recommendation = db.get(
                OptimizationRecommendation,
                payload.optimization_recommendation_id,
            )
            if (
                recommendation is None
                or recommendation.client_id != client_id
                or recommendation.mandate_version != payload.mandate_version
            ):
                raise ExecutionValidationError(
                    "Optimization recommendation is invalid or stale"
                )
            latest_recommendation = db.scalar(
                select(OptimizationRecommendation)
                .where(OptimizationRecommendation.client_id == client_id)
                .order_by(
                    OptimizationRecommendation.mandate_version.desc(),
                    OptimizationRecommendation.created_at.desc(),
                    OptimizationRecommendation.id.desc(),
                )
                .limit(1)
            )
            if latest_recommendation is None or latest_recommendation.id != recommendation.id:
                raise ExecutionValidationError(
                    "Optimization recommendation is stale; a newer recommendation exists"
                )

        limit_price = payload.limit_price
        market_price = asset.current_price
        if market_price <= 0:
            raise ExecutionValidationError("Asset has no valid market price")
        if asset.price_updated_at is not None:
            stale_after = timedelta(days=7)
            price_updated_at = asset.price_updated_at
            if price_updated_at.tzinfo is None:
                price_updated_at = price_updated_at.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) - price_updated_at > stale_after:
                raise ExecutionValidationError("Asset market price is stale")
        if limit_price is not None and limit_price <= 0:
            raise ExecutionValidationError("Limit price must be positive")
        if payload.side == "buy" and payload.order_type == "limit":
            if limit_price is not None and limit_price < market_price:
                raise ExecutionValidationError("Buy limit price is below current market price")
        if payload.side == "sell" and payload.order_type == "limit":
            if limit_price is not None and limit_price > market_price:
                raise ExecutionValidationError("Sell limit price is above current market price")

        proposal = TradeProposal(
            asset_symbol=asset.symbol,
            side=payload.side,
            quantity=payload.quantity,
            limit_price=payload.limit_price,
            mandate_version=payload.mandate_version,
            optimization_recommendation_id=payload.optimization_recommendation_id,
        )
        compliance = ComplianceService.validate_trade(
            db,
            client_id=client_id,
            proposal=proposal,
            commit=False,
        )
        if compliance.decision != "approve":
            return ExecutionService._create_rejected_order(
                db,
                client_id,
                asset,
                payload,
                compliance.reasons,
            )

        slippage = Decimal("1") + (
            payload.slippage_bps
            / Decimal("10000")
            * (Decimal("1") if payload.side == "buy" else Decimal("-1"))
        )
        fill_price = (limit_price or market_price) * slippage
        fill_price = max(fill_price, Decimal("0"))
        gross_value = payload.quantity * fill_price
        fees = (gross_value * payload.transaction_fee_bps / Decimal("10000")).quantize(
            Decimal("0.00000001")
        )

        cash = db.scalar(
            select(CashBalance).where(
                CashBalance.client_id == client_id,
                CashBalance.currency == client.currency,
            )
        )
        if cash is None:
            cash = CashBalance(
                client_id=client_id,
                currency=client.currency,
                balance=Decimal("0"),
            )
            db.add(cash)
            db.flush()

        holding = db.scalar(
            select(Holding).where(
                Holding.client_id == client_id,
                Holding.asset_id == asset.id,
            )
        )

        if payload.side == "buy":
            required = gross_value + fees
            if cash.balance < required:
                return ExecutionService._create_rejected_order(
                    db,
                    client_id,
                    asset,
                    payload,
                    ["Insufficient cash balance"],
                    cash,
                )
            cash.balance -= required
            if holding is None:
                holding = Holding(
                    client_id=client_id,
                    asset_id=asset.id,
                    quantity=payload.quantity,
                    average_cost=fill_price,
                )
                db.add(holding)
            else:
                old_cost = holding.quantity * holding.average_cost
                new_quantity = holding.quantity + payload.quantity
                holding.quantity = new_quantity
                holding.average_cost = (old_cost + gross_value) / new_quantity
        else:
            if holding is None or holding.quantity < payload.quantity:
                return ExecutionService._create_rejected_order(
                    db,
                    client_id,
                    asset,
                    payload,
                    ["Insufficient holdings"],
                    cash,
                )
            remaining = holding.quantity - payload.quantity
            if remaining == 0:
                db.delete(holding)
            else:
                holding.quantity = remaining
            cash.balance += gross_value - fees

        order = Order(
            client_id=client_id,
            asset_id=asset.id,
            side=payload.side,
            order_type=payload.order_type,
            quantity=payload.quantity,
            limit_price=limit_price,
            status=OrderStatus.FILLED,
            idempotency_key=payload.idempotency_key,
            approved_mandate_version=payload.mandate_version,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
            filled_quantity=payload.quantity,
            average_fill_price=fill_price,
            fees=fees,
        )
        db.add(order)
        db.flush()

        transaction = Transaction(
            client_id=client_id,
            order_id=order.id,
            asset_id=asset.id,
            transaction_type=payload.side,
            quantity=payload.quantity,
            price=fill_price,
            fees=fees,
            total_amount=gross_value + (fees if payload.side == "buy" else -fees),
        )
        db.add(transaction)
        db.flush()
        db.add(
            AuditEvent(
                client_id=client_id,
                event_type="order.executed",
                actor="simulated_execution_engine",
                entity_type="order",
                entity_id=str(order.id),
                details={
                    "side": payload.side,
                    "symbol": asset.symbol,
                    "quantity": str(payload.quantity),
                    "fill_price": str(fill_price),
                    "fees": str(fees),
                },
            )
        )
        try:
            db.commit()
        except IntegrityError as error:
            db.rollback()
            raise DuplicateOrderError(
                "An order with this idempotency key was executed concurrently"
            ) from error
        return {
            "order_id": order.id,
            "status": order.status.value,
            "filled_quantity": order.filled_quantity,
            "average_fill_price": order.average_fill_price,
            "fees": fees,
            "compliance_decision": "approve",
            "reasons": [],
            "transaction_ids": [transaction.id],
            "created_at": order.created_at,
        }

    @staticmethod
    def _create_rejected_order(
        db: Session,
        client_id: int,
        asset: Asset,
        payload: OrderCreateRequest,
        reasons: list[str],
        cash: CashBalance | None = None,
    ) -> dict:
        order = Order(
            client_id=client_id,
            asset_id=asset.id,
            side=payload.side,
            order_type=payload.order_type,
            quantity=payload.quantity,
            limit_price=payload.limit_price,
            status=OrderStatus.REJECTED,
            idempotency_key=payload.idempotency_key,
            approved_mandate_version=payload.mandate_version,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        db.add(order)
        db.flush()
        db.add(
            AuditEvent(
                client_id=client_id,
                event_type="order.rejected",
                actor="simulated_execution_engine",
                entity_type="order",
                entity_id=str(order.id),
                details={"reasons": reasons, "symbol": asset.symbol},
            )
        )
        db.commit()
        return {
            "order_id": order.id,
            "status": "rejected",
            "filled_quantity": Decimal("0"),
            "average_fill_price": None,
            "fees": Decimal("0"),
            "compliance_decision": "reject",
            "reasons": reasons,
            "transaction_ids": [],
            "created_at": order.created_at,
        }
