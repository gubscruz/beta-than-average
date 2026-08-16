import numpy as np
import pandas as pd

from beta_than_average.validation.inference import holm_adjust, newey_west_mean_test


def test_newey_west_detects_a_stable_positive_mean() -> None:
    values = pd.Series(0.02 + 0.001 * np.sin(np.arange(120)))

    result = newey_west_mean_test(values, lags=4)

    assert result["observations"] == 120
    assert result["mean"] > 0
    assert result["confidence_interval_low"] > 0
    assert result["two_sided_p_value"] < 0.05


def test_holm_adjustment_preserves_order_and_controls_family() -> None:
    raw = pd.Series([0.01, 0.04, 0.03], index=["a", "b", "c"])

    adjusted = holm_adjust(raw)

    assert adjusted.index.tolist() == raw.index.tolist()
    assert np.all(adjusted >= raw)
    assert np.isclose(adjusted["a"], 0.03)
    assert np.isclose(adjusted["b"], 0.06)
    assert np.isclose(adjusted["c"], 0.06)
