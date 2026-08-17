import pandas as pd

from beta_than_average.regions.tree import assign_balanced_tree_leaves


def test_depth_two_tree_is_deterministic_and_balanced_within_month() -> None:
    frame = pd.DataFrame(
        {
            "decision_date": ["2024-01-31"] * 35,
            "symbol": [f"S{index:02d}" for index in range(35)],
            "liquidity": [1.0] * 35,
            "volatility": list(reversed(range(35))),
        }
    )

    assigned = assign_balanced_tree_leaves(
        frame.sample(frac=1.0, random_state=7),
        root_feature="liquidity",
        child_feature="volatility",
    )

    counts = assigned.groupby("leaf").size()
    assert len(counts) == 4
    assert counts.min() == 8
    assert counts.max() == 9
    low_liquidity = assigned.loc[assigned["leaf"].str.startswith("liquidity=low")]
    assert set(low_liquidity["symbol"]) == {f"S{index:02d}" for index in range(17)}


def test_tree_recomputes_splits_independently_for_each_month() -> None:
    frame = pd.DataFrame(
        {
            "decision_date": ["2024-01-31"] * 8 + ["2024-02-29"] * 8,
            "symbol": [f"S{index:02d}" for index in range(8)] * 2,
            "liquidity": list(range(8)) + list(reversed(range(8))),
            "volatility": list(range(8)) * 2,
        }
    )

    assigned = assign_balanced_tree_leaves(
        frame,
        root_feature="liquidity",
        child_feature="volatility",
    )

    january = assigned.loc[assigned["decision_date"].eq("2024-01-31")].set_index("symbol")
    february = assigned.loc[assigned["decision_date"].eq("2024-02-29")].set_index("symbol")
    assert january.loc["S00", "leaf"].startswith("liquidity=low")
    assert february.loc["S00", "leaf"].startswith("liquidity=high")
