import numpy as np
import pandas as pd

from beta_than_average.regions.leaf_confidence import apply_causal_leaf_confidence


def _predictions(dates: pd.DatetimeIndex, *, fold: int) -> pd.DataFrame:
    rows = []
    for date_index, date in enumerate(dates):
        for leaf in ("A", "B"):
            for asset in range(8):
                score = float(asset)
                target = score if leaf == "A" else -score
                rows.append(
                    {
                        "symbol": f"{leaf}{asset:02d}",
                        "decision_date": date,
                        "label_end_date": date + pd.offsets.MonthEnd(1),
                        "leaf": leaf,
                        "leaf_score": score,
                        "target": target + date_index * 1e-6,
                        "fold": fold,
                    }
                )
    return pd.DataFrame(rows)


def test_leaf_confidence_uses_ic_and_shrinks_toward_zero_causally() -> None:
    calibration_dates = pd.date_range("2022-01-31", periods=12, freq="ME", tz="UTC")
    test_dates = pd.date_range("2023-02-28", periods=3, freq="ME", tz="UTC")

    scored, history = apply_causal_leaf_confidence(
        _predictions(calibration_dates, fold=1),
        _predictions(test_dates, fold=1),
        leaf_column="leaf",
        score_column="leaf_score",
        target_column="target",
        minimum_assets=8,
        minimum_history_periods=12,
        prior_strength_periods=12.0,
        ic_standard_deviation_floor=0.05,
        confidence_icir_scale=1.0,
    )

    first = history.loc[history["decision_date"].eq(test_dates[0])].set_index("leaf")
    assert first.loc["A", "history_periods"] == 12
    assert np.isclose(first.loc["A", "shrunken_mean_ic"], 0.5)
    assert first.loc["A", "confidence"] == 1.0
    assert first.loc["B", "confidence"] == 0.0
    periods = history.loc[history["leaf"].eq("A")].set_index("decision_date")[
        "history_periods"
    ]
    assert periods.loc[test_dates[1]] == 12
    assert periods.loc[test_dates[2]] == 13
    assert scored["confidence"].between(0.0, 1.0).all()
