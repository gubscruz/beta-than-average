"""Resampling, permutation and multiple-trial diagnostics for final validation."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew


def moving_block_bootstrap(
    returns: pd.Series,
    *,
    replications: int,
    block_length: int,
    seed: int,
) -> pd.DataFrame:
    """Resample circular contiguous blocks and return portfolio metrics per draw."""

    sample = pd.Series(returns, dtype="float64").dropna().to_numpy()
    if replications <= 0 or block_length <= 1 or block_length > len(sample):
        raise ValueError("Invalid moving-block bootstrap configuration.")
    rng = np.random.default_rng(seed)
    block_count = int(np.ceil(len(sample) / block_length))
    rows: list[dict[str, float | int]] = []
    for replication in range(replications):
        starts = rng.integers(0, len(sample), size=block_count)
        indices = np.concatenate(
            [(np.arange(start, start + block_length) % len(sample)) for start in starts]
        )[: len(sample)]
        draw = sample[indices]
        standard_deviation = draw.std(ddof=1)
        wealth = np.cumprod(1.0 + draw)
        drawdown = wealth / np.maximum.accumulate(wealth) - 1.0
        rows.append(
            {
                "replication": replication,
                "annualized_arithmetic_return": float(draw.mean() * 12.0),
                "annualized_volatility": float(standard_deviation * np.sqrt(12.0)),
                "sharpe_zero_rate": float(draw.mean() / standard_deviation * np.sqrt(12.0)),
                "maximum_drawdown": float(drawdown.min()),
            }
        )
    return pd.DataFrame(rows)


def cross_sectional_score_permutation(
    predictions: pd.DataFrame,
    *,
    date_column: str,
    score_column: str,
    target_column: str,
    replications: int,
    seed: int,
    minimum_assets: int = 3,
) -> dict[str, float | int]:
    """Permute score ranks within every date and test the mean monthly Spearman IC."""

    if replications <= 0 or minimum_assets < 3:
        raise ValueError("Permutation replications must be positive.")
    cross_sections: list[tuple[np.ndarray, np.ndarray]] = []
    observed_ics: list[float] = []
    for _, group in predictions.groupby(date_column, sort=True, observed=True):
        valid = group[[score_column, target_column]].dropna()
        if len(valid) < minimum_assets:
            continue
        score_ranks = valid[score_column].rank(method="average").to_numpy(dtype="float64")
        target_ranks = valid[target_column].rank(method="average").to_numpy(dtype="float64")
        score_centered = score_ranks - score_ranks.mean()
        target_centered = target_ranks - target_ranks.mean()
        cross_sections.append((score_centered, target_centered))
        observed_ics.append(_correlation(score_centered, target_centered))
    if not cross_sections:
        raise ValueError("Permutation has no cross section above the minimum size.")
    observed_mean = float(np.mean(observed_ics))
    rng = np.random.default_rng(seed)
    null_means = np.empty(replications, dtype="float64")
    for replication in range(replications):
        null_means[replication] = np.mean(
            [_correlation(rng.permutation(score), target) for score, target in cross_sections]
        )
    p_value = (1 + np.count_nonzero(null_means >= observed_mean)) / (replications + 1)
    return {
        "replications": replications,
        "date_count": len(cross_sections),
        "observed_mean_ic": observed_mean,
        "null_mean": float(null_means.mean()),
        "null_standard_deviation": float(null_means.std(ddof=1)),
        "one_sided_p_value": float(p_value),
        "null_95pct_low": float(np.quantile(null_means, 0.025)),
        "null_95pct_high": float(np.quantile(null_means, 0.975)),
    }


def circular_time_shift_score_test(
    predictions: pd.DataFrame,
    *,
    date_column: str,
    symbol_column: str,
    score_column: str,
    target_column: str,
) -> dict[str, float | int]:
    """Shift each symbol's score series over dates and recompute mean monthly IC."""

    required = {date_column, symbol_column, score_column, target_column}
    missing = sorted(required.difference(predictions.columns))
    if missing:
        raise ValueError(f"Missing circular-shift columns: {', '.join(missing)}.")
    if predictions.duplicated([date_column, symbol_column]).any():
        raise ValueError("Circular-shift input contains duplicate date-symbol keys.")
    dates = tuple(sorted(predictions[date_column].dropna().unique()))
    if len(dates) < 3:
        raise ValueError("Circular-shift test requires at least three dates.")
    score_matrix = predictions.pivot(
        index=symbol_column, columns=date_column, values=score_column
    ).reindex(columns=dates)
    target_matrix = predictions.pivot(
        index=symbol_column, columns=date_column, values=target_column
    ).reindex(columns=dates)
    balanced = score_matrix.notna().all(axis=1) & target_matrix.notna().all(axis=1)
    score_matrix = score_matrix.loc[balanced]
    target_matrix = target_matrix.loc[balanced]
    if len(score_matrix) < 3:
        raise ValueError("Circular-shift placebo requires three balanced symbols.")
    targets = target_matrix.to_numpy(dtype="float64")

    def mean_ic(scores: np.ndarray) -> float:
        monthly: list[float] = []
        for column in range(len(dates)):
            valid = np.isfinite(scores[:, column]) & np.isfinite(targets[:, column])
            if valid.sum() < 3:
                continue
            score_ranks = pd.Series(scores[valid, column]).rank(method="average").to_numpy()
            target_ranks = pd.Series(targets[valid, column]).rank(method="average").to_numpy()
            monthly.append(
                _correlation(
                    score_ranks - score_ranks.mean(),
                    target_ranks - target_ranks.mean(),
                )
            )
        return float(np.mean(monthly))

    observed_scores = score_matrix.to_numpy(dtype="float64")
    observed = mean_ic(observed_scores)
    shifted = np.array(
        [mean_ic(np.roll(observed_scores, shift=shift, axis=1)) for shift in range(1, len(dates))]
    )
    exceedances = int(np.count_nonzero(shifted >= observed))
    return {
        "date_count": len(dates),
        "balanced_symbol_count": len(score_matrix),
        "pairs_per_shift": len(score_matrix) * len(dates),
        "nonzero_shifts": len(shifted),
        "observed_mean_ic": observed,
        "exceedances": exceedances,
        "one_sided_p_value": float((1 + exceedances) / len(dates)),
        "null_mean": float(shifted.mean()),
        "null_standard_deviation": float(shifted.std(ddof=1)),
        "null_95pct_low": float(np.quantile(shifted, 0.025)),
        "null_95pct_high": float(np.quantile(shifted, 0.975)),
    }


def deflated_sharpe_ratio(
    returns: pd.Series,
    *,
    independent_trials: int,
) -> dict[str, float | int]:
    """Compute the Bailey–López de Prado Deflated Sharpe approximation."""

    sample = pd.Series(returns, dtype="float64").dropna().to_numpy()
    if len(sample) < 3 or independent_trials < 1:
        raise ValueError("Deflated Sharpe requires observations and at least one trial.")
    monthly_sharpe = float(sample.mean() / sample.std(ddof=1))
    sample_skew = float(skew(sample, bias=False))
    sample_kurtosis = float(kurtosis(sample, fisher=False, bias=False))
    euler_gamma = 0.5772156649015329
    if independent_trials == 1:
        expected_maximum = 0.0
    else:
        expected_maximum = (1.0 - euler_gamma) * norm.ppf(
            1.0 - 1.0 / independent_trials
        ) + euler_gamma * norm.ppf(1.0 - 1.0 / (independent_trials * np.e))
    denominator_term = (
        1.0 - sample_skew * monthly_sharpe + ((sample_kurtosis - 1.0) / 4.0) * monthly_sharpe**2
    )
    sharpe_standard_error = np.sqrt(denominator_term / (len(sample) - 1.0))
    benchmark_sharpe = expected_maximum * sharpe_standard_error
    statistic = (monthly_sharpe - benchmark_sharpe) / sharpe_standard_error
    return {
        "observations": len(sample),
        "independent_trials_assumed": independent_trials,
        "annualized_observed_sharpe": monthly_sharpe * np.sqrt(12.0),
        "annualized_deflation_benchmark_sharpe": benchmark_sharpe * np.sqrt(12.0),
        "sample_skewness": sample_skew,
        "sample_kurtosis": sample_kurtosis,
        "deflated_sharpe_probability": float(norm.cdf(statistic)),
    }


def bootstrap_interval(
    bootstrap: pd.DataFrame, column: str, *, alpha: float = 0.05
) -> dict[str, float]:
    """Summarize a bootstrap distribution with equal-tailed bounds."""

    values = bootstrap[column]
    return {
        "mean": float(values.mean()),
        "lower": float(values.quantile(alpha / 2.0)),
        "upper": float(values.quantile(1.0 - alpha / 2.0)),
    }


def _correlation(left: np.ndarray, right: np.ndarray) -> float:
    denominator = np.sqrt(np.dot(left, left) * np.dot(right, right))
    return float(np.dot(left, right) / denominator)
