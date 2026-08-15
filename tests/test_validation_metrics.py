import numpy as np
import pandas as pd

from beta_than_average.validation.metrics import (
    cross_sectional_spearman,
    ic_summary,
    performance_summary,
)


def test_cross_sectional_ic_is_computed_separately_per_date() -> None:
    frame = pd.DataFrame(
        {
            "date": ["2024-01-31"] * 4 + ["2024-02-29"] * 4,
            "score": [1, 2, 3, 4, 1, 2, 3, 4],
            "target": [1, 2, 3, 4, 4, 3, 2, 1],
        }
    )

    result = cross_sectional_spearman(
        frame,
        date_column="date",
        score_column="score",
        target_column="target",
        minimum_assets=3,
    )

    assert result["ic"].tolist() == [1.0, -1.0]
    assert ic_summary(result["ic"])["mean_ic"] == 0.0


def test_performance_summary_uses_monthly_series() -> None:
    summary = performance_summary(
        pd.Series([0.01, -0.005, 0.02]),
        pd.Series([1.0, 0.4, 0.6]),
    )

    assert summary["months"] == 3
    assert np.isclose(summary["mean_monthly_turnover"], 2 / 3)
    assert summary["maximum_drawdown"] < 0
