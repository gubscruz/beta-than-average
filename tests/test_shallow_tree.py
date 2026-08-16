from __future__ import annotations

import numpy as np
import pandas as pd

from mosaico.config.schemas import ShallowTreeExperimentConfig, load_shallow_tree_config
from mosaico.models.tree_backtest import ShallowTreeBacktester


def test_e300_configuration_is_frozen_and_shallow() -> None:
    config = load_shallow_tree_config("configs/E300_shallow_tree.yaml")
    assert config.tree.ridge_feature_columns == ("residual_momentum_12_1",)
    assert config.tree.region_feature_columns == (
        "volatility_63d",
        "log_median_traded_value_63d",
    )
    assert config.tree.max_depth == 2


def test_tree_uses_causal_inner_oof_scores_and_has_at_most_four_leaves(
    shallow_tree_config: ShallowTreeExperimentConfig,
    synthetic_model_panel: pd.DataFrame,
) -> None:
    result = ShallowTreeBacktester(shallow_tree_config).run(synthetic_model_panel)
    assert (
        pd.to_datetime(result.oof_predictions["inner_training_max_label_end"])
        < pd.to_datetime(result.oof_predictions["inner_score_date"])
    ).all()
    leaf_counts = (
        result.tree_structure.loc[result.tree_structure["is_leaf"]]
        .groupby("fold_id")["node_id"]
        .nunique()
    )
    assert leaf_counts.between(2, 4).all()
    nonempty = result.weights.loc[result.weights["weight"] != 0]
    grouped = nonempty.groupby(["strategy", "decision_date"])["weight"]
    assert np.allclose(grouped.sum().to_numpy(), 0.0)
    assert np.allclose(
        grouped.apply(lambda values: values.abs().sum()).to_numpy(), 2.0
    )


def test_test_labels_cannot_change_tree_confidence_or_alpha(
    shallow_tree_config: ShallowTreeExperimentConfig,
    synthetic_model_panel: pd.DataFrame,
) -> None:
    original = ShallowTreeBacktester(shallow_tree_config).run(synthetic_model_panel)
    modified_panel = synthetic_model_panel.copy()
    last_date = pd.Timestamp(modified_panel["decision_date"].max())
    last_mask = modified_panel["decision_date"] == last_date
    modified_panel.loc[last_mask, "target_residual_return"] = np.linspace(
        100.0, -100.0, int(last_mask.sum())
    )
    modified = ShallowTreeBacktester(shallow_tree_config).run(modified_panel)

    columns = ["asset", "region", "score", "confidence", "eligible", "alpha"]
    original_last = (
        original.test_predictions.loc[
            original.test_predictions["decision_date"] == last_date, columns
        ]
        .sort_values("asset")
        .reset_index(drop=True)
    )
    modified_last = (
        modified.test_predictions.loc[
            modified.test_predictions["decision_date"] == last_date, columns
        ]
        .sort_values("asset")
        .reset_index(drop=True)
    )
    pd.testing.assert_frame_equal(original_last, modified_last)
