from __future__ import annotations

import numpy as np
import pandas as pd

from mosaico.config.schemas import FixedRegionExperimentConfig
from mosaico.models.confidence import RegionConfidenceEstimator
from mosaico.models.fixed_regions import FixedRegionBacktester
from mosaico.models.regions import REGION_NAMES, FixedRegionSegmenter


def test_segmenter_creates_exactly_four_groups_per_date(
    fixed_region_config: FixedRegionExperimentConfig,
) -> None:
    frame = pd.DataFrame(
        {
            "decision_date": [pd.Timestamp("2024-01-31")] * 8,
            "asset": [f"A{index}" for index in range(8)],
            "log_median_traded_value_63d": [-4, -3, -2, -1, 1, 2, 3, 4],
            "volatility_63d": [-4, -3, 3, 4, -2, -1, 1, 2],
        }
    )
    assigned = FixedRegionSegmenter(fixed_region_config.regions).assign(frame)
    assert set(assigned["region"]) == set(REGION_NAMES)
    assert assigned.groupby("region")["asset"].size().eq(2).all()


def test_confidence_is_shrunk_bounded_and_zero_for_negative_ic(
    fixed_region_config: FixedRegionExperimentConfig,
) -> None:
    rows: list[dict[str, object]] = []
    dates = pd.date_range("2023-01-31", periods=6, freq="ME")
    for decision in dates:
        for region, direction in (
            (REGION_NAMES[0], 1.0),
            (REGION_NAMES[1], -1.0),
        ):
            for rank in range(8):
                rows.append(
                    {
                        "decision_date": decision,
                        "region": region,
                        "score": float(rank),
                        "target_residual_return": direction * rank,
                    }
                )
    result = RegionConfidenceEstimator(fixed_region_config.regions).estimate(
        pd.DataFrame(rows)
    )
    summary = result.summary.set_index("region")
    assert 0 < summary.loc[REGION_NAMES[0], "confidence"] <= 1
    assert summary.loc[REGION_NAMES[1], "confidence"] == 0
    assert summary.loc[REGION_NAMES[0], "shrunk_mean_ic"] < summary.loc[
        REGION_NAMES[0], "mean_ic"
    ]
    assert summary["confidence"].between(0, 1).all()


def test_test_labels_cannot_change_previously_calibrated_confidence(
    fixed_region_config: FixedRegionExperimentConfig,
    synthetic_model_panel: pd.DataFrame,
) -> None:
    original = FixedRegionBacktester(fixed_region_config).run(synthetic_model_panel)
    grouped_weights = original.weights.groupby(["strategy", "decision_date"])["weight"]
    assert np.allclose(grouped_weights.sum().to_numpy(), 0.0)
    assert np.allclose(
        grouped_weights.apply(lambda values: values.abs().sum()).to_numpy(), 2.0
    )
    assert original.confidence_history["confidence"].between(0, 1).all()
    modified_panel = synthetic_model_panel.copy()
    last_date = pd.Timestamp(modified_panel["decision_date"].max())
    last_mask = modified_panel["decision_date"] == last_date
    modified_panel.loc[last_mask, "target_residual_return"] = np.linspace(
        100.0, -100.0, int(last_mask.sum())
    )
    modified = FixedRegionBacktester(fixed_region_config).run(modified_panel)

    last_fold = int(original.confidence_history["fold_id"].max())
    confidence_columns = ["region", "confidence", "icir_shrunk", "eligible"]
    original_confidence = (
        original.confidence_history.loc[
            original.confidence_history["fold_id"] == last_fold, confidence_columns
        ]
        .sort_values("region")
        .reset_index(drop=True)
    )
    modified_confidence = (
        modified.confidence_history.loc[
            modified.confidence_history["fold_id"] == last_fold, confidence_columns
        ]
        .sort_values("region")
        .reset_index(drop=True)
    )
    pd.testing.assert_frame_equal(original_confidence, modified_confidence)

    original_alpha = original.test_predictions.loc[
        original.test_predictions["fold_id"] == last_fold, ["asset", "alpha"]
    ].sort_values("asset")
    modified_alpha = modified.test_predictions.loc[
        modified.test_predictions["fold_id"] == last_fold, ["asset", "alpha"]
    ].sort_values("asset")
    pd.testing.assert_frame_equal(
        original_alpha.reset_index(drop=True), modified_alpha.reset_index(drop=True)
    )
