from datetime import date

import numpy as np

from app.engine.calculations import HistoricalMarketSnapshot
from app.models.domain import Asset


FIXTURE_SNAPSHOT_ID = "deterministic-fixture-v1"
FIXTURE_AS_OF = date(2026, 12, 5)


def create_deterministic_fixture(
    symbols: tuple[str, ...],
) -> HistoricalMarketSnapshot:
    if not symbols:
        raise ValueError("symbols must not be empty")

    rng = np.random.default_rng(20260501)
    observations = 252
    number_of_assets = len(symbols)
    market_factors = rng.normal(0.00025, 0.006, observations)
    residual = rng.normal(0.0, 0.012, (observations, number_of_assets))

    if "SYN019" in symbols:
        cash_index = symbols.index("SYN019")
    else:
        cash_index = -1

    prices = np.empty((observations + 1, number_of_assets), dtype=float)
    prices[0] = 100.0
    for observation in range(observations):
        drift = market_factors[observation] + residual[observation]
        if cash_index >= 0:
            drift = drift.copy()
            drift[cash_index] = 0.00012 + rng.normal(0.0, 0.00005)
        drift = np.clip(drift, -0.35, 0.35)
        prices[observation + 1] = prices[observation] * (1.0 + drift)

    return HistoricalMarketSnapshot(
        symbols=symbols,
        prices=prices,
        as_of=FIXTURE_AS_OF,
        snapshot_id=FIXTURE_SNAPSHOT_ID,
    )


def create_fixture_for_assets(
    assets: list[Asset] | tuple[str, ...],
) -> HistoricalMarketSnapshot:
    if all(isinstance(asset, str) for asset in assets):
        symbols = tuple(assets)
    else:
        symbols = tuple(asset.symbol for asset in assets)
    return create_deterministic_fixture(symbols)
