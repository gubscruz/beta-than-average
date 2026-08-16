from pathlib import Path

import numpy as np
import pandas as pd

from beta_than_average.models.ridge_walk_forward import (
    RidgeExperimentConfig,
    load_ridge_experiment_config,
    run_ridge_walk_forward,
)


def _config() -> RidgeExperimentConfig:
    return RidgeExperimentConfig(
        experiment_id="synthetic",
        status="draft",
        features=("feature_one", "feature_two"),
        target="target",
        realized_return="realized_return",
        alpha_grid=(0.1, 1.0, 10.0),
        fit_intercept=True,
        cross_sectional_clip=5.0,
        train_periods=6,
        validation_periods=3,
        test_periods=2,
        step_periods=2,
        embargo_periods=1,
        expanding=True,
        minimum_assets_per_ic=30,
        tail_fraction=0.1,
        gross_exposure=1.0,
        cost_bps=(10.0,),
        central_cost_bps=10.0,
    )


def _panel() -> pd.DataFrame:
    rng = np.random.default_rng(7)
    dates = pd.date_range("2020-01-31", periods=15, freq="ME", tz="UTC")
    rows = []
    for month, decision_date in enumerate(dates):
        for asset in range(40):
            feature_one = asset / 40 + 0.05 * np.sin(month)
            feature_two = rng.normal()
            target = feature_one + 0.05 * feature_two + rng.normal(scale=0.02)
            rows.append(
                {
                    "symbol": f"S{asset:02d}",
                    "sector": "Synthetic",
                    "decision_date": decision_date,
                    "execution_date": decision_date + pd.Timedelta(days=1),
                    "label_end_date": decision_date + pd.offsets.MonthEnd(1),
                    "eligible_at_decision": True,
                    "label_available": True,
                    "usable_for_training": True,
                    "feature_one": feature_one,
                    "feature_two": feature_two,
                    "target": target,
                    "realized_return": target,
                }
            )
    return pd.DataFrame(rows)


def test_versioned_e100_configuration_loads() -> None:
    config = load_ridge_experiment_config(Path("configs/E100_ridge_global.toml"))

    assert config.experiment_id == "E100_ridge_global"
    assert config.train_periods == 60
    assert config.central_cost_bps == 10.0


def test_walk_forward_predicts_only_non_overlapping_test_roles() -> None:
    result = run_ridge_walk_forward(_panel(), _config())

    assert len(result.folds) == 2
    assert result.predictions["decision_date"].nunique() == 4
    assert not result.predictions.duplicated(["symbol", "decision_date"]).any()
    assert set(result.folds["selected_alpha"]).issubset(_config().alpha_grid)
    assert result.test_ic["ic"].notna().all()
    assert (result.test_ic["ic"] > 0.9).all()
    assert (result.folds["train_end"] < result.folds["validation_start"]).all()
    assert (result.folds["validation_end"] < result.folds["test_start"]).all()
