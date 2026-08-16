from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from mosaico.config.schemas import (
    DiagnosticExperimentConfig,
    FixedRegionExperimentConfig,
    load_diagnostic_config,
)
from mosaico.validation.diagnostics import RidgeDiagnosticSuite


def test_feature_ablation_runs_the_six_frozen_variants(
    fixed_region_config: FixedRegionExperimentConfig,
    synthetic_model_panel: pd.DataFrame,
) -> None:
    loaded = load_diagnostic_config("configs/E120_ridge_diagnostics.yaml")
    config = replace(
        loaded,
        base=fixed_region_config.base,
        fixed_regions=fixed_region_config,
    )
    result = RidgeDiagnosticSuite(config).run_feature_ablations(synthetic_model_panel)
    expected = {
        "momentum",
        "volatility",
        "liquidity",
        "momentum_volatility",
        "momentum_liquidity",
        "all_features",
    }
    assert set(result.summary["variant"]) == expected
    assert set(result.monthly_returns["variant"]) == expected
    months_per_variant = result.monthly_returns.groupby("variant")["decision_date"].nunique()
    assert months_per_variant.nunique() == 1


def test_between_within_decomposition_distinguishes_group_level_signal(
    fixed_region_config: FixedRegionExperimentConfig,
) -> None:
    loaded = load_diagnostic_config("configs/E120_ridge_diagnostics.yaml")
    config: DiagnosticExperimentConfig = replace(
        loaded,
        base=fixed_region_config.base,
        fixed_regions=fixed_region_config,
    )
    rows: list[dict[str, object]] = []
    group_settings = [
        (-1.0, -1.0, -3.0),
        (-1.0, 1.0, -1.0),
        (1.0, -1.0, 1.0),
        (1.0, 1.0, 3.0),
    ]
    decision = pd.Timestamp("2024-01-31")
    for group_index, (liquidity, volatility, level) in enumerate(group_settings):
        for within_rank in range(5):
            rows.append(
                {
                    "decision_date": decision,
                    "asset": f"G{group_index}A{within_rank}",
                    "score": level + within_rank * 0.01,
                    "target_residual_return": level - within_rank * 0.01,
                    "realized_return": level - within_rank * 0.01,
                    "log_median_traded_value_63d": liquidity,
                    "volatility_63d": volatility,
                }
            )
    frame = pd.DataFrame(rows)
    predictions = frame.drop(
        columns=["log_median_traded_value_63d", "volatility_63d"]
    )
    panel = frame.loc[
        :, ["decision_date", "asset", "log_median_traded_value_63d", "volatility_63d"]
    ]
    period, _ = RidgeDiagnosticSuite(config).decompose_between_within(predictions, panel)
    assert np.isclose(period.loc[0, "between_group_ic"], 1.0)
    assert period.loc[0, "within_residual_ic"] < 0


def test_price_discontinuity_audit_only_flags_events_during_holding_period(
    fixed_region_config: FixedRegionExperimentConfig,
) -> None:
    loaded = load_diagnostic_config("configs/E120_ridge_diagnostics.yaml")
    config = replace(
        loaded,
        base=fixed_region_config.base,
        fixed_regions=fixed_region_config,
    )
    panel = pd.DataFrame(
        {
            "decision_date": [pd.Timestamp("2024-01-31")],
            "asset": ["TEST3.SA"],
            "execution_date": [pd.Timestamp("2024-02-01")],
            "label_end_date": [pd.Timestamp("2024-03-01")],
        }
    )
    weights = pd.DataFrame(
        {
            "strategy": ["candidate"],
            "decision_date": [pd.Timestamp("2024-01-31")],
            "asset": ["TEST3.SA"],
            "weight": [0.5],
        }
    )
    discontinuities = pd.DataFrame(
        {
            "date": [pd.Timestamp("2024-02-15"), pd.Timestamp("2024-03-15")],
            "asset": ["TEST3.SA", "TEST3.SA"],
            "daily_close_return": [-0.5, 0.5],
            "overnight_gap": [-0.5, 0.5],
            "cache_file": ["TEST3_SA.csv", "TEST3_SA.csv"],
        }
    )
    result = RidgeDiagnosticSuite(config).audit_held_price_discontinuities(
        panel, weights, discontinuities
    )
    assert result["date"].tolist() == [pd.Timestamp("2024-02-15")]
