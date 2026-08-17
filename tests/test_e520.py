from pathlib import Path

import pandas as pd

from beta_than_average.experiments.e500 import (
    _borrow_adjusted_return,
    _descriptive_circular_shift,
    _eligible_scores,
    _expand_target_weights,
    load_final_validation_config,
)


def test_e520_configuration_freezes_positive_confidence_universe() -> None:
    config = load_final_validation_config(Path("configs/E520_conditional_validation.toml"))

    assert config.experiment_id == "E520_conditional_validation"
    assert config.primary_strategy == "leaf_ridge_confidence"
    assert config.eligibility_column == "confidence"
    assert config.independent_trials == 11


def test_conditional_validation_excludes_zero_confidence_scores() -> None:
    config = load_final_validation_config(Path("configs/E520_conditional_validation.toml"))
    scores = pd.DataFrame({"confidence": [0.0, 0.2, 1.0], "score": [1.0, 2.0, 3.0]})

    eligible = _eligible_scores(scores, config)

    assert eligible["score"].tolist() == [2.0, 3.0]


def test_unbalanced_conditional_panel_records_unavailable_temporal_placebo() -> None:
    config = load_final_validation_config(Path("configs/E520_conditional_validation.toml"))
    scores = pd.DataFrame(
        {
            "decision_date": ["2024-01-31", "2024-02-29"],
            "symbol": ["A", "B"],
            "adjusted_alpha": [1.0, 2.0],
            "target_return_1m_cs_demeaned": [0.1, 0.2],
        }
    )

    result = _descriptive_circular_shift(scores, config)

    assert result["status"] == "not_estimable"
    assert result["reason"].startswith("Circular-shift")


def test_zero_confidence_month_is_preserved_as_cash() -> None:
    scores = pd.DataFrame(
        {
            "decision_date": ["2024-01-31", "2024-02-29"],
            "symbol": ["A", "A"],
            "confidence": [0.0, 1.0],
        }
    )
    selected = pd.DataFrame(
        {
            "decision_date": ["2024-02-29"],
            "symbol": ["A"],
            "weight": [0.5],
            "side": ["long"],
        }
    )

    expanded = _expand_target_weights(selected, scores)

    assert expanded["weight"].tolist() == [0.0, 0.5]
    assert expanded["side"].tolist() == ["not_selected", "long"]


def test_borrow_cost_is_zero_when_the_strategy_is_in_cash() -> None:
    primary = pd.DataFrame(
        {"net_return": [0.01, 0.01], "gross_exposure": [0.0, 1.0]}
    )

    adjusted = _borrow_adjusted_return(
        primary, return_column="net_return", annual_borrow_bps=120.0
    )

    assert adjusted.iloc[0] == 0.01
    assert adjusted.iloc[1] == 0.0095
