from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class DataQualityReport:
    rows: int
    assets: int
    decision_dates: int
    first_decision: pd.Timestamp
    last_decision: pd.Timestamp
    missing_by_column: dict[str, int]


class DataQualityAuditor:
    @staticmethod
    def summarize(panel: pd.DataFrame) -> DataQualityReport:
        decisions = pd.to_datetime(panel["decision_date"])
        return DataQualityReport(
            rows=len(panel),
            assets=int(panel["asset"].nunique()),
            decision_dates=int(decisions.nunique()),
            first_decision=decisions.min(),
            last_decision=decisions.max(),
            missing_by_column={key: int(value) for key, value in panel.isna().sum().items()},
        )

    @staticmethod
    def assert_monotonic_prices(prices: pd.DataFrame) -> None:
        required = {"date", "asset", "open", "close", "volume"}
        missing = required.difference(prices.columns)
        if missing:
            raise ValueError(f"Preços sem colunas obrigatórias: {sorted(missing)}")
        if prices.duplicated(["date", "asset"]).any():
            raise ValueError("Preços contêm chaves ativo-data duplicadas")
        for asset, frame in prices.groupby("asset", sort=False, observed=True):
            if not pd.to_datetime(frame["date"]).is_monotonic_increasing:
                raise ValueError(f"Datas não monotônicas para {asset}")
