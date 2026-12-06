from dataclasses import dataclass
from datetime import date
from typing import Literal

import numpy as np


class MarketDataError(ValueError):
    pass


class InsufficientObservationsError(MarketDataError):
    pass


@dataclass(frozen=True)
class HistoricalMarketSnapshot:
    symbols: tuple[str, ...]
    prices: np.ndarray
    as_of: date
    snapshot_id: str
    stale_after_days: int = 7


@dataclass(frozen=True)
class MarketStatistics:
    simple_returns: np.ndarray
    logarithmic_returns: np.ndarray
    expected_returns: np.ndarray
    volatility: np.ndarray
    covariance: np.ndarray
    regularized_covariance: np.ndarray
    regularization_value: float
    observation_count: int


def validate_price_observations(
    snapshot: HistoricalMarketSnapshot,
    *,
    reference_date: date,
    minimum_observations: int = 30,
) -> None:
    if len(snapshot.symbols) == 0:
        raise MarketDataError("No eligible assets in the market-data snapshot")
    if snapshot.prices.ndim != 2:
        raise MarketDataError("Price observations must be a two-dimensional matrix")
    if snapshot.prices.shape[1] != len(snapshot.symbols):
        raise MarketDataError("Price matrix width does not match the asset symbols")
    if snapshot.prices.shape[0] < minimum_observations + 1:
        raise InsufficientObservationsError(
            f"At least {minimum_observations + 1} price observations are required"
        )
    if not np.all(np.isfinite(snapshot.prices)):
        raise MarketDataError("Price observations contain NaN or infinite values")
    if np.any(snapshot.prices <= 0):
        raise MarketDataError("Price observations must be strictly positive")

    stale_days = (reference_date - snapshot.as_of).days
    if stale_days > snapshot.stale_after_days:
        raise MarketDataError(
            f"Market snapshot is stale: as_of={snapshot.as_of.isoformat()}, "
            f"threshold={snapshot.stale_after_days} days"
        )


def calculate_asset_returns(
    prices: np.ndarray,
    method: Literal["simple", "logarithmic"] = "simple",
) -> np.ndarray:
    if prices.ndim != 2:
        raise MarketDataError("Price observations must be a two-dimensional matrix")
    if prices.shape[0] < 2:
        raise InsufficientObservationsError("At least two price observations are required")
    if not np.all(np.isfinite(prices)):
        raise MarketDataError("Price observations contain NaN or infinite values")
    if np.any(prices <= 0):
        raise MarketDataError("Price observations must be strictly positive")

    if method == "simple":
        return prices[1:] / prices[:-1] - 1.0
    if method == "logarithmic":
        return np.diff(np.log(prices), axis=0)
    raise ValueError("method must be 'simple' or 'logarithmic'")


def calculate_market_statistics(
    snapshot: HistoricalMarketSnapshot,
    *,
    reference_date: date,
    annualization_frequency: int = 252,
    return_method: Literal["simple", "logarithmic"] = "simple",
    minimum_observations: int = 30,
    regularization: float = 1e-8,
) -> MarketStatistics:
    if annualization_frequency <= 0:
        raise MarketDataError("annualization_frequency must be positive")
    validate_price_observations(
        snapshot,
        reference_date=reference_date,
        minimum_observations=minimum_observations,
    )

    simple_returns = calculate_asset_returns(snapshot.prices, "simple")
    logarithmic_returns = calculate_asset_returns(snapshot.prices, "logarithmic")
    returns = (
        simple_returns
        if return_method == "simple"
        else logarithmic_returns
    )

    expected_returns = np.mean(returns, axis=0) * annualization_frequency
    volatility = np.std(returns, axis=0, ddof=1) * np.sqrt(annualization_frequency)
    covariance = np.cov(returns, rowvar=False, ddof=1)
    if covariance.ndim == 0:
        covariance = np.array([[covariance]])
    covariance = (covariance + covariance.T) / 2.0
    covariance *= annualization_frequency

    if not np.all(np.isfinite(expected_returns)):
        raise MarketDataError("Annualized expected returns contain non-finite values")
    if not np.all(np.isfinite(volatility)):
        raise MarketDataError("Annualized volatility contains non-finite values")
    if not np.all(np.isfinite(covariance)):
        raise MarketDataError("Covariance matrix contains non-finite values")
    if np.any(covariance.diagonal() < -1e-10):
        raise MarketDataError("Covariance matrix has negative variances")

    eigenvalues = np.linalg.eigvalsh(covariance)
    regularization_value = 0.0
    regularized_covariance = covariance.copy()
    threshold = max(regularization, 1e-10)
    minimum_eigenvalue = float(np.min(eigenvalues))
    if minimum_eigenvalue < threshold:
        regularization_value = threshold - minimum_eigenvalue
        regularized_covariance = covariance + np.eye(covariance.shape[0]) * regularization_value
        regularized_covariance = (regularized_covariance + regularized_covariance.T) / 2.0

    if not np.allclose(regularized_covariance, regularized_covariance.T, atol=1e-10):
        raise MarketDataError("Covariance matrix is not symmetric")

    return MarketStatistics(
        simple_returns=simple_returns,
        logarithmic_returns=logarithmic_returns,
        expected_returns=expected_returns,
        volatility=volatility,
        covariance=covariance,
        regularized_covariance=regularized_covariance,
        regularization_value=regularization_value,
        observation_count=simple_returns.shape[0],
    )
