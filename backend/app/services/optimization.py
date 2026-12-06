from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.calculations import (
    InsufficientObservationsError,
    MarketDataError,
    calculate_market_statistics,
)
from app.engine.market_data import (
    FIXTURE_AS_OF,
    FIXTURE_SNAPSHOT_ID,
    create_fixture_for_assets,
)
from app.engine.optimization import (
    AllocationValidationError,
    InfeasibleConstraintError,
    OptimizationConstraints,
    SolverFailureError,
    optimize_mean_variance,
)
from app.models.domain import (
    Asset,
    Client,
    Holding,
    InvestmentMandate,
    OptimizationRecommendation,
)
from app.schemas.optimization import OptimizationRequest
from app.services.audit import AuditEventService
from app.services.mandates import MandateService


RISK_AVERSION_BY_PROFILE = {
    "conservative": 10.0,
    "moderate": 7.0,
    "balanced": 5.0,
    "growth": 3.0,
    "aggressive": 2.0,
}


class OptimizationValidationError(ValueError):
    pass


class OptimizationRecommendationService:
    @staticmethod
    def _enum_value(value: object) -> str:
        return str(getattr(value, "value", value)).lower()

    @staticmethod
    def recommend(
        db: Session,
        *,
        client_id: int,
        payload: OptimizationRequest,
    ) -> dict:
        client = db.get(Client, client_id)
        if client is None:
            raise OptimizationValidationError("Client not found")

        mandate = MandateService.get_current(db, client_id)
        if mandate is None:
            raise OptimizationValidationError("Client has no investment mandate")

        missing_mandate_fields = [
            field
            for field in (
                mandate.risk_profile,
                mandate.investment_objective,
                mandate.investment_horizon_months,
                mandate.minimum_equity,
                mandate.maximum_equity,
                mandate.maximum_single_asset_weight,
                mandate.maximum_sector_weight,
                mandate.maximum_drawdown_limit,
                mandate.liquidity_requirement,
                mandate.permitted_asset_classes,
                mandate.restricted_assets,
                mandate.effective_at,
            )
            if field is None
        ]
        if missing_mandate_fields:
            raise OptimizationValidationError(
                "Investment mandate is incomplete; it must include all equity, concentration, "
                "liquidity, permitted-class, and restricted-asset fields"
            )
        if not mandate.investment_objective.strip():
            raise OptimizationValidationError("Investment mandate objective is blank")
        if mandate.minimum_equity > mandate.maximum_equity:
            raise OptimizationValidationError(
                "Infeasible mandate: minimum equity exceeds maximum equity"
            )
        if mandate.maximum_single_asset_weight <= 0:
            raise OptimizationValidationError(
                "Infeasible mandate: maximum single-asset weight must be positive"
            )
        if mandate.maximum_sector_weight <= 0:
            raise OptimizationValidationError(
                "Infeasible mandate: maximum sector weight must be positive"
            )

        assets = list(
            db.scalars(
                select(Asset)
                .where(Asset.is_active.is_(True))
                .order_by(Asset.symbol)
            ).all()
        )
        if not assets:
            raise OptimizationValidationError("No eligible active assets are available")
        if payload.market_snapshot_id != FIXTURE_SNAPSHOT_ID:
            raise MarketDataError(
                f"Unsupported market snapshot '{payload.market_snapshot_id}'. "
                f"Use '{FIXTURE_SNAPSHOT_ID}'."
            )

        permitted_asset_classes = {
            OptimizationRecommendationService._enum_value(asset_class)
            for asset_class in mandate.permitted_asset_classes
        }
        restricted_assets = {
            str(symbol).strip().upper()
            for symbol in mandate.restricted_assets
        }
        eligible_assets = [
            asset
            for asset in assets
            if OptimizationRecommendationService._enum_value(asset.asset_class)
            in permitted_asset_classes
            and asset.symbol.upper() not in restricted_assets
        ]
        if not eligible_assets:
            raise InfeasibleConstraintError(
                "No eligible assets remain after applying permitted asset classes "
                "and restricted-asset symbols"
            )

        fixture = create_fixture_for_assets(tuple(asset.symbol for asset in assets))
        if fixture.symbols != tuple(asset.symbol for asset in assets):
            raise MarketDataError("Market snapshot symbols do not match active assets")

        import numpy as np

        statistics = calculate_market_statistics(
            fixture,
            reference_date=FIXTURE_AS_OF,
            annualization_frequency=payload.annualization_frequency,
            return_method="simple",
            minimum_observations=30,
        )

        symbols = tuple(asset.symbol for asset in assets)
        asset_classes = tuple(
            OptimizationRecommendationService._enum_value(asset.asset_class)
            for asset in assets
        )
        sectors = tuple((asset.sector or "Unclassified").upper() for asset in assets)

        holdings = db.scalars(
            select(Holding).where(Holding.client_id == client_id)
        ).all()
        holding_values: dict[int, Decimal] = {
            holding.asset_id: holding.quantity * holding.asset.current_price
            for holding in holdings
            if holding.asset is not None
        }
        total_portfolio_value = sum(holding_values.values(), Decimal("0"))
        if total_portfolio_value <= 0:
            portfolio_value = client.initial_capital
        else:
            portfolio_value = total_portfolio_value

        asset_ids = {asset.id: index for index, asset in enumerate(assets)}
        current_weights = np.zeros(len(assets), dtype=float)
        if total_portfolio_value > 0:
            for holding_asset_id, value in holding_values.items():
                if holding_asset_id in asset_ids:
                    current_weights[asset_ids[holding_asset_id]] = float(value / total_portfolio_value)

        current_weight_total = float(np.sum(current_weights))
        if abs(current_weight_total - 1.0) > 1e-10:
            residual = 1.0 - current_weight_total
            if residual > 0:
                cash_indexes = [
                    index
                    for index, asset_class in enumerate(asset_classes)
                    if asset_class == "cash"
                ]
                if cash_indexes:
                    current_weights[cash_indexes[0]] += residual
                elif abs(residual) > 1e-10:
                    raise OptimizationValidationError(
                        "Current portfolio weight cannot be normalized because no cash asset "
                        "is available for the residual allocation"
                    )

        class_bounds = {
            str(key).lower(): (
                float(value.minimum),
                float(value.maximum),
            )
            for key, value in payload.asset_class_bounds.items()
        }
        asset_bounds = {
            str(key).upper(): (
                float(value.minimum),
                float(value.maximum),
            )
            for key, value in payload.asset_weight_bounds.items()
        }
        issuer_limits = {
            str(key).upper(): float(value)
            for key, value in payload.issuer_limits.items()
        }

        profile = OptimizationRecommendationService._enum_value(mandate.risk_profile)
        risk_aversion = (
            float(payload.risk_aversion)
            if payload.risk_aversion is not None
            else RISK_AVERSION_BY_PROFILE.get(profile, 5.0)
        )

        constraints = OptimizationConstraints(
            minimum_equity=float(mandate.minimum_equity),
            maximum_equity=float(mandate.maximum_equity),
            liquidity_requirement=float(mandate.liquidity_requirement),
            maximum_single_asset_weight=float(mandate.maximum_single_asset_weight),
            maximum_sector_weight=float(mandate.maximum_sector_weight),
            restricted_assets=tuple(sorted(restricted_assets)),
            permitted_asset_classes=tuple(sorted(permitted_asset_classes)),
            maximum_turnover=(
                float(payload.maximum_turnover)
                if payload.maximum_turnover is not None
                else None
            ),
            asset_weight_bounds=asset_bounds,
            asset_class_bounds=class_bounds,
            issuer_limits=issuer_limits,
            cash_bounds=(
                float(payload.cash_bounds.minimum),
                float(payload.cash_bounds.maximum),
            ),
            allow_short_selling=payload.allow_short_selling,
            risk_aversion=risk_aversion,
            turnover_penalty=float(payload.turnover_penalty),
            transaction_cost_bps=float(payload.transaction_cost_bps),
        )

        result = optimize_mean_variance(
            symbols=symbols,
            asset_classes=asset_classes,
            sectors=sectors,
            expected_returns=statistics.expected_returns,
            covariance=statistics.regularized_covariance,
            current_weights=current_weights,
            constraints=constraints,
            regularization_value=statistics.regularization_value,
        )

        target_weights = []
        total_trade_value = Decimal("0")
        for index, asset in enumerate(assets):
            current = Decimal(str(current_weights[index])).quantize(Decimal("0.000000000001"))
            target = Decimal(str(result.weights[index])).quantize(Decimal("0.000000000001"))
            difference = target - current
            trade_value = (abs(difference) * portfolio_value).quantize(Decimal("0.00000001"))
            total_trade_value += trade_value
            target_weights.append(
                {
                    "symbol": asset.symbol,
                    "asset_class": asset_classes[index],
                    "current_weight": current,
                    "target_weight": target,
                    "weight_difference": difference,
                    "estimated_trade_value": trade_value,
                }
            )

        cost_rate = Decimal(str(payload.transaction_cost_bps)) / Decimal("10000")
        estimated_cost = (total_trade_value * cost_rate).quantize(Decimal("0.00000001"))

        explanation = (
            f"Mean-variance recommendation using mandate version {mandate.version}, "
            f"{statistics.observation_count} historical observations, "
            f"{payload.annualization_frequency}-period annualization, and "
            f"{payload.market_snapshot_id}. "
            f"Hard restrictions include permitted asset classes, restricted symbols, "
            f"equity bounds, liquidity requirements, single-asset and sector limits. "
            f"Metrics are estimates from the historical fixture, not realized performance."
        )

        response = {
            "client_id": client.id,
            "mandate_version": mandate.version,
            "market_snapshot_id": payload.market_snapshot_id,
            "market_snapshot_as_of": datetime.combine(FIXTURE_AS_OF, datetime.min.time()).replace(
                tzinfo=timezone.utc
            ),
            "data_observations": statistics.observation_count,
            "annualization_frequency": payload.annualization_frequency,
            "target_weights": target_weights,
            "expected_return": Decimal(str(result.expected_return)).quantize(
                Decimal("0.000000000001")
            ),
            "expected_volatility": Decimal(str(result.expected_volatility)).quantize(
                Decimal("0.000000000001")
            ),
            "turnover": Decimal(str(result.turnover)).quantize(
                Decimal("0.000000000001")
            ),
            "estimated_transaction_cost": estimated_cost,
            "estimated_transaction_cost_bps": Decimal(str(payload.transaction_cost_bps)),
            "portfolio_value": portfolio_value,
            "solver_status": result.solver_status,
            "optimization_explanation": explanation,
            "regularization_applied": result.regularization_applied,
            "regularization_value": Decimal(str(result.regularization_value)).quantize(
                Decimal("0.000000000001")
            ),
        }

        serializable_target_weights = [
            {
                key: str(value) if isinstance(value, Decimal) else value
                for key, value in target.items()
            }
            for target in target_weights
        ]
        recommendation = db.scalar(
            select(OptimizationRecommendation).where(
                OptimizationRecommendation.client_id == client.id,
                OptimizationRecommendation.mandate_version == mandate.version,
                OptimizationRecommendation.market_snapshot_id
                == payload.market_snapshot_id,
            )
        )
        if recommendation is None:
            recommendation = OptimizationRecommendation(
                client_id=client.id,
                mandate_version=mandate.version,
                market_snapshot_id=payload.market_snapshot_id,
                target_weights=serializable_target_weights,
                expected_return=response["expected_return"],
                expected_volatility=response["expected_volatility"],
                turnover=response["turnover"],
                solver_status=result.solver_status,
                explanation=explanation,
            )
            db.add(recommendation)
            db.flush()
        else:
            recommendation.target_weights = serializable_target_weights
            recommendation.expected_return = response["expected_return"]
            recommendation.expected_volatility = response["expected_volatility"]
            recommendation.turnover = response["turnover"]
            recommendation.solver_status = result.solver_status
            recommendation.explanation = explanation
        response["optimization_recommendation_id"] = recommendation.id

        AuditEventService.record(
            db,
            client_id=client.id,
            event_type="portfolio.optimization_recommended",
            actor="api",
            entity_type="optimization",
            entity_id=f"{client.id}:{mandate.version}",
            details={
                "snapshot_id": payload.market_snapshot_id,
                "mandate_version": mandate.version,
                "solver_status": result.solver_status,
                "turnover": str(response["turnover"]),
            },
        )
        db.commit()
        return response
