"""Predefined binary economic grids with deterministic cross-sectional splits."""

from __future__ import annotations

from collections.abc import Mapping

import pandas as pd

from beta_than_average.validation.metrics import cross_sectional_spearman


def assign_fixed_regions(
    frame: pd.DataFrame,
    *,
    grids: Mapping[str, tuple[str, str]],
    date_column: str = "decision_date",
    symbol_column: str = "symbol",
) -> pd.DataFrame:
    """Assign low/high bins using only each decision-date cross section."""

    required = {
        date_column,
        symbol_column,
        *(feature for pair in grids.values() for feature in pair),
    }
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"Missing fixed-region columns: {', '.join(missing)}.")
    if frame.duplicated([date_column, symbol_column]).any():
        raise ValueError("Fixed-region input contains duplicate date-symbol keys.")
    if not grids:
        raise ValueError("At least one fixed region grid is required.")

    result = frame.copy()
    for grid_name, (first_feature, second_feature) in grids.items():
        bin_columns = []
        for feature in (first_feature, second_feature):
            bin_column = f"_{grid_name}_{feature}_bin"
            result[bin_column] = _deterministic_binary_bin(
                result,
                feature=feature,
                date_column=date_column,
                symbol_column=symbol_column,
            )
            bin_columns.append(bin_column)
        result[f"region_{grid_name}"] = (
            first_feature
            + "="
            + result[bin_columns[0]]
            + "|"
            + second_feature
            + "="
            + result[bin_columns[1]]
        )
        result = result.drop(columns=bin_columns)
    return result


def regional_monthly_ic(
    frame: pd.DataFrame,
    *,
    grids: Mapping[str, tuple[str, str]],
    score_column: str,
    target_column: str,
    minimum_assets: int,
    date_column: str = "decision_date",
) -> pd.DataFrame:
    """Compute one IC per date and predefined region without pooling assets over time."""

    rows: list[pd.DataFrame] = []
    for grid_name in grids:
        region_column = f"region_{grid_name}"
        if region_column not in frame:
            raise ValueError(f"Missing assigned region column: {region_column}.")
        for region, region_frame in frame.groupby(region_column, sort=True, observed=True):
            metrics = cross_sectional_spearman(
                region_frame,
                date_column=date_column,
                score_column=score_column,
                target_column=target_column,
                minimum_assets=minimum_assets,
            )
            metrics.insert(0, "region", region)
            metrics.insert(0, "grid", grid_name)
            rows.append(metrics)
    if not rows:
        raise ValueError("No regional IC series could be formed.")
    return pd.concat(rows, ignore_index=True)


def _deterministic_binary_bin(
    frame: pd.DataFrame,
    *,
    feature: str,
    date_column: str,
    symbol_column: str,
) -> pd.Series:
    labels = pd.Series(index=frame.index, dtype="object")
    for _, cross_section in frame.groupby(date_column, sort=True, observed=True):
        if cross_section[feature].isna().any():
            raise ValueError(
                f"Feature {feature} contains missing values in a region cross section."
            )
        ordered = cross_section.sort_values([feature, symbol_column], kind="stable")
        low_count = len(ordered) // 2
        labels.loc[ordered.index[:low_count]] = "low"
        labels.loc[ordered.index[low_count:]] = "high"
    return labels
