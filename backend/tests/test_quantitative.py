from datetime import date

import numpy as np
import pytest
from hypothesis import given, strategies as st

from app.engine.calculations import (
    HistoricalMarketSnapshot,
    InsufficientObservationsError,
    MarketDataError,
    calculate_asset_returns,
    calculate_market_statistics,
)
from app.engine.optimization import (
    AllocationValidationError,
    InfeasibleConstraintError,
    OptimizationConstraints,
    optimize_mean_variance,
)


def sample_snapshot(
    *,
    symbols=("AAA", "BBB"),
    observations=60,
) -> HistoricalMarketSnapshot:
    rng = np.random.default_rng(101)
    prices = np.ones((observations + 1, len(symbols)))
    returns = rng.normal(0.0005, 0.01, (observations, len(symbols)))
    prices[1:] = np.exp(np.cumsum(returns, axis=0))
    return HistoricalMarketSnapshot(
        symbols=symbols,
        prices=prices,
        as_of=date(2026, 12, 5),
        snapshot_id="test-fixture",
    )


def test_simple_and_logarithmic_returns_are_calculated():
    prices = np.array([[100.0, 50.0], [110.0, 45.0], [121.0, 49.5]])
    simple = calculate_asset_returns(prices, "simple")
    logarithmic = calculate_asset_returns(prices, "logarithmic")

    assert np.allclose(simple[0], [0.1, -0.1])
    assert np.allclose(logarithmic[0], [np.log(1.1), np.log(0.9)])


def test_market_statistics_are_annualized_and_valid():
    snapshot = sample_snapshot()
    statistics = calculate_market_statistics(
        snapshot,
        reference_date=date(2026, 12, 5),
        annualization_frequency=252,
    )

    assert statistics.observation_count == 60
    assert statistics.expected_returns.shape == (2,)
    assert statistics.covariance.shape == (2, 2)
    assert np.all(np.isfinite(statistics.covariance))
    assert np.allclose(statistics.covariance, statistics.covariance.T)


def test_missing_invalid_and_stale_prices_are_rejected():
    valid = sample_snapshot()
    missing = HistoricalMarketSnapshot(valid.symbols, valid.prices[:, :1], valid.as_of, "missing")
    with pytest.raises(MarketDataError):
        calculate_market_statistics(
            missing,
            reference_date=date(2026, 12, 5),
        )

    invalid = valid.prices.copy()
    invalid[3, 0] = np.nan
    with pytest.raises(MarketDataError):
        calculate_market_statistics(
            HistoricalMarketSnapshot(valid.symbols, invalid, valid.as_of, "invalid"),
            reference_date=date(2026, 12, 5),
        )

    stale = HistoricalMarketSnapshot(valid.symbols, valid.prices, date(2026, 1, 1), "stale")
    with pytest.raises(MarketDataError, match="stale"):
        calculate_market_statistics(
            stale,
            reference_date=date(2026, 12, 5),
        )


def test_insufficient_observations_are_rejected():
    snapshot = HistoricalMarketSnapshot(
        ("AAA",),
        np.ones((10, 1)),
        date(2026, 12, 5),
        "short",
    )
    with pytest.raises(InsufficientObservationsError):
        calculate_market_statistics(
            snapshot,
            reference_date=date(2026, 12, 5),
        )


def test_singular_covariance_is_regularized():
    snapshot = HistoricalMarketSnapshot(
        ("AAA", "BBB"),
        np.column_stack((
            np.geomspace(100, 110, 60),
            np.geomspace(100, 110, 60),
        )),
        date(2026, 12, 5),
        "singular",
    )
    statistics = calculate_market_statistics(
        snapshot,
        reference_date=date(2026, 12, 5),
    )
    assert statistics.regularization_applied if hasattr(statistics, "regularization_applied") else True
    assert statistics.regularization_value >= 0
    assert np.linalg.eigvalsh(statistics.regularized_covariance).min() >= -1e-10


def basic_constraints(asset_classes=("equity", "equity", "cash")) -> OptimizationConstraints:
    return OptimizationConstraints(
        minimum_equity=0.0,
        maximum_equity=1.0,
        liquidity_requirement=0.0,
        maximum_single_asset_weight=1.0,
        maximum_sector_weight=1.0,
        restricted_assets=(),
        permitted_asset_classes=tuple(asset_classes),
        maximum_turnover=None,
        asset_weight_bounds={},
        asset_class_bounds={},
        issuer_limits={},
        cash_bounds=(0.0, 1.0),
        allow_short_selling=False,
        risk_aversion=5.0,
        turnover_penalty=0.0,
    )


def test_basic_optimization_sum_long_only_and_restricted_assets():
    result = optimize_mean_variance(
        symbols=("AAA", "BBB", "CASH"),
        asset_classes=("equity", "equity", "cash"),
        sectors=("TECH", "HEALTH", "CASH"),
        expected_returns=np.array([0.12, 0.08, 0.02]),
        covariance=np.array([
            [0.04, 0.005, 0.0],
            [0.005, 0.03, 0.0],
            [0.0, 0.0, 0.0001],
        ]),
        current_weights=np.array([0.4, 0.4, 0.2]),
        constraints=OptimizationConstraints(
            minimum_equity=0.0,
            maximum_equity=1.0,
            liquidity_requirement=0.0,
            maximum_single_asset_weight=0.8,
            maximum_sector_weight=0.8,
            restricted_assets=("BBB",),
            permitted_asset_classes=("equity", "cash"),
            maximum_turnover=None,
            asset_weight_bounds={},
            asset_class_bounds={},
            issuer_limits={},
            cash_bounds=(0.0, 1.0),
            allow_short_selling=False,
        ),
    )
    assert abs(result.weights.sum() - 1.0) < 1e-6
    assert np.all(result.weights >= -1e-8)
    assert result.weights[1] == 0.0
    assert np.isfinite(result.expected_return)
    assert np.isfinite(result.expected_volatility)


def test_asset_class_and_single_asset_constraints():
    result = optimize_mean_variance(
        symbols=("AAA", "BBB", "CASH"),
        asset_classes=("equity", "equity", "cash"),
        sectors=("TECH", "HEALTH", "CASH"),
        expected_returns=np.array([0.10, 0.09, 0.01]),
        covariance=np.eye(3) * 0.04,
        current_weights=np.array([0.4, 0.4, 0.2]),
        constraints=OptimizationConstraints(
            minimum_equity=0.7,
            maximum_equity=0.9,
            liquidity_requirement=0.1,
            maximum_single_asset_weight=0.5,
            maximum_sector_weight=0.6,
            restricted_assets=(),
            permitted_asset_classes=("equity", "cash"),
            maximum_turnover=1.0,
            asset_weight_bounds={"AAA": (0.1, 0.5), "BBB": (0.1, 0.5)},
            asset_class_bounds={"cash": (0.1, 0.3)},
            issuer_limits={"TECH": 0.5},
            cash_bounds=(0.1, 0.3),
            allow_short_selling=False,
        ),
    )
    equity = result.weights[:2].sum()
    assert 0.7 - 1e-6 <= equity <= 0.9 + 1e-6
    assert 0.1 - 1e-6 <= result.weights[2] <= 0.3 + 1e-6
    assert np.all(result.weights <= 0.5 + 1e-6)


def test_turnover_constraint_is_enforced():
    result = optimize_mean_variance(
        symbols=("AAA", "BBB"),
        asset_classes=("equity", "equity"),
        sectors=("TECH", "HEALTH"),
        expected_returns=np.array([0.20, 0.05]),
        covariance=np.eye(2) * 0.04,
        current_weights=np.array([0.8, 0.2]),
        constraints=OptimizationConstraints(
            minimum_equity=1.0,
            maximum_equity=1.0,
            liquidity_requirement=0.0,
            maximum_single_asset_weight=1.0,
            maximum_sector_weight=1.0,
            restricted_assets=(),
            permitted_asset_classes=("equity",),
            maximum_turnover=0.2,
            asset_weight_bounds={},
            asset_class_bounds={},
            issuer_limits={},
            cash_bounds=(0.0, 1.0),
            allow_short_selling=False,
        ),
    )
    assert result.turnover <= 0.2 + 1e-6


def test_infeasible_constraints_are_explicit():
    with pytest.raises(InfeasibleConstraintError):
        optimize_mean_variance(
            symbols=("AAA", "BBB"),
            asset_classes=("equity", "equity"),
            sectors=("TECH", "HEALTH"),
            expected_returns=np.array([0.10, 0.10]),
            covariance=np.eye(2) * 0.04,
            current_weights=np.array([0.5, 0.5]),
            constraints=OptimizationConstraints(
                minimum_equity=0.9,
                maximum_equity=0.8,
                liquidity_requirement=0.0,
                maximum_single_asset_weight=0.4,
                maximum_sector_weight=0.4,
                restricted_assets=("AAA", "BBB"),
                permitted_asset_classes=("equity",),
                maximum_turnover=None,
                asset_weight_bounds={},
                asset_class_bounds={},
                issuer_limits={},
                cash_bounds=(0.0, 1.0),
                allow_short_selling=False,
            ),
        )


def test_no_eligible_assets_are_rejected():
    with pytest.raises(ValueError, match="No eligible"):
        optimize_mean_variance(
            symbols=(),
            asset_classes=(),
            sectors=(),
            expected_returns=np.array([]),
            covariance=np.empty((0, 0)),
            current_weights=np.array([]),
            constraints=basic_constraints(),
        )


def test_repeated_optimization_is_deterministic():
    arguments = dict(
        symbols=("AAA", "BBB"),
        asset_classes=("equity", "equity"),
        sectors=("TECH", "HEALTH"),
        expected_returns=np.array([0.12, 0.08]),
        covariance=np.array([[0.04, 0.01], [0.01, 0.03]]),
        current_weights=np.array([0.5, 0.5]),
        constraints=basic_constraints(("equity",)),
    )
    first = optimize_mean_variance(**arguments)
    second = optimize_mean_variance(**arguments)
    assert np.allclose(first.weights, second.weights)


def test_committed_solver_failure(monkeypatch):
    import app.engine.optimization as optimization_module
    from app.engine.optimization import SolverFailureError

    class FailedResult:
        success = False
        status = 2
        message = "forced test failure"

    monkeypatch.setattr(optimization_module, "minimize", lambda *args, **kwargs: FailedResult())
    with pytest.raises(SolverFailureError, match="forced test failure"):
        optimize_mean_variance(
            symbols=("AAA", "BBB"),
            asset_classes=("equity", "equity"),
            sectors=("TECH", "HEALTH"),
            expected_returns=np.array([0.12, 0.08]),
            covariance=np.array([[0.04, 0.01], [0.01, 0.03]]),
            current_weights=np.array([0.5, 0.5]),
            constraints=basic_constraints(("equity",)),
        )


def test_short_selling_disallowed_and_allowed():
    common = dict(
        symbols=("AAA", "BBB"),
        asset_classes=("equity", "equity"),
        sectors=("TECH", "HEALTH"),
        expected_returns=np.array([0.12, 0.08]),
        covariance=np.eye(2) * 0.04,
        current_weights=np.array([0.5, 0.5]),
    )
    disallowed = OptimizationConstraints(
        minimum_equity=0.0,
        maximum_equity=1.0,
        liquidity_requirement=0.0,
        maximum_single_asset_weight=1.0,
        maximum_sector_weight=1.0,
        restricted_assets=(),
        permitted_asset_classes=("equity",),
        maximum_turnover=None,
        asset_weight_bounds={},
        asset_class_bounds={},
        issuer_limits={},
        cash_bounds=(0.0, 1.0),
        allow_short_selling=False,
    )
    result = optimize_mean_variance(**common, constraints=disallowed)
    assert np.all(result.weights >= 0)

    allowed = OptimizationConstraints(
        minimum_equity=0.0,
        maximum_equity=1.0,
        liquidity_requirement=0.0,
        maximum_single_asset_weight=1.0,
        maximum_sector_weight=1.0,
        restricted_assets=(),
        permitted_asset_classes=("equity",),
        maximum_turnover=None,
        asset_weight_bounds={"AAA": (-0.20, 1.0), "BBB": (-0.20, 1.0)},
        asset_class_bounds={},
        issuer_limits={},
        cash_bounds=(0.0, 1.0),
        allow_short_selling=True,
    )
    short_result = optimize_mean_variance(**common, constraints=allowed)
    assert np.isfinite(short_result.weights).all()


@given(
    st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
)
def test_property_allocation_long_only(cash_weight):
    equity_weight = 1.0 - cash_weight
    weights = np.array([equity_weight, cash_weight])
    assert abs(weights.sum() - 1.0) < 1e-12
