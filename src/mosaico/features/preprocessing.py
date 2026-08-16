from __future__ import annotations

import numpy as np
import pandas as pd


class CrossSectionalTransformer:
    """Winsorize and z-score independently inside each decision date."""

    def __init__(self, lower_quantile: float, upper_quantile: float) -> None:
        self.lower_quantile = lower_quantile
        self.upper_quantile = upper_quantile

    def transform(self, panel: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
        transformed = panel.copy()
        grouped = transformed.groupby("decision_date", sort=False, observed=True)
        for column in columns:
            transformed[column] = grouped[column].transform(self._winsorized_zscore)
        return transformed

    def _winsorized_zscore(self, values: pd.Series) -> pd.Series:
        lower = values.quantile(self.lower_quantile)
        upper = values.quantile(self.upper_quantile)
        clipped = values.clip(lower=lower, upper=upper)
        scale = clipped.std(ddof=0)
        if not np.isfinite(scale) or scale <= 1e-12:
            return pd.Series(0.0, index=values.index)
        return (clipped - clipped.mean()) / scale
