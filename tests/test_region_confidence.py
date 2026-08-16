import numpy as np
import pandas as pd

from beta_than_average.regions.confidence import apply_causal_fixed_region_confidence


def _predictions(dates: pd.DatetimeIndex, *, fold: int) -> pd.DataFrame:
    rows = []
    for date in dates:
        for asset in range(40):
            score = float(asset)
            rows.append(
                {
                    "symbol": f"S{asset:02d}",
                    "decision_date": date,
                    "label_end_date": date + pd.offsets.MonthEnd(1),
                    "feature_one": float(asset),
                    "feature_two": float(asset % 2),
                    "score": score,
                    "target": score + 0.01 * np.sin(asset),
                    "fold": fold,
                }
            )
    return pd.DataFrame(rows)


def test_confidence_updates_only_after_label_availability() -> None:
    calibration_dates = pd.date_range("2022-01-31", periods=12, freq="ME", tz="UTC")
    test_dates = pd.date_range("2023-02-28", periods=3, freq="ME", tz="UTC")
    calibration = _predictions(calibration_dates, fold=1)
    test = _predictions(test_dates, fold=1)

    scored, history = apply_causal_fixed_region_confidence(
        calibration,
        test,
        grids={"test": ("feature_one", "feature_two")},
        score_column="score",
        target_column="target",
        minimum_assets=3,
        minimum_history_periods=12,
        prior_strength_periods=12.0,
        ic_standard_deviation_floor=0.05,
        confidence_icir_scale=1.0,
    )

    periods = history.groupby("decision_date")["history_periods"].first()
    assert periods.iloc[0] == 12
    assert periods.iloc[1] == 12
    assert periods.iloc[2] == 13
    assert scored["confidence_test"].between(0, 1).all()
    assert (scored["confidence_test"] > 0).all()
