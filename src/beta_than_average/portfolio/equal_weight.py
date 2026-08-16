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
    rebalance_column: str | None = None,
    turnover_reference_bps: float = 10.0,
) -> pd.DataFrame:
    """Simulate a self-financing portfolio with drift-aware one-way turnover.

    Input weights are targets on rebalance dates. Between rebalances, positions
    drift with asset returns; unavailable holdings are liquidated into cash. The
    generic return, turnover and exposure columns follow ``turnover_reference_bps``;
    every cost scenario is nevertheless simulated on its own net-capital path.
    """

    required = {date_column, symbol_column, return_column, "weight"}
    missing = sorted(required.difference(weighted.columns))
    if missing:
        raise ValueError(f"Missing return columns: {', '.join(missing)}.")
    if not cost_bps or any(cost < 0 for cost in cost_bps):
        raise ValueError("cost_bps must contain non-negative values.")
    if turnover_reference_bps not in cost_bps:
        if len(cost_bps) == 1:
            turnover_reference_bps = cost_bps[0]
        else:
            raise ValueError("turnover_reference_bps must be included in cost_bps.")
    if rebalance_column is not None:
        if rebalance_column not in weighted.columns:
            raise ValueError(f"Missing rebalance column: {rebalance_column}.")
        if weighted[rebalance_column].isna().any():
            raise ValueError("Portfolio rebalance input contains missing values.")
    if weighted[list(required)].isna().any().any():
        raise ValueError("Portfolio return input contains missing required values.")

    ordered_dates = tuple(sorted(weighted[date_column].unique()))
    scenarios = {float(cost): {"pretrade_weights": {}} for cost in cost_bps}
    scenario_rows: dict[float, list[dict[str, float | object]]] = {
        float(cost): [] for cost in cost_bps
    }
    for date_value in ordered_dates:
        current = weighted.loc[weighted[date_column] == date_value]
        returns = dict(zip(current[symbol_column], current[return_column], strict=True))
        should_rebalance = (
            True if rebalance_column is None else bool(current[rebalance_column].iloc[0])
        )
        if rebalance_column is not None and current[rebalance_column].nunique() != 1:
            raise ValueError("Rebalance flag must be constant within each date.")
        targets = dict(zip(current[symbol_column], current["weight"], strict=True))
        for cost in cost_bps:
            cost_value = float(cost)
            pretrade = scenarios[cost_value]["pretrade_weights"]
            if should_rebalance:
                current_weights = targets
                all_symbols = set(pretrade) | set(current_weights)
                turnover = sum(
                    abs(current_weights.get(symbol, 0.0) - pretrade.get(symbol, 0.0))
                    for symbol in all_symbols
                )
            else:
                current_weights = {
                    symbol: weight for symbol, weight in pretrade.items() if symbol in returns
                }
                turnover = sum(
                    abs(weight) for symbol, weight in pretrade.items() if symbol not in returns
                )
            gross_return = float(
                sum(weight * returns[symbol] for symbol, weight in current_weights.items())
            )
            net_return = gross_return - turnover * cost_value / 10_000.0
            if 1.0 + net_return <= 0:
                raise ValueError("Portfolio capital became non-positive.")
            post_return_weights = {
                symbol: weight * (1.0 + returns[symbol]) / (1.0 + net_return)
                for symbol, weight in current_weights.items()
                if weight != 0.0
            }
            scenarios[cost_value]["pretrade_weights"] = post_return_weights
            scenario_rows[cost_value].append(
                {
                    date_column: date_value,
                    "gross_return": gross_return,
                    "turnover": float(turnover),
                    "long_count": int(sum(weight > 0 for weight in current_weights.values())),
                    "short_count": int(sum(weight < 0 for weight in current_weights.values())),
                    "net_exposure": float(sum(current_weights.values())),
                    "gross_exposure": float(
                        sum(abs(weight) for weight in current_weights.values())
                    ),
                    cost_column_name(cost_value): net_return,
                }
            )

    reference = pd.DataFrame(scenario_rows[float(turnover_reference_bps)])
    for cost in cost_bps:
        cost_value = float(cost)
        scenario = pd.DataFrame(scenario_rows[cost_value])
        net_column = cost_column_name(cost_value)
        reference[net_column] = scenario[net_column]
        reference[f"turnover_{_cost_suffix(cost_value)}bps"] = scenario["turnover"]
    return reference


def cost_column_name(cost_bps: float) -> str:
    """Return a stable result-column name for a transaction-cost assumption."""

    value = float(cost_bps)
    return f"net_return_{_cost_suffix(value)}bps"


def turnover_column_name(cost_bps: float) -> str:
    """Return the cost-path-specific turnover column name."""

    return f"turnover_{_cost_suffix(float(cost_bps))}bps"


def _cost_suffix(cost_bps: float) -> str:
    return str(int(cost_bps)) if cost_bps.is_integer() else str(cost_bps).replace(".", "p")
