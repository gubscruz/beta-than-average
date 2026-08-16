"""Small, explicit inference utilities for temporally dependent experiment metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm


def newey_west_mean_test(
    values: pd.Series | np.ndarray,
    *,
    lags: int,
    alpha: float = 0.05,
) -> dict[str, float | int]:
    """Estimate a mean with a Bartlett-kernel Newey-West standard error."""

    if lags < 0:
        raise ValueError("lags must be non-negative.")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1).")
    sample = pd.Series(values, dtype="float64").dropna().to_numpy()
    if len(sample) < max(3, lags + 2):
        raise ValueError("The sample is too short for the requested HAC lag count.")

    mean = float(sample.mean())
    residual = sample - mean
    sample_size = len(sample)
    long_run_variance = float(np.dot(residual, residual) / sample_size)
    for lag in range(1, lags + 1):
        autocovariance = float(np.dot(residual[lag:], residual[:-lag]) / sample_size)
        weight = 1.0 - lag / (lags + 1.0)
        long_run_variance += 2.0 * weight * autocovariance

    variance_of_mean = long_run_variance / sample_size
    standard_error = np.sqrt(variance_of_mean) if variance_of_mean > 0 else np.nan
    t_statistic = mean / standard_error if np.isfinite(standard_error) else np.nan
    p_value = 2.0 * norm.sf(abs(t_statistic)) if np.isfinite(t_statistic) else np.nan
    critical_value = norm.ppf(1.0 - alpha / 2.0)
    return {
        "observations": sample_size,
        "lags": lags,
        "mean": mean,
        "hac_standard_error": float(standard_error),
        "z_statistic": float(t_statistic),
        "two_sided_p_value": float(p_value),
        "confidence_level": float(1.0 - alpha),
        "confidence_interval_low": float(mean - critical_value * standard_error),
        "confidence_interval_high": float(mean + critical_value * standard_error),
    }


def holm_adjust(p_values: pd.Series) -> pd.Series:
    """Return Holm family-wise adjusted p-values while preserving the index."""

    values = pd.Series(p_values, dtype="float64")
    if values.isna().any() or ((values < 0) | (values > 1)).any():
        raise ValueError("p-values must be finite and in [0, 1].")
    ordered = values.sort_values(kind="stable")
    adjusted_ordered = pd.Series(index=ordered.index, dtype="float64")
    running_maximum = 0.0
    family_size = len(ordered)
    for rank, (index, value) in enumerate(ordered.items()):
        adjusted = min(1.0, (family_size - rank) * value)
        running_maximum = max(running_maximum, adjusted)
        adjusted_ordered.loc[index] = running_maximum
    return adjusted_ordered.reindex(values.index)
