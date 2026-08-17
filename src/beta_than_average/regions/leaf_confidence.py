"""Causal confidence from the history of monthly IC in each tree leaf."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from beta_than_average.validation.metrics import cross_sectional_spearman


def apply_causal_leaf_confidence(
    calibration_predictions: pd.DataFrame,
    test_predictions: pd.DataFrame,
    *,
    leaf_column: str,
    score_column: str,
    target_column: str,
    minimum_assets: int,
    minimum_history_periods: int,
    prior_strength_periods: float,
    ic_standard_deviation_floor: float,
    confidence_icir_scale: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Attach leaf confidence using only outcomes observable before each decision."""

    if minimum_history_periods < 2:
        raise ValueError("minimum_history_periods must be at least two.")
    if prior_strength_periods <= 0 or ic_standard_deviation_floor <= 0:
        raise ValueError("Confidence shrinkage parameters must be positive.")
    if confidence_icir_scale <= 0:
        raise ValueError("confidence_icir_scale must be positive.")

    scored_folds: list[pd.DataFrame] = []
    history_rows: list[dict[str, Any]] = []
    for fold, fold_test in test_predictions.groupby("fold", sort=True, observed=True):
        calibration = calibration_predictions.loc[
            calibration_predictions["fold"].eq(fold)
        ].copy()
        test = fold_test.copy()
        events = _leaf_ic_events(
            calibration,
            leaf_column=leaf_column,
            score_column=score_column,
            target_column=target_column,
            minimum_assets=minimum_assets,
        )
        test["confidence"] = np.nan
        for decision_date in sorted(test["decision_date"].unique()):
            current_mask = test["decision_date"].eq(decision_date)
            current = test.loc[current_mask]
            for leaf in sorted(current[leaf_column].unique()):
                available = events.loc[
                    events[leaf_column].eq(leaf)
                    & (events["available_date"] < decision_date),
                    "ic",
                ].dropna()
                count = len(available)
                raw_mean = float(available.mean()) if count else np.nan
                raw_standard_deviation = (
                    float(available.std(ddof=1)) if count >= 2 else np.nan
                )
                if count >= minimum_history_periods:
                    shrunken_mean = raw_mean * count / (count + prior_strength_periods)
                    denominator = max(raw_standard_deviation, ic_standard_deviation_floor)
                    shrunken_icir = shrunken_mean / denominator * np.sqrt(12.0)
                    confidence = float(
                        np.clip(shrunken_icir / confidence_icir_scale, 0.0, 1.0)
                    )
                else:
                    shrunken_mean = np.nan
                    shrunken_icir = np.nan
                    confidence = 0.0
                test.loc[
                    current_mask & test[leaf_column].eq(leaf), "confidence"
                ] = confidence
                history_rows.append(
                    {
                        "fold": int(fold),
                        "decision_date": decision_date,
                        leaf_column: leaf,
                        "history_periods": count,
                        "raw_mean_ic": raw_mean,
                        "raw_ic_standard_deviation": raw_standard_deviation,
                        "shrunken_mean_ic": shrunken_mean,
                        "shrunken_icir": shrunken_icir,
                        "confidence": confidence,
                    }
                )
            current_events = _leaf_ic_events(
                current,
                leaf_column=leaf_column,
                score_column=score_column,
                target_column=target_column,
                minimum_assets=minimum_assets,
            )
            events = pd.concat([events, current_events], ignore_index=True)
        if test["confidence"].isna().any():
            raise ValueError("Confidence assignment left missing observations.")
        scored_folds.append(test)

    scored = pd.concat(scored_folds, ignore_index=True).sort_values(
        ["decision_date", "symbol"], kind="stable"
    )
    if scored.duplicated(["symbol", "decision_date"]).any():
        raise ValueError("Leaf confidence output contains duplicate test keys.")
    return scored.reset_index(drop=True), pd.DataFrame(history_rows)


def leaf_monthly_ic(
    frame: pd.DataFrame,
    *,
    leaf_column: str,
    score_column: str,
    target_column: str,
    minimum_assets: int,
) -> pd.DataFrame:
    """Return one cross-sectional IC for every leaf and decision month."""

    rows: list[pd.DataFrame] = []
    for leaf, group in frame.groupby(leaf_column, sort=True, observed=True):
        monthly = cross_sectional_spearman(
            group,
            date_column="decision_date",
            score_column=score_column,
            target_column=target_column,
            minimum_assets=minimum_assets,
        )
        monthly.insert(0, leaf_column, leaf)
        rows.append(monthly)
    if not rows:
        raise ValueError("No leaf IC series could be formed.")
    return pd.concat(rows, ignore_index=True)


def _leaf_ic_events(
    frame: pd.DataFrame,
    *,
    leaf_column: str,
    score_column: str,
    target_column: str,
    minimum_assets: int,
) -> pd.DataFrame:
    metrics = leaf_monthly_ic(
        frame,
        leaf_column=leaf_column,
        score_column=score_column,
        target_column=target_column,
        minimum_assets=minimum_assets,
    )
    availability = frame.groupby("decision_date", observed=True)["label_end_date"].max()
    metrics["available_date"] = metrics["decision_date"].map(availability)
    return metrics[["decision_date", "available_date", leaf_column, "ic"]]
