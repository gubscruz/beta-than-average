from __future__ import annotations

import numpy as np
import pandas as pd


class EqualWeightDecilePortfolio:
    def __init__(self, tail_fraction: float, gross_exposure: float) -> None:
        self.tail_fraction = tail_fraction
        self.gross_exposure = gross_exposure

    def construct(self, predictions: pd.DataFrame) -> pd.Series:
        if predictions.empty:
            raise ValueError("Não é possível construir carteira sem previsões")
        ordered = predictions.sort_values(["score", "asset"])
        assets_per_side = max(1, int(np.floor(len(ordered) * self.tail_fraction)))
        if 2 * assets_per_side > len(ordered):
            raise ValueError("Cross-section pequena demais para caudas disjuntas")
        short_assets = ordered.head(assets_per_side)["asset"]
        long_assets = ordered.tail(assets_per_side)["asset"]
        side_exposure = self.gross_exposure / 2.0
        weights = pd.Series(0.0, index=ordered["asset"], dtype=float, name="weight")
        weights.loc[long_assets] = side_exposure / assets_per_side
        weights.loc[short_assets] = -side_exposure / assets_per_side
        return weights


class LinearTransactionCostModel:
    def __init__(self, cost_bps: float) -> None:
        self.cost_rate = cost_bps / 10_000.0

    def evaluate(self, current: pd.Series, previous: pd.Series) -> tuple[float, float]:
        assets = current.index.union(previous.index)
        aligned_current = current.reindex(assets, fill_value=0.0)
        aligned_previous = previous.reindex(assets, fill_value=0.0)
        turnover = float((aligned_current - aligned_previous).abs().sum())
        return turnover, turnover * self.cost_rate
