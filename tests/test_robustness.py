import numpy as np
import pandas as pd

from beta_than_average.validation.robustness import (
    cross_sectional_score_permutation,
    deflated_sharpe_ratio,
    moving_block_bootstrap,
)


def test_moving_block_bootstrap_is_reproducible() -> None:
    returns = pd.Series(0.01 + 0.02 * np.sin(np.arange(60)))

    first = moving_block_bootstrap(returns, replications=20, block_length=6, seed=7)
    second = moving_block_bootstrap(returns, replications=20, block_length=6, seed=7)

    pd.testing.assert_frame_equal(first, second)
    assert len(first) == 20


def test_permutation_rejects_a_perfect_cross_sectional_signal() -> None:
    rows = []
    for date in ("2024-01-31", "2024-02-29", "2024-03-31"):
        for asset in range(30):
            rows.append({"date": date, "score": asset, "target": asset})
    result = cross_sectional_score_permutation(
        pd.DataFrame(rows),
        date_column="date",
        score_column="score",
        target_column="target",
        replications=99,
        seed=11,
    )

    assert result["observed_mean_ic"] == 1.0
    assert result["one_sided_p_value"] <= 0.02


def test_deflated_sharpe_penalizes_multiple_trials() -> None:
    returns = pd.Series(0.01 + 0.03 * np.sin(np.arange(100)))

    one_trial = deflated_sharpe_ratio(returns, independent_trials=1)
    many_trials = deflated_sharpe_ratio(returns, independent_trials=20)

    assert many_trials["deflated_sharpe_probability"] < one_trial["deflated_sharpe_probability"]
