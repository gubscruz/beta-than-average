from __future__ import annotations

import numpy as np
import pandas as pd

from mosaico.config.schemas import FixedRegionConfig

REGION_NAMES = (
    "low_liquidity_low_volatility",
    "low_liquidity_high_volatility",
    "high_liquidity_low_volatility",
    "high_liquidity_high_volatility",
)


class FixedRegionSegmenter:
    """Assign four economic regions using only each date's cross-section."""

    def __init__(self, config: FixedRegionConfig) -> None:
        self.config = config

    def assign(self, frame: pd.DataFrame) -> pd.DataFrame:
        required = {
            "decision_date",
            self.config.liquidity_column,
            self.config.volatility_column,
        }
        missing = sorted(required.difference(frame.columns))
        if missing:
            raise ValueError(f"Colunas ausentes para segmentação: {missing}")

        assigned = frame.copy()
        grouped = assigned.groupby("decision_date", sort=False, observed=True)
        assigned["liquidity_cut"] = grouped[self.config.liquidity_column].transform(
            lambda values: values.quantile(self.config.split_quantile)
        )
        assigned["volatility_cut"] = grouped[self.config.volatility_column].transform(
            lambda values: values.quantile(self.config.split_quantile)
        )
        low_liquidity = (
            assigned[self.config.liquidity_column] <= assigned["liquidity_cut"]
        )
        low_volatility = (
            assigned[self.config.volatility_column] <= assigned["volatility_cut"]
        )
        assigned["region"] = np.select(
            [
                low_liquidity & low_volatility,
                low_liquidity & ~low_volatility,
                ~low_liquidity & low_volatility,
                ~low_liquidity & ~low_volatility,
            ],
            REGION_NAMES,
            default="unassigned",
        )
        if (assigned["region"] == "unassigned").any():
            raise ValueError("Existem observações sem grupo fixo")
        return assigned
