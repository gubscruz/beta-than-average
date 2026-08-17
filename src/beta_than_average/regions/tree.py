"""Deterministic depth-two tree used to form balanced, interpretable leaves."""

from __future__ import annotations

import pandas as pd


def assign_balanced_tree_leaves(
    frame: pd.DataFrame,
    *,
    root_feature: str,
    child_feature: str,
    date_column: str = "decision_date",
    symbol_column: str = "symbol",
    output_column: str = "leaf",
) -> pd.DataFrame:
    """Split each monthly cross section in half, then split each half again."""

    required = {date_column, symbol_column, root_feature, child_feature}
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"Missing tree columns: {', '.join(missing)}.")
    if frame.duplicated([date_column, symbol_column]).any():
        raise ValueError("Tree input contains duplicate date-symbol keys.")
    if frame[[root_feature, child_feature]].isna().any().any():
        raise ValueError("Tree features contain missing values.")

    result = frame.copy()
    root_column = "_tree_root"
    child_column = "_tree_child"
    result[root_column] = _rank_halves(
        result,
        feature=root_feature,
        group_columns=(date_column,),
        symbol_column=symbol_column,
    )
    result[child_column] = _rank_halves(
        result,
        feature=child_feature,
        group_columns=(date_column, root_column),
        symbol_column=symbol_column,
    )
    result[output_column] = (
        root_feature
        + "="
        + result[root_column]
        + "|"
        + child_feature
        + "="
        + result[child_column]
    )
    return result.drop(columns=[root_column, child_column])


def _rank_halves(
    frame: pd.DataFrame,
    *,
    feature: str,
    group_columns: tuple[str, ...],
    symbol_column: str,
) -> pd.Series:
    labels = pd.Series(index=frame.index, dtype="object")
    grouper: str | list[str] = (
        group_columns[0] if len(group_columns) == 1 else list(group_columns)
    )
    for _, group in frame.groupby(grouper, sort=True, observed=True):
        ordered = group.sort_values([feature, symbol_column], kind="stable")
        low_count = len(ordered) // 2
        labels.loc[ordered.index[:low_count]] = "low"
        labels.loc[ordered.index[low_count:]] = "high"
    return labels
