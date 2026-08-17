import numpy as np
import pandas as pd

from beta_than_average.models.conditional_walk_forward import ConditionalWalkForwardConfig
from beta_than_average.models.leaf_ridge_walk_forward import (
    LeafTreeConfig,
    run_leaf_ridge_walk_forward,
)
from beta_than_average.models.ridge_walk_forward import RidgeExperimentConfig


def _model_config() -> RidgeExperimentConfig:
    return RidgeExperimentConfig(
        experiment_id="synthetic",
        status="frozen",
        features=("liquidity", "volatility", "signal"),
        target="target",
        realized_return="return",
        alpha_grid=(0.1, 1.0),
        fit_intercept=True,
        cross_sectional_clip=5.0,
        train_periods=6,
        validation_periods=3,
        test_periods=2,
        step_periods=2,
        embargo_periods=1,
        expanding=True,
        minimum_assets_per_ic=20,
        tail_fraction=0.1,
        gross_exposure=1.0,
        cost_bps=(10.0,),
        central_cost_bps=10.0,
    )


def _panel() -> pd.DataFrame:
    rng = np.random.default_rng(17)
    rows = []
    for date_index, date in enumerate(
        pd.date_range("2020-01-31", periods=18, freq="ME", tz="UTC")
    ):
        for asset in range(32):
            liquidity = float(asset)
            volatility = float(asset % 16)
            signal = rng.normal()
            leaf_sign = 1.0 if (asset < 16) == (asset % 16 < 8) else -1.0
            target = leaf_sign * signal + rng.normal(scale=0.01)
            rows.append(
                {
                    "symbol": f"S{asset:02d}",
                    "sector": "Synthetic",
                    "decision_date": date,
                    "execution_date": date + pd.Timedelta(days=1),
                    "label_end_date": date + pd.offsets.MonthEnd(1),
                    "eligible_at_decision": True,
                    "usable_for_training": True,
                    "liquidity": liquidity + date_index * 1e-6,
                    "volatility": volatility,
                    "signal": signal,
                    "target": target,
                    "return": target,
                }
            )
    return pd.DataFrame(rows)


def test_walk_forward_fits_one_ridge_for_each_leaf() -> None:
    result = run_leaf_ridge_walk_forward(
        _panel(),
        _model_config(),
        ConditionalWalkForwardConfig(
            train_periods=6,
            selection_periods=2,
            calibration_periods=3,
            test_periods=2,
            step_periods=2,
            embargo_periods=1,
        ),
        LeafTreeConfig(
            root_feature="liquidity",
            child_feature="volatility",
            minimum_assets_per_leaf_month=8,
        ),
    )

    per_fold = result.folds.groupby(["fold", "model_scope"]).size().unstack()
    assert (per_fold["global"] == 1).all()
    assert (per_fold["leaf"] == 4).all()
    assert result.test_predictions["leaf"].nunique() == 4
    assert result.test_predictions["leaf_score"].notna().all()
    assert not result.test_predictions.duplicated(["symbol", "decision_date"]).any()
    grouped_mean = result.test_predictions.groupby(["decision_date", "leaf"])[
        "leaf_score_z"
    ].mean()
    assert np.allclose(grouped_mean, 0.0, atol=1e-12)
