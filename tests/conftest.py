from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mosaico.config.schemas import ExperimentConfig, load_config


@pytest.fixture
def base_config() -> ExperimentConfig:
    return load_config(Path("configs/E000_contract.yaml"))


@pytest.fixture
def small_config(base_config: ExperimentConfig) -> ExperimentConfig:
    tickers = tuple(f"ASSET{index:02d}.SA" for index in range(15))
    return replace(
        base_config,
        data=replace(
            base_config.data,
            candidate_tickers=tickers,
            minimum_history_days=80,
            minimum_median_traded_value_brl=1_000.0,
            maximum_assets=15,
        ),
        features=replace(
            base_config.features,
            volatility_lookback_days=20,
            beta_lookback_days=60,
            momentum_lookback_days=60,
            momentum_skip_days=5,
            liquidity_lookback_days=20,
            minimum_cross_section=10,
        ),
        walk_forward=replace(
            base_config.walk_forward,
            train_months=12,
            validation_months=6,
        ),
    )


@pytest.fixture
def synthetic_prices(small_config: ExperimentConfig) -> pd.DataFrame:
    rng = np.random.default_rng(2026)
    dates = pd.bdate_range("2017-01-02", periods=1_100)
    market_returns = rng.normal(0.0002, 0.009, len(dates))
    market_close = 60_000 * np.cumprod(1 + market_returns)
    frames = [
        pd.DataFrame(
            {
                "date": dates,
                "asset": small_config.data.market_ticker,
                "open": market_close * (1 + rng.normal(0, 0.001, len(dates))),
                "high": market_close * 1.01,
                "low": market_close * 0.99,
                "close": market_close,
                "volume": 1_000_000.0,
            }
        )
    ]
    for index, ticker in enumerate(small_config.data.candidate_tickers):
        beta = 0.7 + index * 0.04
        returns = beta * market_returns + rng.normal(0.0001, 0.008, len(dates))
        close = (20 + index) * np.cumprod(1 + returns)
        frames.append(
            pd.DataFrame(
                {
                    "date": dates,
                    "asset": ticker,
                    "open": close * (1 + rng.normal(0, 0.001, len(dates))),
                    "high": close * 1.01,
                    "low": close * 0.99,
                    "close": close,
                    "volume": 500_000.0 + index * 20_000.0,
                }
            )
        )
    return pd.concat(frames, ignore_index=True).sort_values(["asset", "date"])
