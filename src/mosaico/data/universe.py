from __future__ import annotations

import numpy as np
import pandas as pd

from mosaico.config.schemas import DataConfig


class UniverseBuilder:
    """Apply only contemporaneously observable price/liquidity eligibility rules."""

    def __init__(self, config: DataConfig) -> None:
        self.config = config

    def select(self, snapshot: pd.DataFrame) -> pd.DataFrame:
        median_traded_value = np.expm1(snapshot["log_median_traded_value_63d"])
        eligible = snapshot.loc[
            (snapshot["history_days"] >= self.config.minimum_history_days)
            & (snapshot["close"] >= self.config.minimum_price_brl)
            & (median_traded_value >= self.config.minimum_median_traded_value_brl)
        ].copy()
        return eligible.nlargest(self.config.maximum_assets, "log_median_traded_value_63d")
