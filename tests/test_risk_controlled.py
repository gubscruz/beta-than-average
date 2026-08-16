import numpy as np
import pandas as pd

from beta_than_average.portfolio.risk_controlled import build_sector_beta_neutral_weights


def test_risk_controlled_weights_satisfy_frozen_constraints() -> None:
    rows = []
    for sector_index, sector in enumerate(("A", "B", "C")):
        for asset in range(20):
            rows.append(
                {
                    "symbol": f"{sector}{asset:02d}",
                    "sector": sector,
                    "score": float(asset),
                    "beta": 0.7 + 0.6 * (asset % 2) + sector_index * 0.01,
                    "volatility": 0.15 + asset / 200,
                }
            )
    frame = pd.DataFrame(rows)

    result = build_sector_beta_neutral_weights(
        frame,
        score_column="score",
        beta_column="beta",
        volatility_column="volatility",
        sector_column="sector",
        symbol_column="symbol",
        tail_fraction=0.1,
        minimum_names_per_side=2,
        gross_exposure=1.0,
        maximum_absolute_weight=0.2,
        equality_tolerance=1e-6,
    )

    assert result.diagnostics["feasible"]
    assert np.isclose(result.weights["weight"].sum(), 0.0, atol=1e-6)
    assert np.isclose(result.weights["weight"].abs().sum(), 1.0, atol=1e-6)
    assert np.isclose((result.weights["weight"] * result.weights["beta"]).sum(), 0.0, atol=1e-6)
    assert np.allclose(result.weights.groupby("sector")["weight"].sum(), 0.0, atol=1e-6)
