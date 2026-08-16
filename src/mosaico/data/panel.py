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
            # Universe membership is frozen before execution/label prices are read.
            # This prevents future tradability or delisting information from changing
            # the cross-section that was knowable at the decision cutoff.
            snapshots.append(self._attach_labels(selected, asset_frames, market, period))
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
        rows: list[dict[str, object]] = []
        for asset, frame in asset_frames.items():
            features = self.engineer.compute(frame, market, period.decision_date)
            if features is None:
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
                }
            )
        return pd.DataFrame(rows)

    def _attach_labels(
        self,
        selected: pd.DataFrame,
        asset_frames: dict[str, pd.DataFrame],
        market: pd.DataFrame,
        period: RebalancePeriod,
    ) -> pd.DataFrame:
        """Attach outcomes only after the contemporaneous universe is frozen."""

        market_execution = self._open_at(market, period.execution_date)
        market_label_end = self._open_at(market, period.label_end_date)
        if market_execution is None or market_label_end is None or market_execution <= 0:
            raise ValueError("Série de mercado incompleta para o período de label")
        realized_market_return = market_label_end / market_execution - 1.0

        labeled = selected.copy()
        realized_returns: list[float] = []
        targets: list[float] = []
        execution_available: list[bool] = []
        label_price_sources: list[str] = []
        for row in labeled.itertuples(index=False):
            frame = asset_frames[str(row.asset)]
            execution_open = self._open_at(frame, period.execution_date)
            if execution_open is None or execution_open <= 0:
                # The asset was selected at t, but the next-open order could not be
                # filled. Keep it in the decision universe and model P&L as cash.
                realized_returns.append(0.0)
                targets.append(np.nan)
                execution_available.append(False)
                label_price_sources.append("unfilled_cash")
                continue

            label_end_open = self._open_at(frame, period.label_end_date)
            source = "next_open"
            if label_end_open is None or label_end_open <= 0:
                label_end_open = self._last_close_between(
                    frame, period.execution_date, period.label_end_date
                )
                source = "last_available_close"
            if label_end_open is None or label_end_open <= 0:
                # This should be rare after an observed fill. Preserve the selected
                # row and exclude only its unknown outcome from training/inference.
                realized_returns.append(0.0)
                targets.append(np.nan)
                execution_available.append(True)
                label_price_sources.append("missing_mark_cash_proxy")
                continue

            realized_return = label_end_open / execution_open - 1.0
            target = realized_return - float(row.beta_252d) * realized_market_return
            realized_returns.append(float(realized_return))
            targets.append(float(target) if np.isfinite(target) else np.nan)
            execution_available.append(True)
            label_price_sources.append(source)

        labeled["target_residual_return"] = targets
        labeled["realized_return"] = realized_returns
        labeled["realized_market_return"] = realized_market_return
        labeled["execution_available"] = execution_available
        labeled["label_price_source"] = label_price_sources
        labeled["universe_frozen_before_labels"] = True
        return labeled

    @staticmethod
    def _open_at(prices: pd.DataFrame, date: pd.Timestamp) -> float | None:
        matches = prices.loc[pd.to_datetime(prices["date"]) == date, "open"]
        if matches.empty:
            return None
        value = float(matches.iloc[-1])
        return value if np.isfinite(value) else None

    @staticmethod
    def _last_close_between(
        prices: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp
    ) -> float | None:
        dates = pd.to_datetime(prices["date"])
        matches = prices.loc[(dates >= start) & (dates <= end), "close"].dropna()
        if matches.empty:
            return None
        value = float(matches.iloc[-1])
        return value if np.isfinite(value) else None
