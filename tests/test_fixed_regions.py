import numpy as np
import pandas as pd

from beta_than_average.regions.fixed import assign_fixed_regions, regional_monthly_ic


def _frame() -> pd.DataFrame:
    rows = []
    for date in ("2024-01-31", "2024-02-29"):
        for index in range(40):
            rows.append(
                {
                    "decision_date": date,
                    "symbol": f"S{index:02d}",
                    "first": float(index),
                    "second": float(index % 2),
                    "score": float(index),
                    "target": float(index),
                }
            )
    return pd.DataFrame(rows)


def test_fixed_regions_use_balanced_deterministic_binary_splits() -> None:
    assigned = assign_fixed_regions(_frame(), grids={"test": ("first", "second")})

    assert assigned["region_test"].nunique() == 4
    first_bins = assigned["region_test"].str.extract(r"first=(low|high)")[0]
    counts = first_bins.groupby(assigned["decision_date"]).value_counts()
    assert (counts == 20).all()


def test_regional_ic_is_not_pooled_across_dates() -> None:
    assigned = assign_fixed_regions(_frame(), grids={"test": ("first", "second")})

    metrics = regional_monthly_ic(
        assigned,
        grids={"test": ("first", "second")},
        score_column="score",
        target_column="target",
        minimum_assets=3,
    )

    assert len(metrics) == 8
    assert metrics["decision_date"].nunique() == 2
    assert np.allclose(metrics["ic"], 1.0)
