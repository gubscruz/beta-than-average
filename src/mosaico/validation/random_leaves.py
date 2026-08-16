from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from joblib import Parallel, cpu_count, delayed
from scipy.stats import beta, rankdata
from sklearn.tree import DecisionTreeRegressor

from mosaico.config.schemas import RandomLeavesExperimentConfig
from mosaico.models.tree_backtest import ShallowTreeBacktestResult
from mosaico.portfolio.benchmark import (
    EqualWeightDecilePortfolio,
    LinearTransactionCostModel,
)


@dataclass(frozen=True)
class RandomLeavesResult:
    null_distribution: pd.DataFrame
    empirical_summary: pd.DataFrame


class RandomLeavesTester:
    """Permutation placebo for the economic shallow-tree regions."""

    def __init__(self, config: RandomLeavesExperimentConfig) -> None:
        self.config = config
        base = config.tree_experiment.base
        self.constructor = EqualWeightDecilePortfolio(
            base.portfolio.tail_fraction, base.portfolio.gross_exposure
        )
        self.cost_model = LinearTransactionCostModel(base.portfolio.transaction_cost_bps)

    def run(self, actual: ShallowTreeBacktestResult) -> RandomLeavesResult:
        observed = self._observed_metrics(actual)
        simulation_count = self.config.random_leaves.simulations
        configured_jobs = self.config.random_leaves.parallel_jobs
        jobs = (
            min(simulation_count, cpu_count(only_physical_cores=True))
            if configured_jobs == -1
            else min(simulation_count, configured_jobs)
        )
        batches = [
            batch.tolist()
            for batch in np.array_split(np.arange(simulation_count), jobs)
            if len(batch) > 0
        ]
        if jobs == 1:
            rows = self._run_batch(batches[0], actual)
        else:
            nested = Parallel(n_jobs=jobs, prefer="processes")(
                delayed(self._run_batch)(batch, actual) for batch in batches
            )
            rows = [row for batch in nested for row in batch]
        null_distribution = pd.DataFrame(rows).sort_values("simulation")
        summary_rows: list[dict[str, object]] = []
        for metric, observed_value in observed.items():
            null = null_distribution[metric].dropna().astype(float)
            exceedances = int((null >= observed_value).sum())
            p_value = (exceedances + 1.0) / (len(null) + 1.0)
            lower, upper = self._binomial_interval(exceedances, len(null))
            summary_rows.append(
                {
                    "metric": metric,
                    "observed": observed_value,
                    "null_simulations": len(null),
                    "null_mean": float(null.mean()),
                    "null_standard_deviation": float(null.std(ddof=1)),
                    "null_95_quantile": float(null.quantile(0.95)),
                    "empirical_percentile": float((null <= observed_value).mean()),
                    "empirical_p_value_one_sided": p_value,
                    "monte_carlo_ci_lower": lower,
                    "monte_carlo_ci_upper": upper,
                    "significant_at_configured_level": (
                        upper <= self.config.random_leaves.significance_level
                    ),
                }
            )
        return RandomLeavesResult(
            null_distribution=null_distribution,
            empirical_summary=pd.DataFrame(summary_rows),
        )

    @staticmethod
    def _binomial_interval(
        exceedances: int, simulations: int, confidence: float = 0.95
    ) -> tuple[float, float]:
        """Exact Clopper-Pearson interval for permutation Monte Carlo error."""

        alpha = 1.0 - confidence
        lower = (
            0.0
            if exceedances == 0
            else float(beta.ppf(alpha / 2.0, exceedances, simulations - exceedances + 1))
        )
        upper = (
            1.0
            if exceedances == simulations
            else float(
                beta.ppf(
                    1.0 - alpha / 2.0,
                    exceedances + 1,
                    simulations - exceedances,
                )
            )
        )
        return lower, upper

    def _run_batch(
        self,
        simulations: list[int],
        actual: ShallowTreeBacktestResult,
    ) -> list[dict[str, float | int]]:
        return [self._run_simulation(simulation, actual) for simulation in simulations]

    def _run_simulation(
        self,
        simulation: int,
        actual: ShallowTreeBacktestResult,
    ) -> dict[str, float | int]:
        rng = np.random.default_rng(
            self.config.random_leaves.random_seed + simulation
        )
        selected_test_ic: list[float] = []
        rejected_test_ic: list[float] = []
        filter_returns: list[float] = []
        previous_weights = pd.Series(dtype=float)
        fold_ids = sorted(actual.test_predictions["fold_id"].unique().tolist())
        for fold_id in fold_ids:
            oof = actual.oof_predictions.loc[
                actual.oof_predictions["fold_id"] == fold_id
            ].copy()
            validation = actual.validation_predictions.loc[
                actual.validation_predictions["fold_id"] == fold_id
            ].copy()
            test = actual.test_predictions.loc[
                actual.test_predictions["fold_id"] == fold_id
            ].copy()
            tree = self._fit_random_tree(oof, rng)
            feature_columns = self.config.tree_experiment.tree.region_feature_columns
            training_leaf_ids = tree.apply(oof.loc[:, feature_columns])
            leaf_names = tuple(
                sorted({f"leaf_{int(node_id)}" for node_id in training_leaf_ids})
            )
            validation_regions = self._leaf_labels(
                tree.apply(validation.loc[:, feature_columns])
            )
            test_regions = self._leaf_labels(
                tree.apply(test.loc[:, feature_columns])
            )
            confidence, eligible_leaves = self._fast_confidence(
                validation, validation_regions, leaf_names
            )
            test["region"] = test_regions
            test["confidence"] = [confidence.get(region, 0.0) for region in test_regions]
            test["eligible"] = np.isin(test_regions, list(eligible_leaves))
            test_score = test["score"].to_numpy(dtype=float)
            test_target = test["target_residual_return"].to_numpy(dtype=float)
            for leaf in leaf_names:
                leaf_mask = test_regions == leaf
                ic = self._fast_spearman(test_score[leaf_mask], test_target[leaf_mask])
                if np.isfinite(ic):
                    if leaf in eligible_leaves:
                        selected_test_ic.append(ic)
                    else:
                        rejected_test_ic.append(ic)

            eligible = test.loc[test["eligible"]]
            if len(eligible) >= self.config.tree_experiment.tree.minimum_eligible_assets:
                weights = self.constructor.construct(eligible)
            else:
                weights = pd.Series(dtype=float, name="weight")
            realized = test.set_index("asset")["realized_return"]
            gross_return = self._portfolio_return(weights, realized)
            _, cost = self.cost_model.evaluate(weights, previous_weights)
            filter_returns.append(gross_return - cost)
            previous_weights = weights

        selected_mean = float(np.mean(selected_test_ic)) if selected_test_ic else np.nan
        rejected_mean = float(np.mean(rejected_test_ic)) if rejected_test_ic else np.nan
        random_returns = pd.Series(filter_returns, dtype=float)
        baseline_returns = actual.monthly_returns["momentum_global_net_return"].astype(float)
        return {
            "simulation": simulation,
            "leaf_test_ic_spread": selected_mean - rejected_mean,
            "filter_sharpe_increment": self._sharpe(random_returns)
            - self._sharpe(baseline_returns),
            "filter_annualized_return": float(
                (1.0 + random_returns).prod() ** (12.0 / len(random_returns)) - 1.0
            ),
        }

    def _fit_random_tree(
        self, oof: pd.DataFrame, rng: np.random.Generator
    ) -> DecisionTreeRegressor:
        tree_config = self.config.tree_experiment.tree
        target = oof["rank_concordance"].to_numpy(copy=True)
        dates = pd.to_datetime(oof["decision_date"])
        target = self.permute_within_date(target, dates, rng)
        model = DecisionTreeRegressor(
            criterion="squared_error",
            max_depth=tree_config.max_depth,
            min_samples_leaf=tree_config.min_samples_leaf_fraction,
            random_state=tree_config.random_state,
        )
        model.fit(oof.loc[:, tree_config.region_feature_columns], target)
        return model

    def _fast_confidence(
        self,
        validation: pd.DataFrame,
        regions: np.ndarray,
        leaf_names: tuple[str, ...],
    ) -> tuple[dict[str, float], set[str]]:
        tree_config = self.config.tree_experiment.tree
        dates = pd.to_datetime(validation["decision_date"]).to_numpy()
        score = validation["score"].to_numpy(dtype=float)
        target = validation["target_residual_return"].to_numpy(dtype=float)
        confidence: dict[str, float] = {}
        eligible: set[str] = set()
        for leaf in leaf_names:
            period_ics: list[float] = []
            leaf_mask = regions == leaf
            for decision_date in pd.unique(dates):
                mask = leaf_mask & (dates == decision_date)
                if int(mask.sum()) < tree_config.minimum_assets_per_group:
                    continue
                ic = self._fast_spearman(score[mask], target[mask])
                if np.isfinite(ic):
                    period_ics.append(ic)
            periods = len(period_ics)
            if periods < tree_config.minimum_periods:
                confidence[leaf] = 0.0
                continue
            values = np.asarray(period_ics, dtype=float)
            mean_ic = float(values.mean())
            standard_deviation = float(values.std(ddof=1))
            shrunk_mean = (
                periods / (periods + tree_config.shrinkage_strength) * mean_ic
            )
            denominator = max(
                standard_deviation, tree_config.ic_standard_deviation_floor
            )
            icir_shrunk = shrunk_mean / denominator
            value = float(
                np.clip(
                    max(icir_shrunk, 0.0) / tree_config.icir_reference,
                    0.0,
                    1.0,
                )
            )
            confidence[leaf] = value
            if value > 0:
                eligible.add(leaf)
        return confidence, eligible

    @staticmethod
    def permute_within_date(
        target: np.ndarray,
        dates: pd.Series,
        rng: np.random.Generator,
    ) -> np.ndarray:
        permuted = target.copy()
        date_values = pd.to_datetime(dates).to_numpy()
        for decision_date in pd.unique(date_values):
            positions = np.flatnonzero(date_values == decision_date)
            permuted[positions] = rng.permutation(permuted[positions])
        return permuted

    @staticmethod
    def _observed_metrics(
        actual: ShallowTreeBacktestResult,
    ) -> dict[str, float]:
        transfer = actual.confidence_history.merge(
            actual.test_leaf_ic.loc[:, ["fold_id", "region", "ic_spearman"]],
            on=["fold_id", "region"],
            how="left",
            validate="one_to_one",
        )
        selected = transfer.loc[transfer["eligible"], "ic_spearman"].dropna()
        rejected = transfer.loc[~transfer["eligible"], "ic_spearman"].dropna()
        monthly = actual.monthly_returns
        return {
            "leaf_test_ic_spread": float(selected.mean() - rejected.mean()),
            "filter_sharpe_increment": (
                RandomLeavesTester._sharpe(monthly["tree_filter_net_return"])
                - RandomLeavesTester._sharpe(monthly["momentum_global_net_return"])
            ),
        }

    @staticmethod
    def _portfolio_return(weights: pd.Series, realized: pd.Series) -> float:
        if weights.empty:
            return 0.0
        aligned = realized.reindex(weights.index)
        if aligned.isna().any():
            raise ValueError("Retorno realizado ausente no placebo")
        return float((weights * aligned).sum())

    @staticmethod
    def _sharpe(returns: pd.Series) -> float:
        standard_deviation = float(returns.std(ddof=1))
        if standard_deviation <= 0:
            return np.nan
        return float(returns.mean() / standard_deviation * np.sqrt(12.0))

    @staticmethod
    def _leaf_labels(node_ids: np.ndarray) -> np.ndarray:
        return np.asarray([f"leaf_{int(node_id)}" for node_id in node_ids], dtype=object)

    @staticmethod
    def _fast_spearman(left: np.ndarray, right: np.ndarray) -> float:
        valid = np.isfinite(left) & np.isfinite(right)
        if int(valid.sum()) < 3:
            return np.nan
        left_valid = left[valid]
        right_valid = right[valid]
        if np.unique(left_valid).size < 2 or np.unique(right_valid).size < 2:
            return np.nan
        left_rank = rankdata(left_valid, method="average")
        right_rank = rankdata(right_valid, method="average")
        return float(np.corrcoef(left_rank, right_rank)[0, 1])
