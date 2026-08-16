from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from mosaico.config.schemas import FinalValidationExperimentConfig
from mosaico.validation.inference import (
    CircularBlockBootstrap,
    DeflatedSharpeRatio,
    NeweyWestMeanTest,
)

if TYPE_CHECKING:
    from mosaico.models.fixed_regions import FixedRegionBacktestResult
    from mosaico.models.tree_backtest import ShallowTreeBacktestResult
    from mosaico.portfolio.construction import PortfolioConstructionResult
    from mosaico.validation.diagnostics import FeatureAblationResult
    from mosaico.validation.random_leaves import RandomLeavesResult


@dataclass(frozen=True)
class TrialCatalogResult:
    returns: pd.DataFrame
    catalog: pd.DataFrame


@dataclass(frozen=True)
class FinalValidationResult:
    trial_returns: pd.DataFrame
    trial_catalog: pd.DataFrame
    newey_west: pd.DataFrame
    feature_ic_multiple_testing: pd.DataFrame
    bootstrap_summary: pd.DataFrame
    bootstrap_primary_distribution: pd.DataFrame
    bootstrap_paired_comparisons: pd.DataFrame
    deflated_sharpe: pd.DataFrame
    subperiod_performance: pd.DataFrame
    regime_performance: pd.DataFrame
    extreme_sensitivity: pd.DataFrame
    leave_one_out: pd.DataFrame
    permutation_summary: pd.DataFrame
    benchmark_returns: pd.DataFrame
    evidence_gates: pd.DataFrame
    scope_coverage: pd.DataFrame


class TrialCatalogBuilder:
    """Deduplicate all economically distinct portfolio variants observed before E500."""

    def __init__(self, config: FinalValidationExperimentConfig) -> None:
        self.config = config
        settings = config.portfolio.portfolio_construction
        scenarios = {scenario.name: scenario for scenario in settings.cost_scenarios}
        primary = scenarios[settings.primary_cost_scenario]
        self.transaction_cost_rate = primary.transaction_cost_bps / 10_000.0
        self.monthly_borrow_rate = primary.annual_short_borrow_bps / 10_000.0 / 12.0

    def build(
        self,
        ablation: FeatureAblationResult,
        fixed: FixedRegionBacktestResult,
        tree: ShallowTreeBacktestResult,
        portfolio: PortfolioConstructionResult,
    ) -> TrialCatalogResult:
        series: dict[str, pd.Series] = {}
        catalog_rows: list[dict[str, object]] = []

        for variant, frame in ablation.monthly_returns.groupby("variant", observed=True):
            name = str(variant)
            series[name] = self._recost(
                frame, "gross_return", "turnover", pd.Series(1.0, index=frame.index)
            )
            catalog_rows.append(self._catalog_row(name, "E120", "feature_ablation"))

        fixed_invested = fixed.monthly_returns["invested"].astype(float)
        series["fixed_regions_confidence"] = self._recost(
            fixed.monthly_returns,
            "fixed_regions_gross_return",
            "fixed_regions_turnover",
            fixed_invested,
        )
        catalog_rows.append(
            self._catalog_row(
                "fixed_regions_confidence", "E200/E210", "fixed_regions"
            )
        )

        tree_invested = tree.monthly_returns["invested"].astype(float)
        for strategy in ("tree_filter", "tree_confidence"):
            series[strategy] = self._recost(
                tree.monthly_returns,
                f"{strategy}_gross_return",
                f"{strategy}_turnover",
                tree_invested,
            )
            catalog_rows.append(
                self._catalog_row(strategy, "E300/E310", "tree_portfolio")
            )

        for source, target in (
            ("alpha_equal_weight", "e400_equal_weight"),
            ("risk_controlled", "e410_risk_controlled"),
            ("optimized", "e420_optimized"),
        ):
            frame = portfolio.monthly_returns
            series[target] = pd.Series(
                frame[f"{source}_net_return"].to_numpy(dtype=float),
                index=pd.to_datetime(frame["decision_date"]),
                name=target,
            )
            catalog_rows.append(
                self._catalog_row(target, "E400/E410/E420", "portfolio_construction")
            )

        returns = pd.concat(series, axis=1, join="inner").sort_index()
        returns.index.name = "decision_date"
        if returns.shape[1] != self.config.validation.expected_trial_count:
            raise ValueError(
                "Catálogo DSR divergente do contrato: "
                f"observado={returns.shape[1]}, "
                f"esperado={self.config.validation.expected_trial_count}"
            )
        if returns.isna().any().any():
            raise ValueError("Catálogo DSR contém retornos ausentes")
        return TrialCatalogResult(
            returns=returns,
            catalog=pd.DataFrame(catalog_rows),
        )

    def _recost(
        self,
        frame: pd.DataFrame,
        gross_column: str,
        turnover_column: str,
        short_active: pd.Series,
    ) -> pd.Series:
        values = (
            frame[gross_column].astype(float)
            - frame[turnover_column].astype(float) * self.transaction_cost_rate
            - short_active.astype(float) * self.monthly_borrow_rate
        )
        return pd.Series(
            values.to_numpy(dtype=float),
            index=pd.to_datetime(frame["decision_date"]),
        )

    def _catalog_row(self, strategy: str, experiment: str, family: str) -> dict[str, object]:
        return {
            "strategy": strategy,
            "source_experiment": experiment,
            "family": family,
            "included_in_dsr": True,
            "deduplication_rule": "economically_distinct_return_series",
            "transaction_cost_rate": self.transaction_cost_rate,
            "monthly_short_borrow_rate": self.monthly_borrow_rate,
            "selected_before_e500": strategy
            == self.config.validation.primary_strategy,
        }


class FinalValidationSuite:
    def __init__(self, config: FinalValidationExperimentConfig) -> None:
        self.config = config
        self.parameters = config.validation

    def run(
        self,
        ablation: FeatureAblationResult,
        fixed: FixedRegionBacktestResult,
        tree: ShallowTreeBacktestResult,
        portfolio: PortfolioConstructionResult,
        random_leaves: RandomLeavesResult,
        cdi: pd.DataFrame,
    ) -> FinalValidationResult:
        catalog = TrialCatalogBuilder(self.config).build(
            ablation, fixed, tree, portfolio
        )
        primary = self.parameters.primary_strategy
        benchmark = self.parameters.internal_benchmark
        newey_west = self._newey_west(portfolio, catalog.returns)
        feature_ic_tests = self._feature_ic_multiple_testing(ablation)
        bootstrap = CircularBlockBootstrap(
            simulations=self.parameters.bootstrap_simulations,
            block_months=self.parameters.bootstrap_block_months,
            seed=self.parameters.bootstrap_seed,
            confidence_level=self.parameters.confidence_level,
            annualization_periods=self.parameters.annualization_periods,
        ).run(catalog.returns, primary)
        dsr = DeflatedSharpeRatio(self.parameters.annualization_periods).run(
            catalog.returns, primary
        )
        dsr_frame = pd.DataFrame([asdict(dsr)])
        subperiods = self._subperiods(catalog.returns)
        regimes = self._regimes(catalog.returns, tree, portfolio)
        extremes, leave_one_out = self._extreme_sensitivity(catalog.returns[primary])
        benchmark_returns = self._align_benchmarks(catalog.returns, tree, cdi)
        gates = self._evidence_gates(
            newey_west,
            feature_ic_tests,
            bootstrap.summary,
            dsr_frame,
            random_leaves.empirical_summary,
        )
        coverage = self._scope_coverage()
        trial_returns = catalog.returns.reset_index()
        permutation = random_leaves.empirical_summary.copy()
        if benchmark not in catalog.returns.columns:
            raise ValueError("Benchmark interno ausente do catálogo final")
        return FinalValidationResult(
            trial_returns=trial_returns,
            trial_catalog=catalog.catalog,
            newey_west=newey_west,
            feature_ic_multiple_testing=feature_ic_tests,
            bootstrap_summary=bootstrap.summary,
            bootstrap_primary_distribution=bootstrap.primary_distribution,
            bootstrap_paired_comparisons=bootstrap.paired_comparisons,
            deflated_sharpe=dsr_frame,
            subperiod_performance=subperiods,
            regime_performance=regimes,
            extreme_sensitivity=extremes,
            leave_one_out=leave_one_out,
            permutation_summary=permutation,
            benchmark_returns=benchmark_returns,
            evidence_gates=gates,
            scope_coverage=coverage,
        )

    def _newey_west(
        self,
        portfolio: PortfolioConstructionResult,
        returns: pd.DataFrame,
    ) -> pd.DataFrame:
        test = NeweyWestMeanTest(
            self.parameters.newey_west_lags,
            self.parameters.confidence_level,
        )
        primary = self.parameters.primary_strategy
        benchmark = self.parameters.internal_benchmark
        portfolio_monthly = portfolio.monthly_returns.set_index("decision_date")
        inputs = {
            "primary_ic": portfolio_monthly["alpha_equal_weight_ic"],
            "primary_net_return": returns[primary],
            "primary_minus_internal_benchmark": returns[primary] - returns[benchmark],
        }
        rows: list[dict[str, object]] = []
        for metric, values in inputs.items():
            result = asdict(test.run(values))
            scale = (
                1.0
                if metric == "primary_ic"
                else self.parameters.annualization_periods
            )
            result.update(
                {
                    "metric": metric,
                    "reported_scale": "annualized_arithmetic" if scale > 1 else "raw",
                    "reported_estimate": float(result["estimate"]) * scale,
                    "reported_standard_error": float(result["standard_error"]) * scale,
                    "reported_confidence_lower": float(result["confidence_lower"])
                    * scale,
                    "reported_confidence_upper": float(result["confidence_upper"])
                    * scale,
                }
            )
            rows.append(result)
        return pd.DataFrame(rows)

    def _feature_ic_multiple_testing(
        self, ablation: FeatureAblationResult
    ) -> pd.DataFrame:
        test = NeweyWestMeanTest(
            self.parameters.newey_west_lags,
            self.parameters.confidence_level,
        )
        rows: list[dict[str, object]] = []
        for variant, frame in ablation.monthly_returns.groupby(
            "variant", observed=True
        ):
            result = test.run(frame["ic_spearman"])
            rows.append(
                {
                    "variant": str(variant),
                    "mean_ic": result.estimate,
                    "newey_west_standard_error": result.standard_error,
                    "t_statistic": result.t_statistic,
                    "raw_p_value_one_sided_positive": (
                        result.p_value_one_sided_positive
                    ),
                    "confidence_lower": result.confidence_lower,
                    "confidence_upper": result.confidence_upper,
                }
            )
        output = pd.DataFrame(rows)
        output["holm_adjusted_p_value"] = self.holm_adjust(
            output["raw_p_value_one_sided_positive"].to_numpy(dtype=float)
        )
        output["significant_after_holm_5pct"] = (
            output["holm_adjusted_p_value"] <= 0.05
        )
        return output.sort_values("holm_adjusted_p_value").reset_index(drop=True)

    @staticmethod
    def holm_adjust(p_values: np.ndarray) -> np.ndarray:
        values = np.asarray(p_values, dtype=float)
        order = np.argsort(values)
        adjusted = np.empty_like(values)
        running_max = 0.0
        tests = len(values)
        for rank, position in enumerate(order):
            candidate = min(1.0, (tests - rank) * values[position])
            running_max = max(running_max, candidate)
            adjusted[position] = running_max
        return adjusted

    def _subperiods(self, returns: pd.DataFrame) -> pd.DataFrame:
        rows: list[dict[str, object]] = []
        for subperiod in self.config.diagnostics.diagnostics.subperiods:
            subset = returns.loc[
                (returns.index.date >= subperiod.start)
                & (returns.index.date <= subperiod.end)
            ]
            for strategy in (
                self.parameters.primary_strategy,
                self.parameters.internal_benchmark,
                "momentum",
                "e410_risk_controlled",
                "e420_optimized",
            ):
                rows.append(
                    {
                        "subperiod": subperiod.name,
                        "strategy": strategy,
                        **self._performance(subset[strategy]),
                    }
                )
        return pd.DataFrame(rows)

    def _regimes(
        self,
        returns: pd.DataFrame,
        tree: ShallowTreeBacktestResult,
        portfolio: PortfolioConstructionResult,
    ) -> pd.DataFrame:
        predictions = tree.test_predictions.copy()
        predictions["decision_date"] = pd.to_datetime(predictions["decision_date"])
        market = predictions.groupby("decision_date", observed=True)[
            "realized_market_return"
        ].first()
        weights = portfolio.weights.loc[
            portfolio.weights["strategy"] == "alpha_equal_weight",
            ["decision_date", "asset", "weight"],
        ].copy()
        weights["decision_date"] = pd.to_datetime(weights["decision_date"])
        liquidity = weights.merge(
            predictions.loc[
                :, ["decision_date", "asset", "log_median_traded_value_63d"]
            ],
            on=["decision_date", "asset"],
            how="left",
            validate="one_to_one",
        )
        liquidity["weighted_liquidity"] = (
            liquidity["weight"].abs()
            * liquidity["log_median_traded_value_63d"].astype(float)
        )
        monthly_liquidity = liquidity.groupby("decision_date", observed=True).agg(
            numerator=("weighted_liquidity", "sum"),
            gross=("weight", lambda values: float(values.abs().sum())),
        )
        monthly_liquidity["liquidity_exposure"] = (
            monthly_liquidity["numerator"] / monthly_liquidity["gross"]
        )
        metadata = pd.DataFrame(index=returns.index)
        metadata["market_abs_return"] = market.reindex(returns.index).abs()
        metadata["liquidity_exposure"] = monthly_liquidity[
            "liquidity_exposure"
        ].reindex(returns.index)
        definitions = {
            "market_stress": metadata["market_abs_return"],
            "portfolio_liquidity": metadata["liquidity_exposure"],
        }
        rows: list[dict[str, object]] = []
        primary_returns = returns[self.parameters.primary_strategy]
        for regime, values in definitions.items():
            threshold = float(values.median())
            for state, mask in (
                ("low", values <= threshold),
                ("high", values > threshold),
            ):
                rows.append(
                    {
                        "regime": regime,
                        "state": state,
                        "threshold": threshold,
                        **self._performance(primary_returns.loc[mask]),
                    }
                )
        return pd.DataFrame(rows)

    def _extreme_sensitivity(
        self, returns: pd.Series
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        count = self.parameters.extreme_trim_months
        ordered = returns.sort_values()
        worst_dates = ordered.head(count).index
        best_dates = ordered.tail(count).index
        variants = {
            "all_months": returns,
            "without_worst": returns.drop(index=worst_dates),
            "without_best": returns.drop(index=best_dates),
            "without_best_and_worst": returns.drop(
                index=worst_dates.union(best_dates)
            ),
        }
        rows = [
            {"variant": name, **self._performance(values)}
            for name, values in variants.items()
        ]
        leave_rows: list[dict[str, object]] = []
        for decision_date in returns.index:
            metrics = self._performance(returns.drop(index=decision_date))
            leave_rows.append(
                {
                    "excluded_date": decision_date,
                    "excluded_return": float(returns.loc[decision_date]),
                    **metrics,
                }
            )
        return pd.DataFrame(rows), pd.DataFrame(leave_rows)

    def _align_benchmarks(
        self,
        returns: pd.DataFrame,
        tree: ShallowTreeBacktestResult,
        cdi: pd.DataFrame,
    ) -> pd.DataFrame:
        mapping = (
            tree.test_predictions.loc[:, ["decision_date", "execution_date"]]
            .drop_duplicates("decision_date")
            .copy()
        )
        mapping["decision_date"] = pd.to_datetime(mapping["decision_date"])
        mapping["benchmark_month"] = pd.to_datetime(mapping["execution_date"]).dt.to_period(
            "M"
        )
        cdi_monthly = cdi.copy()
        cdi_monthly["benchmark_month"] = pd.to_datetime(cdi_monthly["date"]).dt.to_period(
            "M"
        )
        aligned = mapping.merge(
            cdi_monthly.loc[:, ["benchmark_month", "cdi_return"]],
            on="benchmark_month",
            how="left",
            validate="many_to_one",
        ).set_index("decision_date")
        aligned[self.parameters.primary_strategy] = returns[
            self.parameters.primary_strategy
        ]
        aligned[self.parameters.internal_benchmark] = returns[
            self.parameters.internal_benchmark
        ]
        if aligned["cdi_return"].isna().any():
            missing = aligned.loc[aligned["cdi_return"].isna(), "benchmark_month"]
            raise ValueError(f"CDI ausente para meses do teste: {missing.astype(str).tolist()}")
        return aligned.reset_index().loc[
            :,
            [
                "decision_date",
                "benchmark_month",
                self.parameters.primary_strategy,
                self.parameters.internal_benchmark,
                "cdi_return",
            ],
        ]

    def _evidence_gates(
        self,
        newey_west: pd.DataFrame,
        feature_ic_tests: pd.DataFrame,
        bootstrap: pd.DataFrame,
        dsr: pd.DataFrame,
        permutation: pd.DataFrame,
    ) -> pd.DataFrame:
        nw = newey_west.set_index("metric")
        boot = bootstrap.loc[
            (bootstrap["strategy"] == self.parameters.primary_strategy)
            & (bootstrap["metric"] == "sharpe")
        ].iloc[0]
        perm = permutation.set_index("metric")
        momentum = feature_ic_tests.loc[
            feature_ic_tests["variant"] == "momentum"
        ].iloc[0]
        rows = [
            {
                "gate": "ic_newey_west_positive",
                "value": float(nw.loc["primary_ic", "p_value_one_sided_positive"]),
                "criterion": "p_one_sided <= 0.05",
                "passed": bool(
                    nw.loc["primary_ic", "p_value_one_sided_positive"] <= 0.05
                ),
            },
            {
                "gate": "momentum_ic_holm_positive",
                "value": float(momentum["holm_adjusted_p_value"]),
                "criterion": "Holm_adjusted_p <= 0.05 across 6 features",
                "passed": bool(momentum["holm_adjusted_p_value"] <= 0.05),
            },
            {
                "gate": "return_newey_west_positive",
                "value": float(
                    nw.loc["primary_net_return", "p_value_one_sided_positive"]
                ),
                "criterion": "p_one_sided <= 0.05",
                "passed": bool(
                    nw.loc["primary_net_return", "p_value_one_sided_positive"] <= 0.05
                ),
            },
            {
                "gate": "return_increment_vs_internal_positive",
                "value": float(
                    nw.loc[
                        "primary_minus_internal_benchmark",
                        "p_value_one_sided_positive",
                    ]
                ),
                "criterion": "paired_p_one_sided <= 0.05",
                "passed": bool(
                    nw.loc[
                        "primary_minus_internal_benchmark",
                        "p_value_one_sided_positive",
                    ]
                    <= 0.05
                ),
            },
            {
                "gate": "bootstrap_sharpe_lower_positive",
                "value": float(boot["confidence_lower"]),
                "criterion": "95pct_lower > 0",
                "passed": bool(boot["confidence_lower"] > 0),
            },
            {
                "gate": "deflated_sharpe_95pct",
                "value": float(dsr.loc[0, "deflated_sharpe_ratio"]),
                "criterion": "DSR >= 0.95",
                "passed": bool(dsr.loc[0, "deflated_sharpe_ratio"] >= 0.95),
            },
            {
                "gate": "tree_leaf_permutation",
                "value": float(
                    perm.loc["leaf_test_ic_spread", "monte_carlo_ci_upper"]
                ),
                "criterion": "upper 95pct Monte Carlo bound <= 0.05",
                "passed": bool(
                    perm.loc["leaf_test_ic_spread", "monte_carlo_ci_upper"]
                    <= 0.05
                ),
            },
            {
                "gate": "filter_sharpe_permutation",
                "value": float(
                    perm.loc["filter_sharpe_increment", "monte_carlo_ci_upper"]
                ),
                "criterion": "upper 95pct Monte Carlo bound <= 0.05",
                "passed": bool(
                    perm.loc["filter_sharpe_increment", "monte_carlo_ci_upper"]
                    <= 0.05
                ),
            },
        ]
        return pd.DataFrame(rows)

    @staticmethod
    def _scope_coverage() -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "dimension": "subperiod",
                    "status": "implemented",
                    "limitation": "small samples per block",
                },
                {
                    "dimension": "liquidity",
                    "status": "implemented_descriptive",
                    "limitation": "cross-sectional Yahoo proxy",
                },
                {
                    "dimension": "market_stress",
                    "status": "implemented_descriptive",
                    "limitation": "classified ex post by absolute market return",
                },
                {
                    "dimension": "sector",
                    "status": "not_available",
                    "limitation": "no point-in-time sector history",
                },
                {
                    "dimension": "size",
                    "status": "not_available",
                    "limitation": "no point-in-time market capitalization",
                },
                {
                    "dimension": "rebalance_frequency",
                    "status": "not_implemented",
                    "limitation": "monthly labels do not identify safe intra-hold exits",
                },
                {
                    "dimension": "short_availability",
                    "status": "not_available",
                    "limitation": "Yahoo has no historical borrow availability",
                },
            ]
        )

    def _performance(self, returns: pd.Series) -> dict[str, float | int]:
        values = returns.dropna().astype(float)
        if len(values) < 2:
            return {
                "months": len(values),
                "annualized_return": np.nan,
                "annualized_volatility": np.nan,
                "sharpe": np.nan,
                "max_drawdown": np.nan,
                "expected_shortfall_5pct": np.nan,
                "hit_rate": np.nan,
            }
        terminal = float((1.0 + values).prod())
        annualized_return = (
            terminal ** (self.parameters.annualization_periods / len(values)) - 1.0
            if terminal > 0
            else np.nan
        )
        volatility = float(
            values.std(ddof=1) * np.sqrt(self.parameters.annualization_periods)
        )
        sharpe = (
            float(values.mean() * self.parameters.annualization_periods / volatility)
            if volatility > 0
            else np.nan
        )
        wealth = (1.0 + values).cumprod()
        drawdown = wealth / wealth.cummax() - 1.0
        tail_count = max(1, int(np.ceil(len(values) * 0.05)))
        return {
            "months": len(values),
            "annualized_return": float(annualized_return),
            "annualized_volatility": volatility,
            "sharpe": sharpe,
            "max_drawdown": float(drawdown.min()),
            "expected_shortfall_5pct": float(values.nsmallest(tail_count).mean()),
            "hit_rate": float((values > 0.0).mean()),
        }
