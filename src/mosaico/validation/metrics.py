from __future__ import annotations

import numpy as np
import pandas as pd


def performance_table(monthly_returns: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, float | str]] = []
    for column, label in (("gross_return", "D10-D1 bruto"), ("net_return", "D10-D1 líquido")):
        returns = monthly_returns[column].dropna().astype(float)
        annual_return = float((1.0 + returns).prod() ** (12.0 / len(returns)) - 1.0)
        annualized_mean = float(returns.mean() * 12.0)
        annual_volatility = float(returns.std(ddof=1) * np.sqrt(12.0))
        sharpe = annualized_mean / annual_volatility if annual_volatility > 0 else np.nan
        wealth = (1.0 + returns).cumprod()
        drawdown = wealth / wealth.cummax() - 1.0
        rows.append(
            {
                "portfolio": label,
                "annualized_return": annual_return,
                "annualized_volatility": annual_volatility,
                "sharpe": sharpe,
                "max_drawdown": float(drawdown.min()),
                "average_monthly_turnover": float(monthly_returns["turnover"].mean()),
                "mean_ic": float(monthly_returns["ic_spearman"].mean()),
            }
        )
    return pd.DataFrame(rows).set_index("portfolio")


def comparative_performance_table(monthly_returns: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, float | int | str]] = []
    strategies = {
        "ridge_global": "Ridge global D10-D1",
        "fixed_regions": "Grupos fixos + confiança",
    }
    for prefix, label in strategies.items():
        returns = monthly_returns[f"{prefix}_net_return"].dropna().astype(float)
        annualized_return = float((1.0 + returns).prod() ** (12.0 / len(returns)) - 1.0)
        annualized_mean = float(returns.mean() * 12.0)
        annualized_volatility = float(returns.std(ddof=1) * np.sqrt(12.0))
        sharpe = (
            annualized_mean / annualized_volatility
            if annualized_volatility > 0
            else np.nan
        )
        wealth = (1.0 + returns).cumprod()
        drawdown = wealth / wealth.cummax() - 1.0
        rows.append(
            {
                "portfolio": label,
                "annualized_return": annualized_return,
                "annualized_volatility": annualized_volatility,
                "sharpe": sharpe,
                "max_drawdown": float(drawdown.min()),
                "average_monthly_turnover": float(
                    monthly_returns[f"{prefix}_turnover"].mean()
                ),
                "mean_ic": float(monthly_returns[f"{prefix}_ic"].mean()),
                "months": len(returns),
            }
        )
    return pd.DataFrame(rows).set_index("portfolio")


def multi_strategy_performance_table(
    monthly_returns: pd.DataFrame,
    strategies: dict[str, str],
) -> pd.DataFrame:
    rows: list[dict[str, float | int | str]] = []
    for prefix, label in strategies.items():
        returns = monthly_returns[f"{prefix}_net_return"].dropna().astype(float)
        annualized_return = float((1.0 + returns).prod() ** (12.0 / len(returns)) - 1.0)
        annualized_volatility = float(returns.std(ddof=1) * np.sqrt(12.0))
        sharpe = (
            float(returns.mean() / returns.std(ddof=1) * np.sqrt(12.0))
            if returns.std(ddof=1) > 0
            else np.nan
        )
        wealth = (1.0 + returns).cumprod()
        drawdown = wealth / wealth.cummax() - 1.0
        rows.append(
            {
                "portfolio": label,
                "annualized_return": annualized_return,
                "annualized_volatility": annualized_volatility,
                "sharpe": sharpe,
                "max_drawdown": float(drawdown.min()),
                "average_monthly_turnover": float(
                    monthly_returns[f"{prefix}_turnover"].mean()
                ),
                "mean_ic": float(monthly_returns[f"{prefix}_ic"].mean()),
                "months": len(returns),
            }
        )
    return pd.DataFrame(rows).set_index("portfolio")
