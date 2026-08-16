from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from mosaico.config.schemas import ExperimentConfig
from mosaico.models.ridge import RidgeBenchmarkBacktester
from mosaico.validation.metrics import performance_table


def _synthetic_model_panel(config: ExperimentConfig) -> pd.DataFrame:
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
                    "label_end_date": decision + pd.offsets.MonthEnd(1) + pd.Timedelta(days=1),
                    "volatility_63d": volatility,
                    "residual_momentum_12_1": momentum,
                    "log_median_traded_value_63d": liquidity,
                    "target_residual_return": target,
                    "realized_return": target + rng.normal(0, 0.005),
                }
            )
    return pd.DataFrame(rows)


def test_ridge_benchmark_produces_neutral_equal_weight_tails(
    small_config: ExperimentConfig,
) -> None:
    config = replace(
        small_config,
        walk_forward=replace(
            small_config.walk_forward,
            train_months=18,
            validation_months=6,
        ),
    )
    result = RidgeBenchmarkBacktester(config).run(_synthetic_model_panel(config))
    grouped = result.weights.groupby("decision_date")["weight"]
    assert np.allclose(grouped.sum().to_numpy(), 0.0)
    assert np.allclose(grouped.apply(lambda value: value.abs().sum()).to_numpy(), 2.0)
    assert result.monthly_returns["ic_spearman"].mean() > 0.5
    metrics = performance_table(result.monthly_returns)
    assert {"D10-D1 bruto", "D10-D1 líquido"} == set(metrics.index)
