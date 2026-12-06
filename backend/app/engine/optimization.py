from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, minimize


class OptimizationError(ValueError):
    pass


class InfeasibleConstraintError(OptimizationError):
    pass


class SolverFailureError(OptimizationError):
    pass


class AllocationValidationError(OptimizationError):
    pass


@dataclass(frozen=True)
class OptimizationConstraints:
    minimum_equity: float
    maximum_equity: float
    liquidity_requirement: float
    maximum_single_asset_weight: float
    maximum_sector_weight: float
    restricted_assets: tuple[str, ...]
    permitted_asset_classes: tuple[str, ...]
    maximum_turnover: float | None
    asset_weight_bounds: dict[str, tuple[float, float]]
    asset_class_bounds: dict[str, tuple[float, float]]
    issuer_limits: dict[str, float]
    cash_bounds: tuple[float, float]
    allow_short_selling: bool = False
    risk_aversion: float = 5.0
    turnover_penalty: float = 0.01
    transaction_cost_bps: float = 10.0


@dataclass(frozen=True)
class OptimizationResult:
    weights: np.ndarray
    expected_return: float
    expected_volatility: float
    turnover: float
    solver_status: str
    solver_message: str
    regularization_applied: bool
    regularization_value: float
    feasible: bool


def validate_optimization_inputs(
    expected_returns: np.ndarray,
    covariance: np.ndarray,
    symbols: tuple[str, ...],
) -> None:
    if len(symbols) == 0:
        raise OptimizationError("No eligible assets are available")
    if expected_returns.shape != (len(symbols),):
        raise OptimizationError("Expected-return vector shape does not match the assets")
    if covariance.shape != (len(symbols), len(symbols)):
        raise OptimizationError("Covariance matrix shape does not match the assets")
    if not np.all(np.isfinite(expected_returns)):
        raise OptimizationError("Expected returns contain NaN or infinite values")
    if not np.all(np.isfinite(covariance)):
        raise OptimizationError("Covariance matrix contains NaN or infinite values")
    if not np.allclose(covariance, covariance.T, atol=1e-10):
        raise OptimizationError("Covariance matrix must be symmetric")
    if np.any(np.linalg.eigvalsh(covariance) < -1e-8):
        raise OptimizationError("Covariance matrix must be positive semidefinite")


def optimize_mean_variance(
    *,
    symbols: tuple[str, ...],
    asset_classes: tuple[str, ...],
    sectors: tuple[str, ...],
    expected_returns: np.ndarray,
    covariance: np.ndarray,
    current_weights: np.ndarray,
    constraints: OptimizationConstraints,
    regularization_value: float = 0.0,
) -> OptimizationResult:
    validate_optimization_inputs(expected_returns, covariance, symbols)
    number_of_assets = len(symbols)
    if current_weights.shape != (number_of_assets,):
        raise OptimizationError("Current-weight vector shape does not match the assets")
    if not np.all(np.isfinite(current_weights)):
        raise OptimizationError("Current weights contain NaN or infinite values")

    restricted = {symbol.upper() for symbol in constraints.restricted_assets}
    permitted = {asset_class.lower() for asset_class in constraints.permitted_asset_classes}
    if not permitted:
        raise InfeasibleConstraintError("Mandate permits no asset classes")

    effective_asset_lower = np.zeros(number_of_assets)
    effective_asset_upper = np.ones(number_of_assets)
    if not constraints.allow_short_selling:
        effective_asset_upper[:] = np.where(
            np.asarray(asset_classes) == "cash",
            1.0,
            constraints.maximum_single_asset_weight,
        )
    else:
        effective_asset_lower[:] = -1.0
        effective_asset_upper[:] = constraints.maximum_single_asset_weight

    for index, symbol in enumerate(symbols):
        upper = (
            1.0
            if asset_classes[index].lower() == "cash"
            else constraints.maximum_single_asset_weight
        )
        lower = 0.0 if not constraints.allow_short_selling else -1.0
        if symbol.upper() in restricted or asset_classes[index].lower() not in permitted:
            upper = 0.0
            lower = 0.0
        if symbol.upper() in constraints.asset_weight_bounds:
            bound_lower, bound_upper = constraints.asset_weight_bounds[symbol.upper()]
            lower = max(lower, bound_lower)
            upper = min(upper, bound_upper)
        effective_asset_lower[index] = lower
        effective_asset_upper[index] = upper

    if np.any(effective_asset_lower > effective_asset_upper):
        raise InfeasibleConstraintError(
            "One or more asset minimum weights exceed their maximum weights"
        )

    variable_count = number_of_assets
    lower_bounds = effective_asset_lower
    upper_bounds = effective_asset_upper

    rows: list[np.ndarray] = []
    lower_constraints: list[float] = []
    upper_constraints: list[float] = []

    total_row = np.ones(variable_count)
    rows.append(total_row)
    lower_constraints.append(1.0)
    upper_constraints.append(1.0)

    equity_row = np.zeros(variable_count)
    for index, asset_class in enumerate(asset_classes):
        if asset_class.lower() == "equity":
            equity_row[index] = 1.0
    rows.append(equity_row)
    lower_constraints.append(constraints.minimum_equity)
    upper_constraints.append(constraints.maximum_equity)

    for asset_class_name in sorted(set(asset_class.lower() for asset_class in asset_classes)):
        class_row = np.zeros(variable_count)
        for index, asset_class in enumerate(asset_classes):
            if asset_class.lower() == asset_class_name:
                class_row[index] = 1.0
        minimum, maximum = 0.0, 1.0
        if asset_class_name in constraints.asset_class_bounds:
            minimum, maximum = constraints.asset_class_bounds[asset_class_name]
        if asset_class_name == "cash":
            minimum = max(minimum, constraints.cash_bounds[0])
            maximum = min(maximum, constraints.cash_bounds[1])
            minimum = max(minimum, constraints.liquidity_requirement)
        if asset_class_name not in permitted:
            minimum = 0.0
            maximum = 0.0
        rows.append(class_row)
        lower_constraints.append(minimum)
        upper_constraints.append(maximum)

    for sector_name in sorted(set(sector for sector in sectors if sector)):
        sector_row = np.zeros(variable_count)
        for index, sector in enumerate(sectors):
            if sector == sector_name:
                sector_row[index] = 1.0
        maximum = constraints.maximum_sector_weight
        if sector_name in constraints.issuer_limits:
            maximum = min(maximum, constraints.issuer_limits[sector_name])
        rows.append(sector_row)
        lower_constraints.append(0.0)
        upper_constraints.append(maximum)

    equality_rows: list[np.ndarray] = []
    equality_bounds: list[float] = []
    inequality_rows: list[np.ndarray] = []
    inequality_lower_bounds: list[float] = []
    inequality_upper_bounds: list[float] = []
    for row, lower, upper in zip(rows, lower_constraints, upper_constraints):
        if np.isfinite(lower) and np.isfinite(upper) and np.isclose(lower, upper, rtol=0.0, atol=1e-12):
            equality_rows.append(row)
            equality_bounds.append(lower)
        else:
            inequality_rows.append(row)
            inequality_lower_bounds.append(lower)
            inequality_upper_bounds.append(upper)

    solver_constraints = []
    if equality_rows:
        solver_constraints.append(
            LinearConstraint(
                np.vstack(equality_rows),
                np.asarray(equality_bounds),
                np.asarray(equality_bounds),
            )
        )
    if inequality_rows:
        solver_constraints.append(
            LinearConstraint(
                np.vstack(inequality_rows),
                np.asarray(inequality_lower_bounds),
                np.asarray(inequality_upper_bounds),
            )
        )

    # Rebuild core class and sector constraints explicitly to avoid auxiliary
    # turnover variables participating in the mandate preflight.
    core_inequality_rows = []
    core_inequality_bounds = []

    equity_row = np.zeros(number_of_assets)
    for index, asset_class in enumerate(asset_classes):
        if asset_class.lower() == "equity":
            equity_row[index] = 1.0
    core_inequality_rows.extend([equity_row, -equity_row])
    core_inequality_bounds.extend([
        constraints.maximum_equity,
        -constraints.minimum_equity,
    ])

    for asset_class_name in sorted(set(asset_class.lower() for asset_class in asset_classes)):
        class_row = np.zeros(number_of_assets)
        for index, asset_class in enumerate(asset_classes):
            if asset_class.lower() == asset_class_name:
                class_row[index] = 1.0
        minimum, maximum = 0.0, 1.0
        if asset_class_name in constraints.asset_class_bounds:
            minimum, maximum = constraints.asset_class_bounds[asset_class_name]
        if asset_class_name == "cash":
            minimum = max(minimum, constraints.cash_bounds[0])
            maximum = min(maximum, constraints.cash_bounds[1])
            minimum = max(minimum, constraints.liquidity_requirement)
        if asset_class_name not in permitted:
            minimum, maximum = 0.0, 0.0
        core_inequality_rows.extend([class_row, -class_row])
        core_inequality_bounds.extend([maximum, -minimum])

    for sector_name in sorted(set(sector for sector in sectors if sector)):
        sector_row = np.zeros(number_of_assets)
        for index, sector in enumerate(sectors):
            if sector == sector_name:
                sector_row[index] = 1.0
        maximum = constraints.maximum_sector_weight
        if sector_name in constraints.issuer_limits:
            maximum = min(maximum, constraints.issuer_limits[sector_name])
        core_inequality_rows.append(sector_row)
        core_inequality_bounds.append(maximum)

    feasibility = linprog(
        np.zeros(number_of_assets),
        A_ub=np.vstack(core_inequality_rows),
        b_ub=np.asarray(core_inequality_bounds),
        A_eq=np.ones((1, number_of_assets)),
        b_eq=np.array([1.0]),
        bounds=list(zip(effective_asset_lower, effective_asset_upper)),
        method="highs",
    )
    if not feasibility.success:
        raise InfeasibleConstraintError(
            f"Linear mandate constraints are infeasible: {feasibility.message}; "
            f"asset_lower={effective_asset_lower.tolist()}, "
            f"asset_upper={effective_asset_upper.tolist()}, "
            f"linear_rows={len(rows)}"
        )

    def objective(values: np.ndarray) -> float:
        weights = values
        variance_term = (
            constraints.risk_aversion / 2.0
        ) * float(weights @ covariance @ weights)
        return variance_term - float(expected_returns @ weights) + (
            constraints.turnover_penalty
            * float(np.sum(np.abs(weights - current_weights)))
        )

    def jacobian(values: np.ndarray) -> np.ndarray:
        weights = values
        gradient = (
            constraints.risk_aversion * (covariance @ weights)
            - expected_returns
        )
        differences = weights - current_weights
        gradient += constraints.turnover_penalty * np.sign(differences)
        gradient[np.abs(differences) < 1e-12] = 0.0
        return gradient

    initial = np.asarray(feasibility.x, dtype=float)
    if constraints.maximum_turnover is not None:
        solver_constraints.append(
            {
                "type": "ineq",
                "fun": lambda weights: constraints.maximum_turnover
                - float(np.sum(np.abs(weights - current_weights))),
            }
        )

    result = minimize(
        objective,
        initial,
        method="SLSQP",
        jac=jacobian,
        bounds=Bounds(lower_bounds, upper_bounds),
        constraints=tuple(solver_constraints),
        options={"ftol": 1e-10, "maxiter": 2000, "disp": False},
    )

    if not result.success:
        fallback = minimize(
            objective,
            initial,
            method="trust-constr",
            jac=jacobian,
            bounds=Bounds(lower_bounds, upper_bounds),
            constraints=tuple(solver_constraints),
            options={"maxiter": 5000, "gtol": 1e-9, "xtol": 1e-10, "barrier_tol": 1e-10},
        )
        if not fallback.success:
            raise SolverFailureError(
                f"Numerical solver failed: SLSQP status={result.status}, "
                f"message={result.message}; trust-constr status={fallback.status}, "
                f"message={fallback.message}"
            )
        result = fallback

    weights = np.asarray(result.x, dtype=float)
    weights[np.abs(weights) < 1e-10] = 0.0
    weights = weights / np.sum(weights) if abs(np.sum(weights) - 1.0) < 1e-6 else weights

    if not np.all(np.isfinite(weights)):
        raise SolverFailureError("Solver returned non-finite allocation weights")

    turnover = float(np.sum(np.abs(weights - current_weights)))
    expected_return = float(expected_returns @ weights)
    expected_volatility = float(np.sqrt(max(weights @ covariance @ weights, 0.0)))

    tolerance = 1e-6
    if abs(float(np.sum(weights)) - 1.0) > tolerance:
        raise AllocationValidationError("Final allocations do not sum to one")
    if not constraints.allow_short_selling and np.any(weights < -tolerance):
        raise AllocationValidationError("Final allocations violate long-only constraints")
    equity_weight = sum(
        weights[index]
        for index, asset_class in enumerate(asset_classes)
        if asset_class.lower() == "equity"
    )
    if equity_weight < constraints.minimum_equity - tolerance or equity_weight > constraints.maximum_equity + tolerance:
        raise AllocationValidationError("Final equity allocation is outside the mandate bounds")
    for index, symbol in enumerate(symbols):
        if symbol.upper() in restricted and abs(weights[index]) > tolerance:
            raise AllocationValidationError(f"{symbol} is restricted but received an allocation")
        if asset_classes[index].lower() not in permitted and abs(weights[index]) > tolerance:
            raise AllocationValidationError(
                f"{symbol} uses disallowed asset class {asset_classes[index]}"
            )
        lower, upper = effective_asset_lower[index], effective_asset_upper[index]
        if weights[index] < lower - tolerance or weights[index] > upper + tolerance:
            raise AllocationValidationError(
                f"{symbol} weight is outside its validated bounds"
            )
    for asset_class_name in sorted(set(asset_class.lower() for asset_class in asset_classes)):
        class_weight = sum(
            weights[index]
            for index, asset_class in enumerate(asset_classes)
            if asset_class.lower() == asset_class_name
        )
        minimum, maximum = 0.0, 1.0
        if asset_class_name in constraints.asset_class_bounds:
            minimum, maximum = constraints.asset_class_bounds[asset_class_name]
        if asset_class_name == "cash":
            minimum = max(minimum, constraints.cash_bounds[0], constraints.liquidity_requirement)
            maximum = min(maximum, constraints.cash_bounds[1])
        if asset_class_name not in permitted:
            minimum, maximum = 0.0, 0.0
        if class_weight < minimum - tolerance or class_weight > maximum + tolerance:
            raise AllocationValidationError(
                f"{asset_class_name} allocation is outside its mandate bounds"
            )
    for sector_name in sorted(set(sector for sector in sectors if sector)):
        sector_weight = sum(
            weights[index]
            for index, sector in enumerate(sectors)
            if sector == sector_name
        )
        maximum = constraints.maximum_sector_weight
        if sector_name in constraints.issuer_limits:
            maximum = min(maximum, constraints.issuer_limits[sector_name])
        if sector_weight > maximum + tolerance:
            raise AllocationValidationError(
                f"{sector_name} concentration exceeds its validated limit"
            )
    if constraints.maximum_turnover is not None and turnover > constraints.maximum_turnover + tolerance:
        raise AllocationValidationError("Final turnover exceeds the validated maximum")

    return OptimizationResult(
        weights=weights,
        expected_return=expected_return,
        expected_volatility=expected_volatility,
        turnover=turnover,
        solver_status="optimal",
        solver_message=str(result.message),
        regularization_applied=regularization_value > 0.0,
        regularization_value=regularization_value,
        feasible=True,
    )
