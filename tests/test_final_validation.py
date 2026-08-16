from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from mosaico.config.schemas import load_final_validation_config
from mosaico.data.benchmarks import BcbCdiSource
from mosaico.validation.final_validation import FinalValidationSuite
from mosaico.validation.inference import (
    CircularBlockBootstrap,
    DeflatedSharpeRatio,
    NeweyWestMeanTest,
)


def test_e500_configuration_is_frozen_and_counts_all_distinct_trials() -> None:
    config = load_final_validation_config("configs/E500_final_validation.yaml")
    assert config.validation.primary_strategy == "e400_equal_weight"
    assert config.validation.newey_west_lags == 3
    assert config.validation.bootstrap_simulations == 10_000
    assert config.validation.bootstrap_block_months == 6
    assert config.validation.expected_trial_count == 12
    assert config.validation.cdi_sgs_series == 4391


def test_bcb_monthly_cdi_parser_converts_percent_to_return() -> None:
    parsed = BcbCdiSource.parse_payload(
        [
            {"data": "31/05/2020", "valor": "0,2400"},
            {"data": "30/06/2020", "valor": "0.2100"},
        ]
    )
    assert parsed["date"].tolist() == [
        pd.Timestamp("2020-05-31"),
        pd.Timestamp("2020-06-30"),
    ]
    assert np.allclose(parsed["cdi_return"], [0.0024, 0.0021])


def test_cached_cdi_is_filtered_by_calendar_month_boundaries(tmp_path: Path) -> None:
    path = tmp_path / "cdi.csv"
    pd.DataFrame(
        {
            "date": ["2020-05-01", "2020-06-01"],
            "cdi_return": [0.0024, 0.0021],
        }
    ).to_csv(path, index=False)
    loaded = BcbCdiSource().load(
        4391,
        date(2020, 5, 1),
        date(2020, 6, 30),
        path,
    )
    assert loaded["date"].dt.to_period("M").astype(str).tolist() == [
        "2020-05",
        "2020-06",
    ]


def test_newey_west_zero_lag_matches_direct_mean_standard_error() -> None:
    values = np.array([0.01, 0.03, 0.02, -0.01, 0.04, 0.02])
    result = NeweyWestMeanTest(lags=0, confidence_level=0.95).run(values)
    demeaned = values - values.mean()
    expected = np.sqrt(np.mean(demeaned**2) / len(values))
    assert np.isclose(result.estimate, values.mean())
    assert np.isclose(result.standard_error, expected)
    assert result.confidence_lower < result.estimate < result.confidence_upper


def test_circular_bootstrap_is_reproducible_and_preserves_each_block() -> None:
    bootstrap = CircularBlockBootstrap(
        simulations=20,
        block_months=4,
        seed=5002026,
        confidence_level=0.95,
        annualization_periods=12,
    )
    first = bootstrap.sample_indices(11)
    second = bootstrap.sample_indices(11)
    assert np.array_equal(first, second)
    assert first.shape == (20, 11)
    for start in range(0, 11, 4):
        block = first[:, start : min(start + 4, 11)]
        if block.shape[1] > 1:
            assert np.all(np.diff(block, axis=1) % 11 == 1)


def test_deflated_sharpe_accounts_for_multiple_correlated_trials() -> None:
    rng = np.random.default_rng(5002026)
    common = rng.normal(0.005, 0.04, 80)
    returns = pd.DataFrame(
        {
            "primary": common + rng.normal(0.002, 0.01, 80),
            **{
                f"trial_{index}": common + rng.normal(0.0, 0.02 + index * 0.001, 80)
                for index in range(1, 8)
            },
        }
    )
    result = DeflatedSharpeRatio(annualization_periods=12).run(returns, "primary")
    assert 1.0 <= result.effective_trials <= result.raw_trials
    assert 0.0 <= result.deflated_sharpe_ratio <= 1.0
    assert result.deflated_sharpe_ratio <= result.probabilistic_sharpe_ratio
    assert DeflatedSharpeRatio._expected_maximum(
        12.0, 0.1
    ) > DeflatedSharpeRatio._expected_maximum(2.0, 0.1)


def test_holm_adjustment_is_monotone_in_sorted_p_values() -> None:
    raw = np.array([0.04, 0.001, 0.02, 0.30])
    adjusted = FinalValidationSuite.holm_adjust(raw)
    order = np.argsort(raw)
    assert np.all(np.diff(adjusted[order]) >= 0.0)
    assert np.all(adjusted >= raw)
    assert np.isclose(adjusted[1], 0.004)
