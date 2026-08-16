from __future__ import annotations

from dataclasses import replace

import pandas as pd
import pytest

from mosaico.backtest.walk_forward import WalkForwardSplitter
from mosaico.config.schemas import ExperimentConfig
from mosaico.data.contracts import (
    CausalityViolation,
    PointInTimeContract,
    assert_historical_invariance,
)
from mosaico.data.panel import PointInTimePanelBuilder
from mosaico.features.preprocessing import CrossSectionalTransformer


def test_contract_rejects_a_deliberately_leaked_feature_timestamp() -> None:
    decision = pd.Timestamp("2024-01-31")
    panel = pd.DataFrame(
        {
            "decision_date": [decision] * 10,
            "asset": [f"A{i}" for i in range(10)],
            "information_cutoff": [decision] * 10,
            "source_max_timestamp": [decision] * 9 + [decision + pd.Timedelta(days=1)],
            "execution_date": [decision + pd.Timedelta(days=1)] * 10,
            "label_end_date": [decision + pd.Timedelta(days=30)] * 10,
        }
    )
    with pytest.raises(CausalityViolation, match="posterior ao cutoff"):
        PointInTimeContract(minimum_cross_section=10).validate_panel(panel)


def test_appending_future_prices_does_not_revise_historical_features(
    small_config: ExperimentConfig, synthetic_prices: pd.DataFrame
) -> None:
    cutoff = pd.Timestamp("2019-12-31")
    comparison_cutoff = pd.Timestamp("2019-10-31")
    truncated_prices = synthetic_prices.loc[synthetic_prices["date"] <= cutoff]
    short_panel = PointInTimePanelBuilder(small_config).build(truncated_prices)
    full_panel = PointInTimePanelBuilder(small_config).build(synthetic_prices)
    assert_historical_invariance(
        short_panel,
        full_panel,
        comparison_cutoff,
        list(small_config.model.feature_columns),
    )


def test_future_price_availability_cannot_change_decision_universe(
    small_config: ExperimentConfig, synthetic_prices: pd.DataFrame
) -> None:
    full_panel = PointInTimePanelBuilder(small_config).build(synthetic_prices)
    observed = full_panel.loc[
        full_panel["execution_available"].astype(bool)
        & full_panel["asset"].eq(small_config.data.candidate_tickers[0])
    ].iloc[0]
    decision = pd.Timestamp(observed["decision_date"])
    execution = pd.Timestamp(observed["execution_date"])
    asset = str(observed["asset"])

    missing_execution = synthetic_prices.loc[
        ~(
            synthetic_prices["asset"].eq(asset)
            & pd.to_datetime(synthetic_prices["date"]).eq(execution)
        )
    ]
    altered_panel = PointInTimePanelBuilder(small_config).build(missing_execution)

    original_assets = set(full_panel.loc[full_panel["decision_date"].eq(decision), "asset"])
    altered_assets = set(
        altered_panel.loc[altered_panel["decision_date"].eq(decision), "asset"]
    )
    assert altered_assets == original_assets
    altered_row = altered_panel.loc[
        altered_panel["decision_date"].eq(decision)
        & altered_panel["asset"].eq(asset)
    ].iloc[0]
    assert not bool(altered_row["execution_available"])
    assert altered_row["label_price_source"] == "unfilled_cash"
    assert float(altered_row["realized_return"]) == 0.0
    assert pd.isna(altered_row["target_residual_return"])


def test_cross_sectional_transform_has_no_cross_date_state() -> None:
    first = pd.DataFrame(
        {"decision_date": [pd.Timestamp("2024-01-31")] * 4, "x": [1.0, 2.0, 3.0, 100.0]}
    )
    future = pd.DataFrame(
        {"decision_date": [pd.Timestamp("2024-02-29")] * 4, "x": [-999.0, 4.0, 5.0, 999.0]}
    )
    transformer = CrossSectionalTransformer(0.01, 0.99)
    isolated = transformer.transform(first, ["x"])
    combined = transformer.transform(pd.concat([first, future], ignore_index=True), ["x"])
    pd.testing.assert_series_equal(isolated["x"], combined.loc[:3, "x"], check_names=False)


def test_walk_forward_folds_are_disjoint_and_labels_are_realized(
    small_config: ExperimentConfig, synthetic_prices: pd.DataFrame
) -> None:
    panel = PointInTimePanelBuilder(small_config).build(synthetic_prices)
    folds = list(WalkForwardSplitter(small_config.walk_forward).split(panel))
    assert folds
    for fold in folds:
        train_dates = set(fold.train["decision_date"])
        validation_dates = set(fold.validation["decision_date"])
        test_dates = set(fold.test["decision_date"])
        assert train_dates.isdisjoint(validation_dates | test_dates)
        assert validation_dates.isdisjoint(test_dates)
        assert pd.to_datetime(fold.train["label_end_date"]).max() < min(validation_dates)
        assert pd.to_datetime(fold.validation["label_end_date"]).max() < min(test_dates)


def test_contract_forbids_earnings_to_price_without_pit_source(
    base_config: ExperimentConfig,
) -> None:
    invalid = replace(
        base_config,
        features=replace(base_config.features, earnings_to_price_enabled=True),
    )
    with pytest.raises(ValueError, match="point-in-time"):
        invalid.validate()
