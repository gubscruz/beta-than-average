from pathlib import Path

import pandas as pd

from beta_than_average.experiments.e220 import (
    _strategy_summary,
    load_leaf_confidence_config,
)


def test_e220_configuration_freezes_leaf_ridge_and_icir_roles() -> None:
    config = load_leaf_confidence_config(Path("configs/E220_leaf_ridge_confidence.toml"))

    assert config.experiment_id == "E220_leaf_ridge_confidence"
    assert config.split.selection_periods == 11
    assert config.split.calibration_periods == 12
    assert config.expected_leaf_count == 4
    assert config.tree.minimum_assets_per_leaf_month == 8
    assert config.strategies == (
        "nested_global",
        "leaf_ridge",
        "leaf_ridge_confidence",
    )


def test_strategy_summary_keeps_ic_and_return_month_counts_separate() -> None:
    config = load_leaf_confidence_config(Path("configs/E220_leaf_ridge_confidence.toml"))
    portfolio = pd.DataFrame(
        {
            "strategy": ["nested_global"] * 7,
            "net_return_10bps": [0.01, -0.01, 0.02, 0.0, 0.01, -0.005, 0.004],
            "turnover": [1.0] * 7,
        }
    )
    strategy_ic = pd.DataFrame(
        {
            "strategy": ["nested_global"] * 6,
            "ic": [0.1, 0.2, -0.1, 0.3, 0.0, 0.1],
        }
    )

    summary = _strategy_summary(portfolio, strategy_ic, config)

    assert summary.loc[0, "ic_months"] == 6
    assert summary.loc[0, "return_months"] == 7
