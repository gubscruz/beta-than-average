import numpy as np
import pandas as pd

from beta_than_average.models.conditional_walk_forward import (
    ConditionalWalkForwardConfig,
    conditional_walk_forward_splits,
    run_conditional_ridge_walk_forward,
)
from beta_than_average.models.ridge_walk_forward import RidgeExperimentConfig


def _model_config() -> RidgeExperimentConfig:
    return RidgeExperimentConfig(
        experiment_id="synthetic",
        status="frozen",
        features=("feature",),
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
        minimum_assets_per_ic=30,
        tail_fraction=0.1,
        gross_exposure=1.0,
        cost_bps=(10.0,),
        central_cost_bps=10.0,
    )


def _split_config() -> ConditionalWalkForwardConfig:
    return ConditionalWalkForwardConfig(
        train_periods=6,
        selection_periods=2,
        calibration_periods=3,
        test_periods=2,
        step_periods=2,
        embargo_periods=1,
    )


def _panel() -> pd.DataFrame:
    rng = np.random.default_rng(3)
    rows = []
    for date in pd.date_range("2020-01-31", periods=18, freq="ME", tz="UTC"):
        for asset in range(35):
            feature = asset / 35
            target = feature + rng.normal(scale=0.01)
            rows.append(
                {
                    "symbol": f"S{asset:02d}",
                    "gics_sector": "Synthetic",
                    "decision_date": date,
                    "execution_date": date + pd.Timedelta(days=1),
                    "label_end_date": date + pd.offsets.MonthEnd(1),
                    "usable_for_training": True,
                    "feature": feature,
                    "target": target,
                    "return": target,
                }
            )
    return pd.DataFrame(rows)


def test_conditional_split_has_four_disjoint_roles() -> None:
    dates = pd.date_range("2020-01-31", periods=18, freq="ME", tz="UTC")

    splits = list(conditional_walk_forward_splits(dates, _split_config()))

    assert len(splits) == 2
    assert len(splits[0].selection) == 2
    assert len(splits[0].calibration) == 3
    assert set(splits[0].selection).isdisjoint(splits[0].calibration)
    assert set(splits[0].calibration).isdisjoint(splits[0].test)


def test_confidence_calibration_is_not_used_to_fit_score() -> None:
    result = run_conditional_ridge_walk_forward(_panel(), _model_config(), _split_config())

    assert len(result.folds) == 2
    assert result.test_predictions["decision_date"].nunique() == 4
    assert not result.test_predictions.duplicated(["symbol", "decision_date"]).any()
    assert (result.folds["selection_end"] < result.folds["calibration_start"]).all()
    assert (result.folds["calibration_end"] < result.folds["test_start"]).all()
    assert result.calibration_predictions["score"].notna().all()
