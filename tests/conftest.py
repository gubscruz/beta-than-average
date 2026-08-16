from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mosaico.config.schemas import (
    ExperimentConfig,
    FixedRegionExperimentConfig,
    PortfolioExperimentConfig,
    RandomLeavesExperimentConfig,
    ShallowTreeExperimentConfig,
    load_config,
    load_fixed_region_config,
    load_portfolio_experiment_config,
    load_random_leaves_config,
    load_shallow_tree_config,
)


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
def fixed_region_config(small_config: ExperimentConfig) -> FixedRegionExperimentConfig:
    loaded = load_fixed_region_config(Path("configs/E200_fixed_regions.yaml"))
    return replace(
        loaded,
        base=replace(
            small_config,
            walk_forward=replace(
                small_config.walk_forward,
                train_months=18,
                validation_months=6,
            ),
        ),
        regions=replace(
            loaded.regions,
            minimum_assets_per_group=4,
            minimum_periods=3,
            shrinkage_strength=2.0,
            minimum_eligible_assets=4,
        ),
    )


@pytest.fixture
def shallow_tree_config(small_config: ExperimentConfig) -> ShallowTreeExperimentConfig:
    loaded = load_shallow_tree_config(Path("configs/E300_shallow_tree.yaml"))
    return replace(
        loaded,
        base=replace(
            small_config,
            walk_forward=replace(
                small_config.walk_forward,
                train_months=18,
                validation_months=6,
            ),
        ),
        tree=replace(
            loaded.tree,
            inner_min_train_months=12,
            min_samples_leaf_fraction=0.20,
            minimum_assets_per_group=4,
            minimum_periods=3,
            shrinkage_strength=2.0,
            minimum_eligible_assets=4,
        ),
    )


@pytest.fixture
def random_leaves_config(
    shallow_tree_config: ShallowTreeExperimentConfig,
) -> RandomLeavesExperimentConfig:
    loaded = load_random_leaves_config(Path("configs/E320_random_leaves.yaml"))
    return replace(
        loaded,
        tree_experiment=shallow_tree_config,
        random_leaves=replace(
            loaded.random_leaves,
            simulations=4,
            parallel_jobs=1,
        ),
    )


@pytest.fixture
def portfolio_experiment_config(
    shallow_tree_config: ShallowTreeExperimentConfig,
) -> PortfolioExperimentConfig:
    loaded = load_portfolio_experiment_config(
        Path("configs/E400_420_portfolio_construction.yaml")
    )
    return replace(
        loaded,
        tree_experiment=shallow_tree_config,
        portfolio_construction=replace(
            loaded.portfolio_construction,
            covariance_lookback_months=12,
            covariance_minimum_observations=6,
            maximum_leaf_gross_exposure=2.0,
            maximum_leaf_gross_exposure_levels=(2.0,),
            turnover_limit_levels=(4.0,),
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


@pytest.fixture
def synthetic_model_panel() -> pd.DataFrame:
    rng = np.random.default_rng(2026)
    dates = pd.date_range("2015-01-31", periods=48, freq="ME")
    rows: list[dict[str, object]] = []
    for decision in dates:
        for asset_index in range(30):
            momentum = rng.normal()
            volatility = rng.normal()
            liquidity = rng.normal()
            target = 0.025 * momentum - 0.01 * volatility + rng.normal(0, 0.015)
            rows.append(
                {
                    "decision_date": decision,
                    "asset": f"A{asset_index:02d}",
                    "information_cutoff": decision,
                    "source_max_timestamp": decision,
                    "execution_date": decision + pd.Timedelta(days=1),
                    "label_end_date": decision
                    + pd.offsets.MonthEnd(1)
                    + pd.Timedelta(days=1),
                    "volatility_63d": volatility,
                    "beta_252d": 0.65 + asset_index * 0.02,
                    "residual_momentum_12_1": momentum,
                    "log_median_traded_value_63d": liquidity,
                    "target_residual_return": target,
                    "realized_return": target + rng.normal(0, 0.005),
                    "realized_market_return": 0.0,
                }
            )
    return pd.DataFrame(rows)
