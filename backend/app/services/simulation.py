import random
from decimal import Decimal
from time import perf_counter

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.domain import (
    Asset,
    CashBalance,
    Client,
    Holding,
    SimulationMonth,
    SimulationRun,
    ComplianceDecision,
    AuditEvent,
    Order,
)
from app.schemas.optimization import OptimizationRequest
from app.schemas.execution import OrderCreateRequest
from app.services.execution import ExecutionService
from app.services.optimization import OptimizationRecommendationService


class SimulationService:
    @staticmethod
    def create_and_run(
        db: Session,
        *,
        name: str,
        seed: int,
        months: int,
        fee_bps: Decimal,
        slippage_bps: Decimal,
        crash_month: int | None,
        volatility_month: int | None,
    ) -> SimulationRun:
        rng = random.Random(seed)
        existing_count = len(list(db.scalars(select(Client).order_by(Client.id)).all()))
        if existing_count < 50:
            from app.seed import ASSETS, FIRST_NAMES, LAST_NAMES, RISK_PROFILES
            from app.models.domain import AssetClass, InvestmentMandate, RiskProfile, utc_now

            existing_symbols = set(db.scalars(select(Asset.symbol)).all())
            for symbol, name, asset_class, sector in ASSETS:
                if symbol not in existing_symbols:
                    db.add(
                        Asset(
                            symbol=symbol,
                            name=name,
                            asset_class=asset_class,
                            sector=sector,
                            issuer=f"Synthetic Issuer {symbol}",
                            currency="USD",
                            is_active=True,
                            current_price=Decimal("100"),
                        )
                    )

            existing_emails = set(db.scalars(select(Client.email)).all())
            index = existing_count
            while len(list(db.scalars(select(Client).order_by(Client.id)).all())) < 50:
                number = index + 1
                email = f"client{number:03d}@example.com"
                if email not in existing_emails:
                    capital_rng = random.Random(seed + index)
                    client = Client(
                        name=f"{FIRST_NAMES[index % len(FIRST_NAMES)]} {LAST_NAMES[index % len(LAST_NAMES)]} {number:03d}",
                        email=email,
                        initial_capital=Decimal(capital_rng.randrange(25_000, 2_500_001)).quantize(Decimal("0.01")),
                        currency="USD",
                    )
                    db.add(client)
                    db.flush()
                    minimum_equity = Decimal("0.10") + Decimal(index % 20) / Decimal("100")
                    maximum_equity = min(minimum_equity + Decimal("0.35"), Decimal("0.90"))
                    client.mandates.append(
                        InvestmentMandate(
                            version=1,
                            risk_profile=list(RISK_PROFILES)[index % len(RISK_PROFILES)],
                            investment_objective=f"Synthetic objective for client {number:03d}",
                            investment_horizon_months=24 + (index % 10) * 12,
                            minimum_equity=minimum_equity,
                            maximum_equity=maximum_equity,
                            maximum_single_asset_weight=Decimal("0.05") + Decimal(index % 6) / Decimal("100"),
                            maximum_sector_weight=Decimal("0.25") + Decimal(index % 5) / Decimal("100"),
                            maximum_drawdown_limit=Decimal("0.10") + Decimal(index % 6) / Decimal("100"),
                            liquidity_requirement=Decimal("0.02") + Decimal(index % 5) / Decimal("100"),
                            permitted_asset_classes=[AssetClass.EQUITY, AssetClass.FIXED_INCOME, AssetClass.CASH],
                            restricted_assets=[ASSETS[(index + 3) % len(ASSETS)][0]] if index % 10 == 0 else [],
                            effective_at=utc_now(),
                        )
                    )
                    db.add(
                        CashBalance(
                            client_id=client.id,
                            currency="USD",
                            balance=client.initial_capital,
                        )
                    )
                index += 1
            db.flush()
        run = SimulationRun(
            name=name,
            seed=seed,
            months=months,
            client_count=50,
            status="running",
            scenario_config={
                "synthetic": True,
                "crash_month": crash_month,
                "volatility_month": volatility_month,
                "fee_bps": str(fee_bps),
                "slippage_bps": str(slippage_bps),
            },
            summary={},
        )
        db.add(run)
        db.flush()

        start = perf_counter()
        clients = list(db.scalars(select(Client).order_by(Client.id).limit(50)).all())
        assets = list(db.scalars(select(Asset).where(Asset.is_active.is_(True)).order_by(Asset.symbol)).all())
        total_fees = Decimal("0")
        total_slippage = Decimal("0")
        total_executed = 0
        compliance_violations = 0
        rejected_trades = 0
        skipped_missing_prices = 0
        duplicate_executions = 0
        failed_client_months = 0
        reconciliation_failures = 0
        seen_order_keys: set[str] = set()

        for month in range(1, months + 1):
            volatility = Decimal("2") if volatility_month == month else Decimal("1")
            for asset in assets:
                if month == 12 and crash_month == month:
                    factor = Decimal("-0.20")
                else:
                    factor = Decimal(str(rng.uniform(-0.012, 0.012) * float(volatility)))
                old_price = asset.current_price or Decimal("100")
                if old_price <= 0:
                    skipped_missing_prices += 1
                    continue
                asset.current_price = max(
                    (old_price * (Decimal("1") + factor)).quantize(Decimal("0.00000001")),
                    Decimal("0.00000001"),
                )
            db.flush()

            for client_index, client in enumerate(clients):
                mandate = client.mandates[0] if client.mandates else None
                if mandate is None:
                    failed_client_months += 1
                    continue

                cash = db.scalar(
                    select(CashBalance).where(
                        CashBalance.client_id == client.id,
                        CashBalance.currency == client.currency,
                    )
                )
                if cash is None:
                    cash = CashBalance(
                        client_id=client.id,
                        currency=client.currency,
                        balance=client.initial_capital,
                    )
                    db.add(cash)
                    db.flush()

                response = None
                if month in (1, 12, 24):
                    try:
                        response = OptimizationRecommendationService.recommend(
                            db,
                            client_id=client.id,
                            payload=OptimizationRequest(
                                market_snapshot_id="deterministic-fixture-v1",
                                maximum_turnover=None,
                                transaction_cost_bps=fee_bps,
                            ),
                        )
                    except Exception:
                        response = None

                if response is None:
                    holdings_value = sum(
                        (
                            holding.quantity * holding.asset.current_price
                            for holding in db.scalars(
                                select(Holding).where(Holding.client_id == client.id)
                            ).all()
                            if holding.asset is not None
                        ),
                        Decimal("0"),
                    )
                    cash = db.scalar(
                        select(CashBalance).where(
                            CashBalance.client_id == client.id,
                            CashBalance.currency == client.currency,
                        )
                    )
                    cash_balance = cash.balance if cash is not None else Decimal("0")
                    db.add(
                        SimulationMonth(
                            run_id=run.id,
                            client_id=client.id,
                            month_number=month,
                            holdings_value=holdings_value.quantize(Decimal("0.00000001")),
                            cash_balance=cash_balance.quantize(Decimal("0.00000001")),
                            portfolio_value=(holdings_value + cash_balance).quantize(Decimal("0.00000001")),
                            fees_paid=Decimal("0"),
                            slippage_paid=Decimal("0"),
                            executed_trades=0,
                            compliance_violations=0,
                            details={"synthetic_market": True, "optimizer_called": False},
                        )
                    )
                    continue

                holdings_value = sum(
                    (
                        holding.quantity * holding.asset.current_price
                        for holding in db.scalars(
                            select(Holding).where(Holding.client_id == client.id)
                        ).all()
                        if holding.asset is not None
                    ),
                    Decimal("0"),
                )
                fees_month = Decimal("0")
                slippage_month = Decimal("0")
                trades = 0

                for target in response["target_weights"]:
                    difference = Decimal(str(target["weight_difference"]))
                    if abs(difference) < Decimal("0.02"):
                        continue
                    asset = db.scalar(select(Asset).where(Asset.symbol == target["symbol"]))
                    if asset is None:
                        continue
                    side = "buy" if difference > 0 else "sell"
                    portfolio_value = holdings_value + cash.balance
                    quantity = (abs(difference) * portfolio_value / asset.current_price).quantize(
                        Decimal("0.00000001")
                    )
                    if quantity <= 0:
                        continue
                    try:
                        idempotency_key = f"sim-{seed}-{run.id}-{month}-{client.id}-{asset.symbol}"
                        if idempotency_key in seen_order_keys:
                            duplicate_executions += 1
                            continue
                        seen_order_keys.add(idempotency_key)
                        result = ExecutionService.create_and_execute(
                            db,
                            client_id=client.id,
                            payload=OrderCreateRequest(
                                asset_symbol=asset.symbol,
                                side=side,
                                order_type="market",
                                quantity=quantity,
                                idempotency_key=idempotency_key,
                                mandate_version=mandate.version,
                                transaction_fee_bps=fee_bps,
                                slippage_bps=slippage_bps,
                            ),
                        )
                        if result["status"] == "filled":
                            trades += 1
                            fees_month += result["fees"]
                            slippage_month += quantity * asset.current_price * slippage_bps / Decimal("10000")
                        else:
                            rejected_trades += 1
                    except Exception:
                        rejected_trades += 1

                total_fees += fees_month
                total_slippage += slippage_month
                total_executed += trades

                holdings_value = sum(
                    (
                        holding.quantity * holding.asset.current_price
                        for holding in db.scalars(
                            select(Holding).where(Holding.client_id == client.id)
                        ).all()
                        if holding.asset is not None
                    ),
                    Decimal("0"),
                )
                cash = db.scalar(
                    select(CashBalance).where(
                        CashBalance.client_id == client.id,
                        CashBalance.currency == client.currency,
                    )
                )
                cash_balance = cash.balance if cash is not None else Decimal("0")
                db.add(
                    SimulationMonth(
                        run_id=run.id,
                        client_id=client.id,
                        month_number=month,
                        holdings_value=holdings_value.quantize(Decimal("0.00000001")),
                        cash_balance=cash_balance.quantize(Decimal("0.00000001")),
                        portfolio_value=(holdings_value + cash_balance).quantize(Decimal("0.00000001")),
                        fees_paid=fees_month,
                        slippage_paid=slippage_month,
                        executed_trades=trades,
                        compliance_violations=0,
                        details={
                            "synthetic_market": True,
                            "crash_month": crash_month,
                            "volatility_month": volatility_month,
                        },
                    )
                )

        reconciliation_failures = sum(
            1
            for month_row in db.scalars(
                select(SimulationMonth).where(SimulationMonth.run_id == run.id)
            ).all()
            if abs(
                month_row.portfolio_value
                - (month_row.holdings_value + month_row.cash_balance)
            ) > Decimal("0.00000001")
        )

        run.status = "completed"
        run.completed_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        elapsed = perf_counter() - start
        run_order_prefix = f"sim-{seed}-{run.id}-"
        filled_orders = [
            order
            for order in db.scalars(
                select(Order).where(Order.idempotency_key.startswith(run_order_prefix))
            ).all()
            if order.status.value == "filled"
        ]
        executed_compliance_violations = 0
        unsuitable_executed_trades = 0
        for order in filled_orders:
            asset = db.get(Asset, order.asset_id)
            if asset is None:
                unsuitable_executed_trades += 1
                executed_compliance_violations += 1
                continue
            side_value = str(getattr(order.side, "value", order.side))
            entity_id = f"{asset.symbol}:{side_value}:{order.quantity}"
            decisions = list(
                db.scalars(
                    select(ComplianceDecision)
                    .where(
                        ComplianceDecision.client_id == order.client_id,
                        ComplianceDecision.entity_id == entity_id,
                    )
                    .order_by(ComplianceDecision.created_at.desc())
                ).all()
            )
            if not decisions or decisions[0].decision != "approve":
                unsuitable_executed_trades += 1
                executed_compliance_violations += 1
        negative_cash_incidents = db.scalar(
            select(func.count()).select_from(CashBalance).where(CashBalance.balance < 0)
        ) or 0
        run.summary = {
            "synthetic": True,
            "months": months,
            "client_count": len(clients),
            "executed_trades": total_executed,
            "executed_compliance_violations": executed_compliance_violations,
            "unsuitable_executed_trades": unsuitable_executed_trades,
            "duplicate_executions": duplicate_executions,
            "negative_cash_incidents": negative_cash_incidents,
            "failed_client_months": failed_client_months,
            "reconciliation_failures": reconciliation_failures,
            "rejected_unsuitable_trades": rejected_trades,
            "total_fees": str(total_fees),
            "total_slippage": str(total_slippage),
            "skipped_missing_prices": skipped_missing_prices,
            "runtime_seconds": round(elapsed, 6),
        }
        db.commit()
        return run
