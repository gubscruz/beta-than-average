from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew


@dataclass(frozen=True)
class NeweyWestResult:
    observations: int
    lags: int
    estimate: float
    standard_error: float
    t_statistic: float
    p_value_one_sided_positive: float
    p_value_two_sided: float
    confidence_lower: float
    confidence_upper: float


class NeweyWestMeanTest:
    """HAC inference for a scalar time-series mean with Bartlett weights."""

    def __init__(self, lags: int, confidence_level: float) -> None:
        self.lags = lags
        self.confidence_level = confidence_level

    def run(self, values: pd.Series | np.ndarray) -> NeweyWestResult:
        array = np.asarray(values, dtype=float)
        array = array[np.isfinite(array)]
        observations = len(array)
        if observations <= self.lags + 1:
            raise ValueError("Amostra insuficiente para as defasagens Newey-West")
        estimate = float(array.mean())
        residual = array - estimate
        long_run_variance = float(residual @ residual / observations)
        for lag in range(1, self.lags + 1):
            weight = 1.0 - lag / (self.lags + 1.0)
            autocovariance = float(
                residual[lag:] @ residual[:-lag] / observations
            )
            long_run_variance += 2.0 * weight * autocovariance
        variance_of_mean = max(long_run_variance / observations, 0.0)
        standard_error = float(np.sqrt(variance_of_mean))
        t_statistic = estimate / standard_error if standard_error > 0 else np.nan
        one_sided = float(norm.sf(t_statistic)) if np.isfinite(t_statistic) else np.nan
        two_sided = (
            float(2.0 * norm.sf(abs(t_statistic)))
            if np.isfinite(t_statistic)
            else np.nan
        )
        quantile = float(norm.ppf((1.0 + self.confidence_level) / 2.0))
        return NeweyWestResult(
            observations=observations,
            lags=self.lags,
            estimate=estimate,
            standard_error=standard_error,
            t_statistic=float(t_statistic),
            p_value_one_sided_positive=one_sided,
            p_value_two_sided=two_sided,
            confidence_lower=estimate - quantile * standard_error,
            confidence_upper=estimate + quantile * standard_error,
        )


@dataclass(frozen=True)
class BlockBootstrapResult:
    summary: pd.DataFrame
    primary_distribution: pd.DataFrame
    paired_comparisons: pd.DataFrame


class CircularBlockBootstrap:
    """Fixed-length circular block bootstrap preserving serial neighborhoods."""

    def __init__(
        self,
        simulations: int,
        block_months: int,
        seed: int,
        confidence_level: float,
        annualization_periods: int,
    ) -> None:
        self.simulations = simulations
        self.block_months = block_months
        self.seed = seed
        self.confidence_level = confidence_level
        self.annualization_periods = annualization_periods

    def sample_indices(self, observations: int) -> np.ndarray:
        if observations < self.block_months:
            raise ValueError("Bloco bootstrap maior que a amostra")
        rng = np.random.default_rng(self.seed)
        blocks = int(np.ceil(observations / self.block_months))
        starts = rng.integers(0, observations, size=(self.simulations, blocks))
        offsets = np.arange(self.block_months)
        sampled = (starts[:, :, None] + offsets[None, None, :]) % observations
        return sampled.reshape(self.simulations, -1)[:, :observations]

    def run(self, returns: pd.DataFrame, primary_strategy: str) -> BlockBootstrapResult:
        clean = returns.replace([np.inf, -np.inf], np.nan).dropna()
        if primary_strategy not in clean.columns:
            raise ValueError("Estratégia primária ausente do bootstrap")
        indices = self.sample_indices(len(clean))
        metrics: dict[str, dict[str, np.ndarray]] = {}
        summary_rows: list[dict[str, object]] = []
        lower_q = (1.0 - self.confidence_level) / 2.0
        upper_q = 1.0 - lower_q
        for strategy in clean.columns:
            samples = clean[strategy].to_numpy(dtype=float)[indices]
            strategy_metrics = self._metrics(samples)
            metrics[str(strategy)] = strategy_metrics
            observed = self._metrics(clean[strategy].to_numpy(dtype=float)[None, :])
            for metric, values in strategy_metrics.items():
                finite = values[np.isfinite(values)]
                summary_rows.append(
                    {
                        "strategy": str(strategy),
                        "metric": metric,
                        "observed": float(observed[metric][0]),
                        "bootstrap_mean": float(finite.mean()),
                        "confidence_lower": float(np.quantile(finite, lower_q)),
                        "confidence_upper": float(np.quantile(finite, upper_q)),
                        "probability_positive": float((finite > 0.0).mean()),
                        "simulations": len(finite),
                    }
                )
        primary = pd.DataFrame(metrics[primary_strategy])
        primary.insert(0, "simulation", np.arange(self.simulations))
        comparison_rows: list[dict[str, object]] = []
        primary_sharpe = metrics[primary_strategy]["sharpe"]
        for strategy in clean.columns:
            if strategy == primary_strategy:
                continue
            difference = primary_sharpe - metrics[str(strategy)]["sharpe"]
            finite = difference[np.isfinite(difference)]
            comparison_rows.append(
                {
                    "primary_strategy": primary_strategy,
                    "comparison_strategy": str(strategy),
                    "mean_sharpe_difference": float(finite.mean()),
                    "confidence_lower": float(np.quantile(finite, lower_q)),
                    "confidence_upper": float(np.quantile(finite, upper_q)),
                    "probability_primary_sharpe_greater": float((finite > 0.0).mean()),
                }
            )
        return BlockBootstrapResult(
            summary=pd.DataFrame(summary_rows),
            primary_distribution=primary,
            paired_comparisons=pd.DataFrame(comparison_rows),
        )

    def _metrics(self, samples: np.ndarray) -> dict[str, np.ndarray]:
        means = samples.mean(axis=1)
        standard_deviations = samples.std(axis=1, ddof=1)
        sharpe = np.divide(
            means * np.sqrt(self.annualization_periods),
            standard_deviations,
            out=np.full_like(means, np.nan),
            where=standard_deviations > 0,
        )
        terminal_wealth = np.prod(1.0 + samples, axis=1)
        annualized_return = np.where(
            terminal_wealth > 0,
            terminal_wealth
            ** (self.annualization_periods / samples.shape[1])
            - 1.0,
            np.nan,
        )
        wealth = np.cumprod(1.0 + samples, axis=1)
        drawdown = wealth / np.maximum.accumulate(wealth, axis=1) - 1.0
        tail_count = max(1, int(np.ceil(samples.shape[1] * 0.05)))
        expected_shortfall = np.sort(samples, axis=1)[:, :tail_count].mean(axis=1)
        return {
            "annualized_return": annualized_return,
            "sharpe": sharpe,
            "max_drawdown": drawdown.min(axis=1),
            "expected_shortfall_5pct": expected_shortfall,
            "hit_rate": (samples > 0.0).mean(axis=1),
        }


@dataclass(frozen=True)
class DeflatedSharpeResult:
    observations: int
    raw_trials: int
    effective_trials: float
    average_trial_correlation: float
    observed_sharpe: float
    probabilistic_sharpe_ratio: float
    expected_maximum_sharpe: float
    deflated_sharpe_ratio: float
    return_skewness: float
    return_kurtosis: float


class DeflatedSharpeRatio:
    """Bailey–López de Prado DSR with an effective correlated-trial count."""

    EULER_MASCHERONI = 0.5772156649015329

    def __init__(self, annualization_periods: int) -> None:
        self.annualization_periods = annualization_periods

    def run(self, returns: pd.DataFrame, primary_strategy: str) -> DeflatedSharpeResult:
        clean = returns.replace([np.inf, -np.inf], np.nan).dropna()
        if primary_strategy not in clean.columns or clean.shape[1] < 2:
            raise ValueError("DSR exige estratégia primária e múltiplas variantes")
        trial_sharpes = clean.mean() / clean.std(ddof=1)
        primary = clean[primary_strategy].to_numpy(dtype=float)
        observed = float(trial_sharpes[primary_strategy])
        correlations = clean.corr().to_numpy(dtype=float)
        upper = correlations[np.triu_indices_from(correlations, k=1)]
        average_correlation = float(np.nanmean(upper))
        average_correlation = float(np.clip(average_correlation, 0.0, 1.0))
        raw_trials = clean.shape[1]
        effective_trials = float(
            1.0 + (raw_trials - 1.0) * (1.0 - average_correlation)
        )
        sharpe_dispersion = float(trial_sharpes.std(ddof=1))
        expected_maximum = self._expected_maximum(
            effective_trials, sharpe_dispersion
        )
        return_skewness = float(skew(primary, bias=False))
        return_kurtosis = float(kurtosis(primary, fisher=False, bias=False))
        denominator = float(
            np.sqrt(
                max(
                    1.0
                    - return_skewness * observed
                    + ((return_kurtosis - 1.0) / 4.0) * observed**2,
                    1e-12,
                )
            )
        )
        scale = np.sqrt(len(primary) - 1.0) / denominator
        probabilistic = float(norm.cdf(observed * scale))
        deflated = float(norm.cdf((observed - expected_maximum) * scale))
        annualizer = np.sqrt(self.annualization_periods)
        return DeflatedSharpeResult(
            observations=len(primary),
            raw_trials=raw_trials,
            effective_trials=effective_trials,
            average_trial_correlation=average_correlation,
            observed_sharpe=observed * annualizer,
            probabilistic_sharpe_ratio=probabilistic,
            expected_maximum_sharpe=expected_maximum * annualizer,
            deflated_sharpe_ratio=deflated,
            return_skewness=return_skewness,
            return_kurtosis=return_kurtosis,
        )

    @classmethod
    def _expected_maximum(cls, trials: float, sharpe_dispersion: float) -> float:
        if trials <= 1.0 or sharpe_dispersion <= 0.0:
            return 0.0
        first = norm.ppf(1.0 - 1.0 / trials)
        second = norm.ppf(1.0 - 1.0 / (trials * np.e))
        return float(
            sharpe_dispersion
            * ((1.0 - cls.EULER_MASCHERONI) * first + cls.EULER_MASCHERONI * second)
        )
