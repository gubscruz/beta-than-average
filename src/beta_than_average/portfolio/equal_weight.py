"""Deterministic equal-weighted long-short portfolio construction."""

from __future__ import annotations

import numpy as np
import pandas as pd


def build_equal_weight_deciles(
    predictions: pd.DataFrame,
    *,
    date_column: str,
    symbol_column: str,
    score_column: str,
    tail_fraction: float,
    gross_exposure: float,
) -> pd.DataFrame:
    """Assign equal weights to the bottom and top score tails on every date."""

    if not 0 < tail_fraction <= 0.5:
        raise ValueError("tail_fraction must be in (0, 0.5].")
    if gross_exposure <= 0:
        raise ValueError("gross_exposure must be positive.")
    required = {date_column, symbol_column, score_column}
    missing = sorted(required.difference(predictions.columns))
    if missing:
        raise ValueError(f"Missing portfolio columns: {', '.join(missing)}.")
    if predictions.duplicated([date_column, symbol_column]).any():
        raise ValueError("Portfolio input contains duplicate date-symbol keys.")

    weighted: list[pd.DataFrame] = []
    for _, cross_section in predictions.groupby(date_column, sort=True, observed=True):
        valid = cross_section.dropna(subset=[score_column]).copy()
        tail_count = max(1, int(np.floor(len(valid) * tail_fraction)))
        if 2 * tail_count > len(valid):
            raise ValueError("Cross section is too small for non-overlapping tails.")
        ordered = valid.sort_values([score_column, symbol_column], kind="stable")
        ordered["weight"] = 0.0
        ordered["side"] = "not_selected"
        short_index = ordered.index[:tail_count]
        long_index = ordered.index[-tail_count:]
        side_exposure = gross_exposure / 2.0
        ordered.loc[short_index, "weight"] = -side_exposure / tail_count
        ordered.loc[short_index, "side"] = "short"
        ordered.loc[long_index, "weight"] = side_exposure / tail_count
        ordered.loc[long_index, "side"] = "long"
        weighted.append(ordered)

    if not weighted:
        raise ValueError("Portfolio input contains no valid cross section.")
    return (
        pd.concat(weighted)
        .sort_values([date_column, symbol_column], kind="stable")
        .reset_index(drop=True)
    )


def portfolio_returns_with_costs(
    weighted: pd.DataFrame,
    *,
    date_column: str,
    symbol_column: str,
    return_column: str,
    cost_bps: tuple[float, ...],
) -> pd.DataFrame:
    """Aggregate portfolio returns and charge costs on one-way weight turnover."""

    required = {date_column, symbol_column, return_column, "weight"}
    missing = sorted(required.difference(weighted.columns))
    if missing:
        raise ValueError(f"Missing return columns: {', '.join(missing)}.")
    if not cost_bps or any(cost < 0 for cost in cost_bps):
        raise ValueError("cost_bps must contain non-negative values.")
    if weighted[list(required)].isna().any().any():
        raise ValueError("Portfolio return input contains missing required values.")

    ordered_dates = tuple(sorted(weighted[date_column].unique()))
    previous_weights: dict[str, float] = {}
    rows: list[dict[str, float | object]] = []
    for date_value in ordered_dates:
        current = weighted.loc[weighted[date_column] == date_value]
        current_weights = dict(zip(current[symbol_column], current["weight"], strict=True))
        all_symbols = set(previous_weights) | set(current_weights)
        turnover = sum(
            abs(current_weights.get(symbol, 0.0) - previous_weights.get(symbol, 0.0))
            for symbol in all_symbols
        )
        gross_return = float((current["weight"] * current[return_column]).sum())
        row: dict[str, float | object] = {
            date_column: date_value,
            "gross_return": gross_return,
            "turnover": float(turnover),
            "long_count": int((current["weight"] > 0).sum()),
            "short_count": int((current["weight"] < 0).sum()),
            "net_exposure": float(current["weight"].sum()),
            "gross_exposure": float(current["weight"].abs().sum()),
        }
        for cost in cost_bps:
            row[cost_column_name(cost)] = gross_return - turnover * cost / 10_000.0
        rows.append(row)
        previous_weights = current_weights
    return pd.DataFrame(rows)


def cost_column_name(cost_bps: float) -> str:
    """Return a stable result-column name for a transaction-cost assumption."""

    value = float(cost_bps)
    suffix = str(int(value)) if value.is_integer() else str(value).replace(".", "p")
    return f"net_return_{suffix}bps"
