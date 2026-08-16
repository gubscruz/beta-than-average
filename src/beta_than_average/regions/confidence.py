"""Causal regional confidence estimated from independently scored observations."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np
import pandas as pd

from beta_than_average.regions.fixed import assign_fixed_regions, regional_monthly_ic
from beta_than_average.validation.metrics import cross_sectional_spearman


def apply_causal_fixed_region_confidence(
    calibration_predictions: pd.DataFrame,
    test_predictions: pd.DataFrame,
    *,
    grids: Mapping[str, tuple[str, str]],
    score_column: str,
    target_column: str,
    minimum_assets: int,
    minimum_history_periods: int,
    prior_strength_periods: float,
    ic_standard_deviation_floor: float,
    confidence_icir_scale: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Attach confidence using only labels available before each test decision."""

    if minimum_history_periods < 2:
        raise ValueError("minimum_history_periods must be at least two.")
    if prior_strength_periods <= 0 or ic_standard_deviation_floor <= 0:
        raise ValueError("Confidence shrinkage parameters must be positive.")
    if confidence_icir_scale <= 0:
        raise ValueError("confidence_icir_scale must be positive.")
    scored_folds: list[pd.DataFrame] = []
    confidence_rows: list[dict[str, Any]] = []
    for fold, fold_test in test_predictions.groupby("fold", sort=True, observed=True):
        fold_calibration = calibration_predictions.loc[
            calibration_predictions["fold"].eq(fold)
        ].copy()
        assigned_calibration = assign_fixed_regions(fold_calibration, grids=grids)
        assigned_test = assign_fixed_regions(fold_test.copy(), grids=grids)
        for grid in grids:
            assigned_test, rows = _apply_one_grid(
                assigned_calibration,
                assigned_test,
                fold=int(fold),
                grid=grid,
                grids=grids,
                score_column=score_column,
                target_column=target_column,
                minimum_assets=minimum_assets,
                minimum_history_periods=minimum_history_periods,
                prior_strength_periods=prior_strength_periods,
                ic_standard_deviation_floor=ic_standard_deviation_floor,
                confidence_icir_scale=confidence_icir_scale,
            )
            confidence_rows.extend(rows)
        scored_folds.append(assigned_test)
    scored = pd.concat(scored_folds, ignore_index=True).sort_values(
        ["decision_date", "symbol"], kind="stable"
    )
    if scored.duplicated(["symbol", "decision_date"]).any():
        raise ValueError("Causal confidence output contains duplicate test keys.")
    return scored.reset_index(drop=True), pd.DataFrame(confidence_rows)


def _apply_one_grid(
    calibration: pd.DataFrame,
    test: pd.DataFrame,
    *,
    fold: int,
    grid: str,
    grids: Mapping[str, tuple[str, str]],
    score_column: str,
    target_column: str,
    minimum_assets: int,
    minimum_history_periods: int,
    prior_strength_periods: float,
    ic_standard_deviation_floor: float,
    confidence_icir_scale: float,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    region_column = f"region_{grid}"
    regional_history = _regional_events(
        calibration,
        grid=grid,
        grids=grids,
        score_column=score_column,
        target_column=target_column,
        minimum_assets=minimum_assets,
    )
    global_history = _global_events(
        calibration,
        score_column=score_column,
        target_column=target_column,
        minimum_assets=minimum_assets,
    )
    confidence_column = f"confidence_{grid}"
    test[confidence_column] = np.nan
    rows: list[dict[str, Any]] = []
    for decision_date in sorted(test["decision_date"].unique()):
        current_mask = test["decision_date"].eq(decision_date)
        current = test.loc[current_mask]
        available_global = global_history.loc[
            global_history["available_date"] < decision_date, "ic"
        ].dropna()
        global_mean = float(available_global.mean())
        for region in sorted(current[region_column].unique()):
            available_region = regional_history.loc[
                regional_history["region"].eq(region)
                & (regional_history["available_date"] < decision_date),
                "ic",
            ].dropna()
            history_count = len(available_region)
            raw_mean = float(available_region.mean()) if history_count else np.nan
            raw_standard_deviation = (
                float(available_region.std(ddof=1)) if history_count >= 2 else np.nan
            )
            if history_count >= minimum_history_periods and np.isfinite(global_mean):
                shrunken_mean = (
                    history_count * raw_mean + prior_strength_periods * global_mean
                ) / (history_count + prior_strength_periods)
                denominator = max(raw_standard_deviation, ic_standard_deviation_floor)
                shrunken_icir = shrunken_mean / denominator * np.sqrt(12.0)
                confidence = float(np.clip(shrunken_icir / confidence_icir_scale, 0.0, 1.0))
            else:
                shrunken_mean = np.nan
                shrunken_icir = np.nan
                confidence = 0.0
            test.loc[current_mask & test[region_column].eq(region), confidence_column] = (
                confidence
            )
            rows.append(
                {
                    "fold": fold,
                    "decision_date": decision_date,
                    "grid": grid,
                    "region": region,
                    "history_periods": history_count,
                    "global_history_periods": len(available_global),
                    "raw_mean_ic": raw_mean,
                    "global_mean_ic": global_mean,
                    "raw_ic_standard_deviation": raw_standard_deviation,
                    "shrunken_mean_ic": shrunken_mean,
                    "shrunken_icir": shrunken_icir,
                    "confidence": confidence,
                }
            )
        current_regional = _regional_events(
            current,
            grid=grid,
            grids=grids,
            score_column=score_column,
            target_column=target_column,
            minimum_assets=minimum_assets,
        )
        current_global = _global_events(
            current,
            score_column=score_column,
            target_column=target_column,
            minimum_assets=minimum_assets,
        )
        regional_history = pd.concat(
            [regional_history, current_regional], ignore_index=True
        )
        global_history = pd.concat([global_history, current_global], ignore_index=True)
    if test[confidence_column].isna().any():
        raise ValueError(f"Confidence assignment failed for grid {grid}.")
    return test, rows


def _regional_events(
    frame: pd.DataFrame,
    *,
    grid: str,
    grids: Mapping[str, tuple[str, str]],
    score_column: str,
    target_column: str,
    minimum_assets: int,
) -> pd.DataFrame:
    metrics = regional_monthly_ic(
        frame,
        grids={grid: grids[grid]},
        score_column=score_column,
        target_column=target_column,
        minimum_assets=minimum_assets,
    )
    availability = frame.groupby("decision_date", observed=True)["label_end_date"].max()
    metrics["available_date"] = metrics["decision_date"].map(availability)
    return metrics[["decision_date", "available_date", "region", "ic"]]


def _global_events(
    frame: pd.DataFrame,
    *,
    score_column: str,
    target_column: str,
    minimum_assets: int,
) -> pd.DataFrame:
    metrics = cross_sectional_spearman(
        frame,
        date_column="decision_date",
        score_column=score_column,
        target_column=target_column,
        minimum_assets=minimum_assets,
    )
    availability = frame.groupby("decision_date", observed=True)["label_end_date"].max()
    metrics["available_date"] = metrics["decision_date"].map(availability)
    return metrics[["decision_date", "available_date", "ic"]]
