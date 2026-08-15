"""Metrics kept separate from model fitting and portfolio construction."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


def cross_sectional_spearman(
    frame: pd.DataFrame,
    *,
    date_column: str,
    score_column: str,
    target_column: str,
    minimum_assets: int,
) -> pd.DataFrame:
    """Compute one Spearman IC per date, never pooling cross sections."""

    if minimum_assets < 3:
        raise ValueError("minimum_assets must be at least 3.")
    required = {date_column, score_column, target_column}
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"Missing IC columns: {', '.join(missing)}.")

    rows: list[dict[str, object]] = []
    for decision_date, cross_section in frame.groupby(date_column, sort=True, observed=True):
        valid = cross_section[[score_column, target_column]].dropna()
        asset_count = len(valid)
        if (
            asset_count < minimum_assets
            or valid[score_column].nunique() < 2
            or valid[target_column].nunique() < 2
        ):
            ic = np.nan
        else:
            ic = float(spearmanr(valid[score_column], valid[target_column]).statistic)
        rows.append({date_column: decision_date, "asset_count": asset_count, "ic": ic})
    return pd.DataFrame(rows)


def performance_summary(returns: pd.Series, turnover: pd.Series) -> dict[str, float | int]:
    """Summarize monthly returns without making an inference claim."""

    valid_returns = pd.Series(returns, dtype="float64").dropna()
    valid_turnover = pd.Series(turnover, dtype="float64").dropna()
    if valid_returns.empty:
        raise ValueError("At least one return is required.")

    wealth = (1.0 + valid_returns).cumprod()
    drawdown = wealth / wealth.cummax() - 1.0
    monthly_std = valid_returns.std(ddof=1)
    annualized_volatility = monthly_std * np.sqrt(12) if np.isfinite(monthly_std) else np.nan
    sharpe = (
        valid_returns.mean() / monthly_std * np.sqrt(12)
        if np.isfinite(monthly_std) and monthly_std > 0
        else np.nan
    )
    return {
        "months": len(valid_returns),
        "cumulative_return": float(wealth.iloc[-1] - 1.0),
        "annualized_arithmetic_return": float(valid_returns.mean() * 12),
        "annualized_volatility": float(annualized_volatility),
        "sharpe_zero_rate": float(sharpe),
        "maximum_drawdown": float(drawdown.min()),
        "hit_rate": float((valid_returns > 0).mean()),
        "mean_monthly_turnover": float(valid_turnover.mean()),
    }


def ic_summary(ic: pd.Series) -> dict[str, float | int]:
    """Summarize a monthly IC series while keeping IC and portfolio metrics separate."""

    valid = pd.Series(ic, dtype="float64").dropna()
    if valid.empty:
        raise ValueError("At least one finite IC observation is required.")
    standard_deviation = valid.std(ddof=1)
    icir = (
        valid.mean() / standard_deviation * np.sqrt(12)
        if np.isfinite(standard_deviation) and standard_deviation > 0
        else np.nan
    )
    return {
        "months": len(valid),
        "mean_ic": float(valid.mean()),
        "monthly_ic_standard_deviation": float(standard_deviation),
        "annualized_icir": float(icir),
        "positive_ic_rate": float((valid > 0).mean()),
    }
