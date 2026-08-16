from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from mosaico.models.regions import REGION_NAMES


class ConfidenceConfig(Protocol):
    @property
    def minimum_assets_per_group(self) -> int: ...

    @property
    def minimum_periods(self) -> int: ...

    @property
    def shrinkage_strength(self) -> float: ...

    @property
    def ic_standard_deviation_floor(self) -> float: ...

    @property
    def icir_reference(self) -> float: ...


@dataclass(frozen=True)
class RegionConfidenceResult:
    period_ic: pd.DataFrame
    summary: pd.DataFrame


class RegionConfidenceEstimator:
    """Estimate bounded region confidence from validation-only Spearman ICs."""

    def __init__(
        self,
        config: ConfidenceConfig,
        region_names: tuple[str, ...] = REGION_NAMES,
    ) -> None:
        self.config = config
        self.region_names = region_names

    def estimate(self, validation: pd.DataFrame) -> RegionConfidenceResult:
        period_ic = self.calculate_period_ic(validation)
        return RegionConfidenceResult(period_ic, self.summarize(period_ic))

    def calculate_period_ic(self, predictions: pd.DataFrame) -> pd.DataFrame:
        required = {"decision_date", "region", "score", "target_residual_return"}
        missing = sorted(required.difference(predictions.columns))
        if missing:
            raise ValueError(f"Colunas ausentes para IC por grupo: {missing}")

        rows: list[dict[str, object]] = []
        grouped = predictions.groupby(["decision_date", "region"], observed=True)
        for (decision_date, region), frame in grouped:
            valid = frame.dropna(subset=["score", "target_residual_return"])
            asset_count = len(valid)
            ic = np.nan
            if (
                asset_count >= self.config.minimum_assets_per_group
                and valid["score"].nunique() > 1
                and valid["target_residual_return"].nunique() > 1
            ):
                statistic = spearmanr(
                    valid["score"], valid["target_residual_return"], nan_policy="omit"
                ).statistic
                if np.isfinite(statistic):
                    ic = float(statistic)
            rows.append(
                {
                    "decision_date": pd.Timestamp(decision_date),
                    "region": str(region),
                    "assets": asset_count,
                    "ic_spearman": ic,
                    "meets_asset_minimum": (
                        asset_count >= self.config.minimum_assets_per_group
                    ),
                }
            )
        return pd.DataFrame(rows).sort_values(["decision_date", "region"])

    def summarize(self, period_ic: pd.DataFrame) -> pd.DataFrame:
        rows: list[dict[str, object]] = []
        for region in self.region_names:
            values = period_ic.loc[
                period_ic["region"] == region, "ic_spearman"
            ].dropna()
            periods = len(values)
            mean_ic = float(values.mean()) if periods else np.nan
            standard_deviation = float(values.std(ddof=1)) if periods > 1 else np.nan
            hit_rate = float((values > 0).mean()) if periods else np.nan
            icir_raw = (
                mean_ic / standard_deviation
                if periods > 1
                and np.isfinite(standard_deviation)
                and standard_deviation > 1e-12
                else np.nan
            )
            shrinkage_factor = periods / (periods + self.config.shrinkage_strength)
            shrunk_mean_ic = mean_ic * shrinkage_factor if periods else np.nan
            denominator = (
                max(standard_deviation, self.config.ic_standard_deviation_floor)
                if np.isfinite(standard_deviation)
                else np.nan
            )
            icir_shrunk = (
                shrunk_mean_ic / denominator
                if periods >= self.config.minimum_periods
                and np.isfinite(shrunk_mean_ic)
                and np.isfinite(denominator)
                else np.nan
            )
            confidence = (
                float(
                    np.clip(
                        max(float(icir_shrunk), 0.0) / self.config.icir_reference,
                        0.0,
                        1.0,
                    )
                )
                if np.isfinite(icir_shrunk)
                else 0.0
            )
            rows.append(
                {
                    "region": region,
                    "periods": periods,
                    "mean_ic": mean_ic,
                    "ic_standard_deviation": standard_deviation,
                    "hit_rate": hit_rate,
                    "icir_raw": icir_raw,
                    "shrinkage_factor": shrinkage_factor,
                    "shrunk_mean_ic": shrunk_mean_ic,
                    "icir_shrunk": icir_shrunk,
                    "confidence": confidence,
                    "eligible": periods >= self.config.minimum_periods
                    and confidence > 0.0,
                }
            )
        return pd.DataFrame(rows)
