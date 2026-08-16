import numpy as np
import pandas as pd

from beta_than_average.portfolio.equal_weight import (
    build_equal_weight_deciles,
    portfolio_returns_with_costs,
)


def _predictions() -> pd.DataFrame:
    rows = []
    for month, date in enumerate(("2024-01-31", "2024-02-29")):
        for index in range(20):
            rows.append(
                {
                    "decision_date": date,
                    "symbol": f"S{index:02d}",
                    "score": index + month,
                    "realized_return": index / 1_000,
                }
            )
    return pd.DataFrame(rows)


def test_decile_portfolio_is_equal_weighted_and_financially_neutral() -> None:
    weighted = build_equal_weight_deciles(
        _predictions(),
        date_column="decision_date",
        symbol_column="symbol",
        score_column="score",
        tail_fraction=0.1,
        gross_exposure=1.0,
    )
    exposures = weighted.groupby("decision_date")["weight"].agg(["sum", lambda x: x.abs().sum()])

    assert np.allclose(exposures["sum"], 0.0)
    assert np.allclose(exposures["<lambda_0>"], 1.0)
    assert (weighted["side"].eq("long").groupby(weighted["decision_date"]).sum() == 2).all()
    assert (weighted["side"].eq("short").groupby(weighted["decision_date"]).sum() == 2).all()


def test_costs_are_charged_on_weight_turnover() -> None:
    weighted = build_equal_weight_deciles(
        _predictions(),
        date_column="decision_date",
        symbol_column="symbol",
        score_column="score",
        tail_fraction=0.1,
        gross_exposure=1.0,
    )
    result = portfolio_returns_with_costs(
        weighted,
        date_column="decision_date",
        symbol_column="symbol",
        return_column="realized_return",
        cost_bps=(10.0,),
    )

    assert result.loc[0, "turnover"] == 1.0
    assert np.allclose(
        result["gross_return"] - result["net_return_10bps"],
        result["turnover"] / 1_000,
    )


def test_turnover_uses_post_return_drift_instead_of_prior_targets() -> None:
    weighted = pd.DataFrame(
        {
            "decision_date": ["2024-01-31", "2024-01-31", "2024-02-29", "2024-02-29"],
            "symbol": ["A", "B", "A", "B"],
            "weight": [0.5, -0.5, 0.5, -0.5],
            "realized_return": [0.2, -0.1, 0.0, 0.0],
        }
    )

    result = portfolio_returns_with_costs(
        weighted,
        date_column="decision_date",
        symbol_column="symbol",
        return_column="realized_return",
        cost_bps=(0.0,),
    )

    expected_pretrade = {"A": 0.6 / 1.15, "B": -0.45 / 1.15}
    expected_turnover = abs(0.5 - expected_pretrade["A"]) + abs(-0.5 - expected_pretrade["B"])
    assert np.isclose(result.loc[1, "turnover"], expected_turnover)


def test_non_rebalance_month_carries_drifted_positions_without_free_restoration() -> None:
    weighted = pd.DataFrame(
        {
            "decision_date": ["2024-01-31", "2024-01-31", "2024-02-29", "2024-02-29"],
            "symbol": ["A", "B", "A", "B"],
            "weight": [0.5, -0.5, 0.5, -0.5],
            "realized_return": [0.2, -0.1, 0.1, 0.1],
            "rebalance": [True, True, False, False],
        }
    )

    result = portfolio_returns_with_costs(
        weighted,
        date_column="decision_date",
        symbol_column="symbol",
        return_column="realized_return",
        cost_bps=(0.0,),
        rebalance_column="rebalance",
    )

    assert result.loc[1, "turnover"] == 0.0
    assert np.isclose(result.loc[1, "gross_exposure"], (0.6 + 0.45) / 1.15)
    assert np.isclose(result.loc[1, "net_exposure"], (0.6 - 0.45) / 1.15)
