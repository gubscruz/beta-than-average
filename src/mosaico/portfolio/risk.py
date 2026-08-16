from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf


@dataclass(frozen=True)
class CovarianceEstimate:
    matrix: pd.DataFrame
    history_start: pd.Timestamp | None
    history_end: pd.Timestamp | None
    periods: int
    sufficiently_observed_assets: int
    fallback_assets: int
    shrinkage: float
    condition_number: float


class PointInTimeCovarianceEstimator:
    """Estimate monthly covariance using only labels known by the decision date."""

    def __init__(
        self,
        lookback_months: int,
        minimum_observations: int,
        variance_floor: float,
    ) -> None:
        self.lookback_months = lookback_months
        self.minimum_observations = minimum_observations
        self.variance_floor = variance_floor

    def estimate(
        self,
        panel: pd.DataFrame,
        decision_date: pd.Timestamp,
        assets: list[str],
    ) -> CovarianceEstimate:
        if not assets:
            raise ValueError("Covariância exige ao menos um ativo")
        label_end = pd.to_datetime(panel["label_end_date"])
        known = panel.loc[label_end <= decision_date].copy()
        known["decision_date"] = pd.to_datetime(known["decision_date"])
        periods = sorted(known["decision_date"].drop_duplicates().tolist())
        periods = periods[-self.lookback_months :]
        known = known.loc[known["decision_date"].isin(periods)]
        pivot = known.pivot_table(
            index="decision_date",
            columns="asset",
            values="realized_return",
            aggfunc="last",
        ).reindex(columns=assets)
        counts = pivot.notna().sum()
        sufficient = [
            asset for asset in assets if int(counts.get(asset, 0)) >= self.minimum_observations
        ]
        sample_variances = pivot.loc[:, sufficient].var(ddof=1) if sufficient else pd.Series()
        finite_variances = sample_variances[
            np.isfinite(sample_variances) & (sample_variances > self.variance_floor)
        ]
        fallback_variance = (
            float(finite_variances.median())
            if not finite_variances.empty
            else self.variance_floor
        )
        fallback_variance = max(fallback_variance, self.variance_floor)
        covariance = np.eye(len(assets), dtype=float) * fallback_variance
        shrinkage = 1.0

        if sufficient and len(pivot) >= 3:
            complete = pivot.loc[:, sufficient].copy()
            complete = complete.apply(lambda column: column.fillna(column.mean()))
            complete = complete.fillna(0.0)
            if len(sufficient) == 1:
                value = float(complete.iloc[:, 0].var(ddof=1))
                fitted = np.array([[max(value, self.variance_floor)]])
            else:
                estimator = LedoitWolf(assume_centered=False).fit(
                    complete.to_numpy(dtype=float)
                )
                fitted = estimator.covariance_
                shrinkage = float(estimator.shrinkage_)
            positions = [assets.index(asset) for asset in sufficient]
            covariance[np.ix_(positions, positions)] = fitted

        covariance = (covariance + covariance.T) / 2.0
        eigenvalues, eigenvectors = np.linalg.eigh(covariance)
        eigenvalues = np.maximum(eigenvalues, self.variance_floor * 1e-3)
        covariance = (eigenvectors * eigenvalues) @ eigenvectors.T
        condition_number = float(np.linalg.cond(covariance))
        history_start = pd.Timestamp(periods[0]) if periods else None
        history_end = pd.Timestamp(periods[-1]) if periods else None
        return CovarianceEstimate(
            matrix=pd.DataFrame(covariance, index=assets, columns=assets),
            history_start=history_start,
            history_end=history_end,
            periods=len(periods),
            sufficiently_observed_assets=len(sufficient),
            fallback_assets=len(assets) - len(sufficient),
            shrinkage=shrinkage,
            condition_number=condition_number,
        )
