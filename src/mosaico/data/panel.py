from __future__ import annotations

import numpy as np
import pandas as pd

from mosaico.config.schemas import ExperimentConfig
from mosaico.data.calendar import MonthlyRebalanceCalendar, RebalancePeriod
from mosaico.data.contracts import PointInTimeContract
from mosaico.data.quality import DataQualityAuditor
from mosaico.data.universe import UniverseBuilder
from mosaico.features.market import MarketFeatureEngineer
from mosaico.features.preprocessing import CrossSectionalTransformer


class PointInTimePanelBuilder:
    """Build one row per asset and decision with future returns kept as labels."""

    RAW_FEATURES = [
        "volatility_63d",
        "residual_momentum_12_1",
        "log_median_traded_value_63d",
    ]

    def __init__(self, config: ExperimentConfig) -> None:
        self.config = config
        self.engineer = MarketFeatureEngineer(config.features)
        self.universe = UniverseBuilder(config.data)
        self.transformer = CrossSectionalTransformer(
            config.features.winsor_lower_quantile,
            config.features.winsor_upper_quantile,
        )
        self.contract = PointInTimeContract(config.features.minimum_cross_section)

    def build(self, prices: pd.DataFrame) -> pd.DataFrame:
        DataQualityAuditor.assert_monotonic_prices(prices)
        market = prices.loc[prices["asset"] == self.config.data.market_ticker].copy()
        assets = prices.loc[prices["asset"] != self.config.data.market_ticker].copy()
        if market.empty:
            raise ValueError(f"Série de mercado ausente: {self.config.data.market_ticker}")
        asset_frames = {
            str(asset): frame.sort_values("date").reset_index(drop=True)
            for asset, frame in assets.groupby("asset", sort=False, observed=True)
        }

        snapshots: list[pd.DataFrame] = []
        for period in MonthlyRebalanceCalendar.build(market):
            snapshot = self._build_snapshot(asset_frames, market, period)
            if len(snapshot) < self.config.features.minimum_cross_section:
                continue
            selected = self.universe.select(snapshot)
            if len(selected) < self.config.features.minimum_cross_section:
                continue
            snapshots.append(selected)
        if not snapshots:
            raise ValueError("Nenhuma cross-section elegível foi construída")

        panel = pd.concat(snapshots, ignore_index=True)
        panel = self.transformer.transform(panel, self.RAW_FEATURES)
        panel = panel.sort_values(["decision_date", "asset"]).reset_index(drop=True)
        self.contract.validate_panel(panel)
        return panel

    def _build_snapshot(
        self,
        asset_frames: dict[str, pd.DataFrame],
        market: pd.DataFrame,
        period: RebalancePeriod,
    ) -> pd.DataFrame:
        market_execution = self._open_at(market, period.execution_date)
        market_label_end = self._open_at(market, period.label_end_date)
        if market_execution is None or market_label_end is None:
            return pd.DataFrame()
        realized_market_return = market_label_end / market_execution - 1.0

        rows: list[dict[str, object]] = []
        for asset, frame in asset_frames.items():
            features = self.engineer.compute(frame, market, period.decision_date)
            if features is None:
                continue
            execution_open = self._open_at(frame, period.execution_date)
            label_end_open = self._open_at(frame, period.label_end_date)
            if execution_open is None or label_end_open is None or execution_open <= 0:
                continue
            realized_return = label_end_open / execution_open - 1.0
            target = realized_return - features.beta_252d * realized_market_return
            if not np.isfinite(target):
                continue
            rows.append(
                {
                    "decision_date": period.decision_date,
                    "asset": asset,
                    "information_cutoff": period.decision_date,
                    "source_max_timestamp": features.source_max_timestamp,
                    "execution_date": period.execution_date,
                    "label_end_date": period.label_end_date,
                    "volatility_63d": features.volatility_63d,
                    "beta_252d": features.beta_252d,
                    "residual_momentum_12_1": features.residual_momentum_12_1,
                    "log_median_traded_value_63d": (features.log_median_traded_value_63d),
                    "close": features.close,
                    "history_days": features.history_days,
                    "target_residual_return": target,
                    "realized_return": realized_return,
                    "realized_market_return": realized_market_return,
                }
            )
        return pd.DataFrame(rows)

    @staticmethod
    def _open_at(prices: pd.DataFrame, date: pd.Timestamp) -> float | None:
        matches = prices.loc[pd.to_datetime(prices["date"]) == date, "open"]
        if matches.empty:
            return None
        value = float(matches.iloc[-1])
        return value if np.isfinite(value) else None
