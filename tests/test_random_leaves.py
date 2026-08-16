from __future__ import annotations

import numpy as np
import pandas as pd

from mosaico.config.schemas import (
    RandomLeavesExperimentConfig,
    load_random_leaves_config,
)
from mosaico.models.tree_backtest import ShallowTreeBacktester
from mosaico.validation.random_leaves import RandomLeavesTester


def test_e320_configuration_freezes_one_thousand_placebos() -> None:
    config = load_random_leaves_config("configs/E320_random_leaves.yaml")
    assert config.random_leaves.simulations == 1000
    assert config.random_leaves.primary_metric == "leaf_test_ic_spread"
    assert config.random_leaves.permute_target_within_date


def test_permutation_preserves_each_dates_target_distribution() -> None:
    target = np.arange(12, dtype=float)
    dates = pd.Series(
        [pd.Timestamp("2024-01-31")] * 6 + [pd.Timestamp("2024-02-29")] * 6
    )
    permuted = RandomLeavesTester.permute_within_date(
        target, dates, np.random.default_rng(3202026)
    )
    for decision_date in dates.unique():
        mask = dates == decision_date
        assert sorted(permuted[mask]) == sorted(target[mask])
    assert not np.array_equal(permuted, target)


def test_permutation_gate_accounts_for_monte_carlo_uncertainty() -> None:
    lower, upper = RandomLeavesTester._binomial_interval(38, 1000)
    assert lower < 0.039 < upper
    assert upper > 0.05


def test_random_leaf_test_produces_reproducible_empirical_p_values(
    random_leaves_config: RandomLeavesExperimentConfig,
    synthetic_model_panel: pd.DataFrame,
) -> None:
    actual = ShallowTreeBacktester(random_leaves_config.tree_experiment).run(
        synthetic_model_panel
    )
    tester = RandomLeavesTester(random_leaves_config)
    first = tester.run(actual)
    second = tester.run(actual)
    pd.testing.assert_frame_equal(first.null_distribution, second.null_distribution)
    pd.testing.assert_frame_equal(first.empirical_summary, second.empirical_summary)
    assert len(first.null_distribution) == 4
    assert first.empirical_summary["empirical_p_value_one_sided"].between(
        1 / 5, 1
    ).all()
