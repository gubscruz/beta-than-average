from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mosaico.config.schemas import FeatureConfig


@dataclass(frozen=True)
class MarketFeatures:
    volatility_63d: float
    beta_252d: float
    residual_momentum_12_1: float
    log_median_traded_value_63d: float
    close: float
    history_days: int
    source_max_timestamp: pd.Timestamp


class MarketFeatureEngineer:
    """Compute price/volume features using observations no later than cutoff."""

    def __init__(self, config: FeatureConfig) -> None:
        self.config = config

    def compute(
        self,
        asset_prices: pd.DataFrame,
        market_prices: pd.DataFrame,
        cutoff: pd.Timestamp,
    ) -> MarketFeatures | None:
        asset = asset_prices.loc[pd.to_datetime(asset_prices["date"]) <= cutoff].copy()
        market = market_prices.loc[pd.to_datetime(market_prices["date"]) <= cutoff].copy()
        if asset.empty or market.empty:
            return None
        asset = asset.sort_values("date")
        market = market.sort_values("date")
        if pd.Timestamp(asset["date"].iloc[-1]) != cutoff:
            return None

        joined = asset.loc[:, ["date", "close"]].merge(
            market.loc[:, ["date", "close"]], on="date", suffixes=("_asset", "_market")
        )
        joined["asset_return"] = joined["close_asset"].pct_change(fill_method=None)
        joined["market_return"] = joined["close_market"].pct_change(fill_method=None)
        returns = joined.dropna(subset=["asset_return", "market_return"])
        required = max(
            self.config.beta_lookback_days,
            self.config.momentum_lookback_days,
            self.config.volatility_lookback_days,
        )
        if len(returns) < required:
            return None

        beta_window = returns.tail(self.config.beta_lookback_days)
        market_variance = float(beta_window["market_return"].var(ddof=1))
        if not np.isfinite(market_variance) or market_variance <= 1e-12:
            return None
        beta = float(
            beta_window[["asset_return", "market_return"]].cov().iloc[0, 1] / market_variance
        )

        volatility = float(
            returns["asset_return"].tail(self.config.volatility_lookback_days).std(ddof=1)
            * np.sqrt(252.0)
        )
        momentum_window = returns.tail(self.config.momentum_lookback_days).head(
            self.config.momentum_lookback_days - self.config.momentum_skip_days
        )
        residual_returns = momentum_window["asset_return"] - beta * momentum_window["market_return"]
        residual_momentum = float(np.prod(1.0 + residual_returns.to_numpy()) - 1.0)

        liquidity_window = asset.tail(self.config.liquidity_lookback_days)
        median_traded_value = float(
            (liquidity_window["close"] * liquidity_window["volume"]).median()
        )
        if not np.isfinite(median_traded_value) or median_traded_value < 0:
            return None

        values = [volatility, beta, residual_momentum, median_traded_value]
        if not all(np.isfinite(value) for value in values):
            return None
        return MarketFeatures(
            volatility_63d=volatility,
            beta_252d=beta,
            residual_momentum_12_1=residual_momentum,
            log_median_traded_value_63d=float(np.log1p(median_traded_value)),
            close=float(asset["close"].iloc[-1]),
            history_days=len(asset),
            source_max_timestamp=pd.Timestamp(asset["date"].iloc[-1]),
        )
