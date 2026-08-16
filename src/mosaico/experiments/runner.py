from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from mosaico.config.schemas import (
    DiagnosticExperimentConfig,
    ExperimentConfig,
    FinalValidationExperimentConfig,
    FixedRegionExperimentConfig,
    PortfolioExperimentConfig,
    RandomLeavesExperimentConfig,
    ShallowTreeExperimentConfig,
)
from mosaico.data.benchmarks import BcbCdiSource
from mosaico.data.panel import PointInTimePanelBuilder
from mosaico.data.quality import DataQualityAuditor
from mosaico.data.sources import YFinancePriceSource
from mosaico.models.confidence import RegionConfidenceEstimator
from mosaico.models.fixed_regions import FixedRegionBacktester
from mosaico.models.ridge import RidgeBenchmarkBacktester
from mosaico.models.tree_backtest import ShallowTreeBacktester
from mosaico.portfolio.construction import PortfolioConstructionBacktester
from mosaico.reporting.final_validation_charts import FinalValidationChartBuilder
from mosaico.reporting.portfolio_charts import PortfolioChartBuilder
from mosaico.validation.diagnostics import FeatureAblationResult, RidgeDiagnosticSuite
from mosaico.validation.final_validation import FinalValidationSuite
from mosaico.validation.metrics import (
    comparative_performance_table,
    multi_strategy_performance_table,
    performance_table,
)
from mosaico.validation.random_leaves import RandomLeavesTester
from mosaico.validation.tree_diagnostics import TreeDiagnosticSuite

DATE_COLUMNS = [
    "decision_date",
    "information_cutoff",
    "source_max_timestamp",
    "execution_date",
    "label_end_date",
]


class ExperimentRunner:
    def __init__(self, config: ExperimentConfig, config_path: Path) -> None:
        self.config = config
        self.config_path = config_path

    def build_data(self) -> pd.DataFrame:
        source = YFinancePriceSource()
        prices = source.load(self.config.data, self.config.outputs.raw_directory)
        panel = PointInTimePanelBuilder(self.config).build(prices)
        self.config.outputs.processed_directory.mkdir(parents=True, exist_ok=True)
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        panel.to_csv(panel_path, index=False)
        quality = DataQualityAuditor.summarize(panel)
        observed_assets = sorted(
            set(prices["asset"].astype(str)).difference({self.config.data.market_ticker})
        )
        unavailable_assets = sorted(set(self.config.data.candidate_tickers) - set(observed_assets))
        quality_payload = asdict(quality)
        quality_payload.update(
            {
                "requested_candidate_assets": len(self.config.data.candidate_tickers),
                "downloaded_candidate_assets": len(observed_assets),
                "unavailable_candidate_assets": unavailable_assets,
            }
        )
        self._write_json(
            self.config.outputs.processed_directory / "data_quality.json",
            quality_payload,
        )
        self._write_manifest("build-data", {"panel": panel_path})
        return panel

    def run_benchmark(self, rebuild_data: bool = False) -> pd.DataFrame:
        panel = self._load_panel(rebuild_data=rebuild_data)

        result = RidgeBenchmarkBacktester(self.config).run(panel)
        artifact_dir = self.config.outputs.artifacts_directory / "E100_ridge_global"
        artifact_dir.mkdir(parents=True, exist_ok=True)
        predictions_path = artifact_dir / "predictions.csv"
        weights_path = artifact_dir / "weights.csv"
        returns_path = artifact_dir / "monthly_returns.csv"
        metrics_path = artifact_dir / "performance_metrics.csv"
        coefficients_path = artifact_dir / "coefficient_history.csv"
        result.predictions.to_csv(predictions_path, index=False)
        result.weights.to_csv(weights_path, index=False)
        result.monthly_returns.to_csv(returns_path, index=False)
        metrics = performance_table(result.monthly_returns)
        metrics.to_csv(metrics_path)
        result.coefficients.to_csv(coefficients_path, index=False)
        self._write_manifest(
            "run-benchmark",
            {
                "predictions": predictions_path,
                "weights": weights_path,
                "returns": returns_path,
                "metrics": metrics_path,
                "coefficients": coefficients_path,
            },
            directory=artifact_dir,
        )
        return metrics

    def run_fixed_regions(
        self,
        region_config: FixedRegionExperimentConfig,
        region_config_path: Path,
    ) -> pd.DataFrame:
        panel = self._load_panel()

        result = FixedRegionBacktester(region_config).run(panel)
        e200_directory = self.config.outputs.artifacts_directory / "E200_fixed_regions"
        e210_directory = (
            self.config.outputs.artifacts_directory / "E210_fixed_regions_shrinkage"
        )
        e200_directory.mkdir(parents=True, exist_ok=True)
        e210_directory.mkdir(parents=True, exist_ok=True)

        validation_ic_path = e200_directory / "validation_period_group_ic.csv"
        test_ic_path = e200_directory / "test_period_group_ic.csv"
        test_summary_path = e200_directory / "test_group_summary.csv"
        result.validation_period_ic.to_csv(validation_ic_path, index=False)
        result.test_group_ic.to_csv(test_ic_path, index=False)
        test_summary = RegionConfidenceEstimator(region_config.regions).summarize(
            result.test_group_ic
        )
        test_summary.loc[
            :,
            [
                "region",
                "periods",
                "mean_ic",
                "ic_standard_deviation",
                "hit_rate",
                "icir_raw",
            ],
        ].to_csv(test_summary_path, index=False)

        confidence_path = e210_directory / "confidence_history.csv"
        predictions_path = e210_directory / "test_predictions.csv"
        weights_path = e210_directory / "weights.csv"
        returns_path = e210_directory / "monthly_returns.csv"
        metrics_path = e210_directory / "performance_comparison.csv"
        result.confidence_history.to_csv(confidence_path, index=False)
        result.test_predictions.to_csv(predictions_path, index=False)
        result.weights.to_csv(weights_path, index=False)
        result.monthly_returns.to_csv(returns_path, index=False)
        metrics = comparative_performance_table(result.monthly_returns)
        metrics.to_csv(metrics_path)

        config_paths = {
            "base": region_config.base_config_path,
            "fixed_regions": region_config_path,
        }
        self._write_manifest(
            "run-fixed-regions",
            {
                "validation_group_ic": validation_ic_path,
                "test_group_ic": test_ic_path,
                "test_group_summary": test_summary_path,
            },
            directory=e200_directory,
            experiment_id="E200_fixed_regions",
            config_paths=config_paths,
        )
        self._write_manifest(
            "run-fixed-regions-confidence",
            {
                "confidence": confidence_path,
                "predictions": predictions_path,
                "weights": weights_path,
                "returns": returns_path,
                "metrics": metrics_path,
            },
            directory=e210_directory,
            experiment_id="E210_fixed_regions_shrinkage",
            config_paths=config_paths,
        )
        return metrics

    def run_diagnostics(
        self,
        diagnostic_config: DiagnosticExperimentConfig,
        diagnostic_config_path: Path,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        panel = self._load_panel()

        suite = RidgeDiagnosticSuite(diagnostic_config)
        ablation = suite.run_feature_ablations(panel)
        all_feature_predictions = ablation.predictions.loc[
            ablation.predictions["variant"] == "all_features"
        ].copy()
        between_within_period, between_within_summary = suite.decompose_between_within(
            all_feature_predictions, panel
        )
        fixed_result = FixedRegionBacktester(diagnostic_config.fixed_regions).run(panel)
        subperiods = suite.calculate_subperiods(
            ablation.monthly_returns, fixed_result.monthly_returns
        )

        ridge_weights = ablation.weights.loc[
            ablation.weights["variant"] == "all_features"
        ].assign(strategy="ridge_global")
        candidate_variant = diagnostic_config.diagnostics.candidate_variant
        candidate_weights = ablation.weights.loc[
            ablation.weights["variant"] == candidate_variant
        ].assign(strategy=f"{candidate_variant}_candidate")
        fixed_weights = fixed_result.weights.loc[
            fixed_result.weights["strategy"] == "fixed_regions_confidence"
        ]
        audit_weights = pd.concat(
            [ridge_weights, candidate_weights, fixed_weights], ignore_index=True
        )
        ridge_returns = (
            ablation.monthly_returns.loc[
                ablation.monthly_returns["variant"] == "all_features",
                ["decision_date", "net_return"],
            ]
            .copy()
            .assign(strategy="ridge_global")
        )
        fixed_returns = fixed_result.monthly_returns.loc[
            :, ["decision_date", "fixed_regions_net_return"]
        ].rename(columns={"fixed_regions_net_return": "net_return"})
        fixed_returns["strategy"] = "fixed_regions_confidence"
        candidate_returns = (
            ablation.monthly_returns.loc[
                ablation.monthly_returns["variant"] == candidate_variant,
                ["decision_date", "net_return"],
            ]
            .copy()
            .assign(strategy=f"{candidate_variant}_candidate")
        )
        audit_returns = pd.concat(
            [ridge_returns, candidate_returns, fixed_returns], ignore_index=True
        )
        holding_audit = suite.audit_holdings(panel, audit_weights, audit_returns)
        daily_audit = suite.audit_cached_daily_prices(self.config.outputs.raw_directory)
        held_discontinuities = suite.audit_held_price_discontinuities(
            panel, audit_weights, daily_audit
        )
        discontinuity_sensitivity = suite.discontinuity_sensitivity(
            audit_returns, held_discontinuities
        )

        artifact_directory = (
            self.config.outputs.artifacts_directory / "E120_ridge_diagnostics"
        )
        artifact_directory.mkdir(parents=True, exist_ok=True)
        outputs = {
            "feature_ablation_summary": artifact_directory
            / "feature_ablation_summary.csv",
            "feature_ablation_monthly": artifact_directory
            / "feature_ablation_monthly_returns.csv",
            "feature_ablation_predictions": artifact_directory
            / "feature_ablation_predictions.csv",
            "feature_ablation_weights": artifact_directory / "feature_ablation_weights.csv",
            "feature_coefficients": artifact_directory / "feature_coefficients.csv",
            "between_within_period": artifact_directory / "between_within_period.csv",
            "between_within_summary": artifact_directory / "between_within_summary.csv",
            "subperiod_metrics": artifact_directory / "subperiod_metrics.csv",
            "worst_months": artifact_directory / "worst_months.csv",
            "worst_contributors": artifact_directory / "worst_contributors.csv",
            "extreme_monthly_positions": artifact_directory
            / "extreme_monthly_positions.csv",
            "portfolio_concentration": artifact_directory
            / "portfolio_concentration.csv",
            "daily_price_discontinuities": artifact_directory
            / "daily_price_discontinuities.csv",
            "held_price_discontinuities": artifact_directory
            / "held_price_discontinuities.csv",
            "discontinuity_sensitivity": artifact_directory
            / "discontinuity_sensitivity.csv",
            "capability_gaps": artifact_directory / "capability_gaps.json",
        }
        ablation.summary.to_csv(outputs["feature_ablation_summary"], index=False)
        ablation.monthly_returns.to_csv(outputs["feature_ablation_monthly"], index=False)
        ablation.predictions.to_csv(outputs["feature_ablation_predictions"], index=False)
        ablation.weights.to_csv(outputs["feature_ablation_weights"], index=False)
        ablation.coefficients.to_csv(outputs["feature_coefficients"], index=False)
        between_within_period.to_csv(outputs["between_within_period"], index=False)
        between_within_summary.to_csv(outputs["between_within_summary"], index=False)
        subperiods.to_csv(outputs["subperiod_metrics"], index=False)
        holding_audit.worst_months.to_csv(outputs["worst_months"], index=False)
        holding_audit.worst_contributors.to_csv(
            outputs["worst_contributors"], index=False
        )
        holding_audit.extreme_monthly_positions.to_csv(
            outputs["extreme_monthly_positions"], index=False
        )
        holding_audit.portfolio_concentration.to_csv(
            outputs["portfolio_concentration"], index=False
        )
        daily_audit.to_csv(outputs["daily_price_discontinuities"], index=False)
        held_discontinuities.to_csv(outputs["held_price_discontinuities"], index=False)
        discontinuity_sensitivity.to_csv(
            outputs["discontinuity_sensitivity"], index=False
        )
        self._write_json(
            outputs["capability_gaps"],
            {
                "sector_concentration": (
                    "Não verificável: o painel MVP não contém classificação setorial "
                    "point-in-time. Não foi usado setor atual como substituto."
                ),
                "short_availability": (
                    "Não verificável: Yahoo Finance não fornece disponibilidade ou "
                    "taxa histórica de aluguel. Shorts do MVP são hipotéticos."
                ),
                "corporate_actions": (
                    "Parcial: preços são autoajustados, mas ações corporativas não foram "
                    "armazenadas. O arquivo de descontinuidades sinaliza casos para revisão, "
                    "sem classificá-los como eventos ou erros."
                ),
            },
        )
        self._write_manifest(
            "run-diagnostics",
            outputs,
            directory=artifact_directory,
            experiment_id=diagnostic_config.experiment_id,
            config_paths={
                "base": diagnostic_config.base_config_path,
                "fixed_regions": diagnostic_config.fixed_regions_config_path,
                "diagnostics": diagnostic_config_path,
            },
        )
        self._write_candidate_artifacts(
            diagnostic_config,
            diagnostic_config_path,
            ablation,
            held_discontinuities,
        )
        return ablation.summary, between_within_summary, subperiods

    def run_shallow_tree(
        self,
        tree_config: ShallowTreeExperimentConfig,
        tree_config_path: Path,
    ) -> pd.DataFrame:
        panel = self._load_panel()

        result = ShallowTreeBacktester(tree_config).run(panel)
        diagnostics = TreeDiagnosticSuite().run(
            result.monthly_returns,
            result.confidence_history,
            result.test_leaf_ic,
            result.tree_structure,
        )
        e300_directory = self.config.outputs.artifacts_directory / "E300_shallow_tree"
        e310_directory = self.config.outputs.artifacts_directory / "E310_leaf_icir"
        e300_directory.mkdir(parents=True, exist_ok=True)
        e310_directory.mkdir(parents=True, exist_ok=True)
        e300_outputs = {
            "oof_predictions": e300_directory / "inner_oof_predictions.csv",
            "tree_structure": e300_directory / "tree_structure_history.csv",
            "leaf_training_summary": e300_directory / "leaf_training_summary.csv",
            "test_leaf_ic": e300_directory / "test_leaf_ic.csv",
            "leaf_transfer_detail": e300_directory / "leaf_transfer_detail.csv",
            "leaf_transfer_summary": e300_directory / "leaf_transfer_summary.csv",
            "split_stability": e300_directory / "split_stability.csv",
            "subperiod_performance": e300_directory / "subperiod_performance.csv",
            "incremental_summary": e300_directory / "incremental_summary.csv",
        }
        result.oof_predictions.to_csv(e300_outputs["oof_predictions"], index=False)
        result.tree_structure.to_csv(e300_outputs["tree_structure"], index=False)
        result.leaf_training_summary.to_csv(
            e300_outputs["leaf_training_summary"], index=False
        )
        result.test_leaf_ic.to_csv(e300_outputs["test_leaf_ic"], index=False)
        diagnostics.leaf_transfer_detail.to_csv(
            e300_outputs["leaf_transfer_detail"], index=False
        )
        diagnostics.leaf_transfer_summary.to_csv(
            e300_outputs["leaf_transfer_summary"], index=False
        )
        diagnostics.split_stability.to_csv(
            e300_outputs["split_stability"], index=False
        )
        diagnostics.subperiod_performance.to_csv(
            e300_outputs["subperiod_performance"], index=False
        )
        diagnostics.incremental_summary.to_csv(
            e300_outputs["incremental_summary"], index=False
        )

        metrics = multi_strategy_performance_table(
            result.monthly_returns,
            {
                "momentum_global": "Momentum global D10-D1",
                "tree_filter": "Folhas elegíveis pesos iguais",
                "tree_confidence": "Árvore + confiança ICIR",
            },
        )
        e310_outputs = {
            "validation_leaf_ic": e310_directory / "validation_leaf_ic.csv",
            "validation_predictions": e310_directory / "validation_predictions.csv",
            "confidence": e310_directory / "confidence_history.csv",
            "predictions": e310_directory / "test_predictions.csv",
            "weights": e310_directory / "weights.csv",
            "returns": e310_directory / "monthly_returns.csv",
            "metrics": e310_directory / "performance_comparison.csv",
        }
        result.validation_period_ic.to_csv(
            e310_outputs["validation_leaf_ic"], index=False
        )
        result.validation_predictions.to_csv(
            e310_outputs["validation_predictions"], index=False
        )
        result.confidence_history.to_csv(e310_outputs["confidence"], index=False)
        result.test_predictions.to_csv(e310_outputs["predictions"], index=False)
        result.weights.to_csv(e310_outputs["weights"], index=False)
        result.monthly_returns.to_csv(e310_outputs["returns"], index=False)
        metrics.to_csv(e310_outputs["metrics"])

        config_paths = {"base": tree_config.base_config_path, "tree": tree_config_path}
        self._write_manifest(
            "run-shallow-tree",
            e300_outputs,
            directory=e300_directory,
            experiment_id="E300_shallow_tree",
            config_paths=config_paths,
        )
        self._write_manifest(
            "run-leaf-confidence",
            e310_outputs,
            directory=e310_directory,
            experiment_id="E310_leaf_icir",
            config_paths=config_paths,
        )
        return metrics

    def run_random_leaves(
        self,
        random_config: RandomLeavesExperimentConfig,
        random_config_path: Path,
    ) -> pd.DataFrame:
        panel = self._load_panel()
        actual = ShallowTreeBacktester(random_config.tree_experiment).run(panel)
        result = RandomLeavesTester(random_config).run(actual)
        directory = self.config.outputs.artifacts_directory / "E320_random_leaves"
        directory.mkdir(parents=True, exist_ok=True)
        outputs = {
            "null_distribution": directory / "null_distribution.csv",
            "empirical_summary": directory / "empirical_summary.csv",
        }
        result.null_distribution.to_csv(outputs["null_distribution"], index=False)
        result.empirical_summary.to_csv(outputs["empirical_summary"], index=False)
        self._write_manifest(
            "run-random-leaves",
            outputs,
            directory=directory,
            experiment_id=random_config.experiment_id,
            config_paths={
                "base": random_config.tree_experiment.base_config_path,
                "tree": random_config.tree_config_path,
                "random_leaves": random_config_path,
            },
        )
        return result.empirical_summary.set_index("metric")

    def run_portfolio_construction(
        self,
        portfolio_config: PortfolioExperimentConfig,
        portfolio_config_path: Path,
    ) -> pd.DataFrame:
        panel = self._load_panel()
        tree_result = ShallowTreeBacktester(portfolio_config.tree_experiment).run(panel)
        result = PortfolioConstructionBacktester(portfolio_config).run(panel, tree_result)
        metrics = multi_strategy_performance_table(
            result.monthly_returns,
            {
                "alpha_equal_weight": "E400 alpha D10-D1 pesos iguais",
                "risk_controlled": "E410 controle de risco",
                "optimized": "E420 alpha-risco-turnover",
            },
        )

        root = self.config.outputs.artifacts_directory
        directories = {
            "E400": root / "E400_equal_weight_costed",
            "E410": root / "E410_risk_controlled",
            "E420": root / "E420_optimized",
        }
        for directory in directories.values():
            directory.mkdir(parents=True, exist_ok=True)

        e400_outputs = {
            "weights": directories["E400"] / "weights.csv",
            "monthly_returns": directories["E400"] / "monthly_returns.csv",
            "cost_sensitivity": directories["E400"] / "cost_sensitivity.csv",
            "selection_audit": directories["E400"] / "selection_audit.csv",
        }
        result.weights.loc[result.weights["strategy"] == "alpha_equal_weight"].to_csv(
            e400_outputs["weights"], index=False
        )
        self._strategy_columns(result.monthly_returns, "alpha_equal_weight").to_csv(
            e400_outputs["monthly_returns"], index=False
        )
        result.cost_sensitivity.loc[
            result.cost_sensitivity["strategy"] == "alpha_equal_weight"
        ].to_csv(e400_outputs["cost_sensitivity"], index=False)
        result.selection_audit.to_csv(e400_outputs["selection_audit"], index=False)

        e410_outputs = {
            "weights": directories["E410"] / "weights.csv",
            "monthly_returns": directories["E410"] / "monthly_returns.csv",
            "covariance_diagnostics": (
                directories["E410"] / "covariance_diagnostics.csv"
            ),
            "constraint_summary": directories["E410"] / "constraint_summary.csv",
        }
        result.weights.loc[result.weights["strategy"] == "risk_controlled"].to_csv(
            e410_outputs["weights"], index=False
        )
        self._strategy_columns(result.monthly_returns, "risk_controlled").to_csv(
            e410_outputs["monthly_returns"], index=False
        )
        result.covariance_diagnostics.to_csv(
            e410_outputs["covariance_diagnostics"], index=False
        )
        result.constraint_summary.loc[
            result.constraint_summary["strategy"] == "risk_controlled"
        ].to_csv(e410_outputs["constraint_summary"], index=False)

        e420_outputs = {
            "weights": directories["E420"] / "weights.csv",
            "monthly_returns": directories["E420"] / "monthly_returns.csv",
            "performance_comparison": directories["E420"] / "performance_comparison.csv",
            "cost_sensitivity": directories["E420"] / "cost_sensitivity.csv",
            "constraint_summary": directories["E420"] / "constraint_summary.csv",
        }
        figure_outputs = PortfolioChartBuilder().build_all(
            result.monthly_returns,
            metrics,
            result.cost_sensitivity,
            directories["E420"],
        )
        e420_outputs.update(figure_outputs)
        result.weights.loc[result.weights["strategy"] == "optimized"].to_csv(
            e420_outputs["weights"], index=False
        )
        result.monthly_returns.to_csv(e420_outputs["monthly_returns"], index=False)
        metrics.to_csv(e420_outputs["performance_comparison"])
        result.cost_sensitivity.to_csv(e420_outputs["cost_sensitivity"], index=False)
        result.constraint_summary.to_csv(
            e420_outputs["constraint_summary"], index=False
        )

        config_paths = {
            "base": portfolio_config.tree_experiment.base_config_path,
            "tree": portfolio_config.tree_config_path,
            "portfolio": portfolio_config_path,
        }
        self._write_manifest(
            "run-equal-weight-costed",
            e400_outputs,
            directory=directories["E400"],
            experiment_id="E400_equal_weight_costed",
            config_paths=config_paths,
        )
        self._write_manifest(
            "run-risk-controlled",
            e410_outputs,
            directory=directories["E410"],
            experiment_id="E410_risk_controlled",
            config_paths=config_paths,
        )
        self._write_manifest(
            "run-optimized",
            e420_outputs,
            directory=directories["E420"],
            experiment_id="E420_optimized",
            config_paths=config_paths,
        )
        return metrics

    def run_final_validation(
        self,
        validation_config: FinalValidationExperimentConfig,
        validation_config_path: Path,
        *,
        rebuild_data: bool = False,
    ) -> pd.DataFrame:
        panel = self._load_panel(rebuild_data=rebuild_data)

        ablation = RidgeDiagnosticSuite(
            validation_config.diagnostics
        ).run_feature_ablations(panel)
        fixed = FixedRegionBacktester(validation_config.diagnostics.fixed_regions).run(
            panel
        )
        tree = ShallowTreeBacktester(
            validation_config.portfolio.tree_experiment
        ).run(panel)
        portfolio = PortfolioConstructionBacktester(validation_config.portfolio).run(
            panel, tree
        )
        random_leaves = RandomLeavesTester(validation_config.random_leaves).run(tree)

        execution_dates = pd.to_datetime(tree.test_predictions["execution_date"])
        label_dates = pd.to_datetime(tree.test_predictions["label_end_date"])
        cdi_path = (
            self.config.outputs.raw_directory
            / validation_config.validation.cdi_cache_filename
        )
        cdi = BcbCdiSource().load(
            validation_config.validation.cdi_sgs_series,
            execution_dates.min().to_period("M").start_time.date(),
            label_dates.max().to_period("M").end_time.date(),
            cdi_path,
        )
        result = FinalValidationSuite(validation_config).run(
            ablation,
            fixed,
            tree,
            portfolio,
            random_leaves,
            cdi,
        )
        directory = self.config.outputs.artifacts_directory / "E500_final_validation"
        directory.mkdir(parents=True, exist_ok=True)
        outputs = {
            "trial_returns": directory / "trial_returns.csv",
            "trial_catalog": directory / "trial_catalog.csv",
            "newey_west": directory / "newey_west.csv",
            "feature_ic_multiple_testing": (
                directory / "feature_ic_multiple_testing.csv"
            ),
            "bootstrap_summary": directory / "bootstrap_summary.csv",
            "bootstrap_primary_distribution": (
                directory / "bootstrap_primary_distribution.csv"
            ),
            "bootstrap_paired_comparisons": (
                directory / "bootstrap_paired_comparisons.csv"
            ),
            "deflated_sharpe": directory / "deflated_sharpe.csv",
            "subperiod_performance": directory / "subperiod_performance.csv",
            "regime_performance": directory / "regime_performance.csv",
            "extreme_sensitivity": directory / "extreme_sensitivity.csv",
            "leave_one_out": directory / "leave_one_out.csv",
            "permutation_summary": directory / "permutation_summary.csv",
            "benchmark_returns": directory / "benchmark_returns.csv",
            "evidence_gates": directory / "evidence_gates.csv",
            "scope_coverage": directory / "scope_coverage.csv",
        }
        result.trial_returns.to_csv(outputs["trial_returns"], index=False)
        result.trial_catalog.to_csv(outputs["trial_catalog"], index=False)
        result.newey_west.to_csv(outputs["newey_west"], index=False)
        result.feature_ic_multiple_testing.to_csv(
            outputs["feature_ic_multiple_testing"], index=False
        )
        result.bootstrap_summary.to_csv(outputs["bootstrap_summary"], index=False)
        result.bootstrap_primary_distribution.to_csv(
            outputs["bootstrap_primary_distribution"], index=False
        )
        result.bootstrap_paired_comparisons.to_csv(
            outputs["bootstrap_paired_comparisons"], index=False
        )
        result.deflated_sharpe.to_csv(outputs["deflated_sharpe"], index=False)
        result.subperiod_performance.to_csv(
            outputs["subperiod_performance"], index=False
        )
        result.regime_performance.to_csv(outputs["regime_performance"], index=False)
        result.extreme_sensitivity.to_csv(outputs["extreme_sensitivity"], index=False)
        result.leave_one_out.to_csv(outputs["leave_one_out"], index=False)
        result.permutation_summary.to_csv(
            outputs["permutation_summary"], index=False
        )
        result.benchmark_returns.to_csv(outputs["benchmark_returns"], index=False)
        result.evidence_gates.to_csv(outputs["evidence_gates"], index=False)
        result.scope_coverage.to_csv(outputs["scope_coverage"], index=False)
        outputs.update(
            FinalValidationChartBuilder().build_all(
                result.benchmark_returns,
                result.newey_west,
                result.bootstrap_summary,
                result.subperiod_performance,
                directory,
            )
        )
        self._write_manifest(
            "run-final-validation",
            outputs,
            directory=directory,
            experiment_id=validation_config.experiment_id,
            config_paths={
                "base": validation_config.portfolio.tree_experiment.base_config_path,
                "diagnostics": validation_config.diagnostic_config_path,
                "random_leaves": validation_config.random_leaves_config_path,
                "portfolio": validation_config.portfolio_config_path,
                "final_validation": validation_config_path,
            },
        )
        return result.evidence_gates.set_index("gate")

    @staticmethod
    def _strategy_columns(frame: pd.DataFrame, strategy: str) -> pd.DataFrame:
        common = ["fold_id", "decision_date"]
        strategy_columns = [
            column for column in frame.columns if column.startswith(f"{strategy}_")
        ]
        return frame.loc[:, [*common, *strategy_columns]]

    def _write_candidate_artifacts(
        self,
        diagnostic_config: DiagnosticExperimentConfig,
        diagnostic_config_path: Path,
        ablation: FeatureAblationResult,
        held_discontinuities: pd.DataFrame,
    ) -> None:
        variant = diagnostic_config.diagnostics.candidate_variant
        candidate_id = f"E130_{variant}_candidate"
        directory = self.config.outputs.artifacts_directory / candidate_id
        directory.mkdir(parents=True, exist_ok=True)
        predictions = ablation.predictions.loc[ablation.predictions["variant"] == variant]
        weights = ablation.weights.loc[ablation.weights["variant"] == variant]
        returns = ablation.monthly_returns.loc[
            ablation.monthly_returns["variant"] == variant
        ]
        coefficients = ablation.coefficients.loc[
            ablation.coefficients["variant"] == variant
        ]
        outputs = {
            "predictions": directory / "predictions.csv",
            "weights": directory / "weights.csv",
            "returns": directory / "monthly_returns.csv",
            "metrics": directory / "performance_metrics.csv",
            "coefficients": directory / "coefficient_history.csv",
            "selection_status": directory / "selection_status.json",
        }
        predictions.to_csv(outputs["predictions"], index=False)
        weights.to_csv(outputs["weights"], index=False)
        returns.to_csv(outputs["returns"], index=False)
        performance_table(returns).to_csv(outputs["metrics"])
        coefficients.to_csv(outputs["coefficients"], index=False)
        affected = held_discontinuities.loc[
            held_discontinuities["strategy"] == f"{variant}_candidate"
        ]
        self._write_json(
            outputs["selection_status"],
            {
                "experiment_id": candidate_id,
                "variant": variant,
                "status": "research_candidate_not_confirmed",
                "selected_after_observing_E120_test_results": True,
                "may_be_used_as_final_validated_result": False,
                "required_next_step": (
                    "Congelar a especificação e avaliá-la em dados realmente intocados "
                    "ou aplicar correção formal por múltiplos testes."
                ),
                "held_price_discontinuities_requiring_classification": len(affected),
            },
        )
        self._write_manifest(
            "materialize-diagnostic-candidate",
            outputs,
            directory=directory,
            experiment_id=candidate_id,
            config_paths={"diagnostics": diagnostic_config_path},
        )

    def _load_panel(self, *, rebuild_data: bool = False) -> pd.DataFrame:
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        manifest_path = self.config.outputs.processed_directory / "manifest.json"
        if rebuild_data or not panel_path.exists() or not manifest_path.exists():
            return self.build_data()

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected_config_hash = self._sha256(self.config_path)
        recorded_config_hash = (
            manifest.get("configs", {}).get("base", {}).get("sha256")
        )
        outputs = manifest.get("outputs", {})
        panel_record = outputs.get("panel", {})
        recorded_panel_hash = (
            panel_record.get("sha256") if isinstance(panel_record, dict) else None
        )
        actual_panel_hash = self._sha256(panel_path)
        if recorded_config_hash != expected_config_hash:
            raise ValueError(
                "Cache processado incompatível com a configuração atual; "
                "reexecute com --rebuild-data"
            )
        if recorded_panel_hash != actual_panel_hash:
            raise ValueError(
                "Hash do painel processado ausente ou divergente; "
                "reexecute com --rebuild-data"
            )
        return pd.read_csv(panel_path, parse_dates=DATE_COLUMNS)

    def _write_manifest(
        self,
        command: str,
        outputs: dict[str, Path],
        directory: Path | None = None,
        experiment_id: str | None = None,
        config_paths: dict[str, Path] | None = None,
    ) -> None:
        effective_config_paths = config_paths or {"base": self.config_path}
        git_state = self._git_state()
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        input_paths = sorted(
            [
                *self.config.outputs.raw_directory.glob("*.csv"),
                *([panel_path] if panel_path.exists() and command != "build-data" else []),
            ],
            key=str,
        )
        payload = {
            "experiment_id": experiment_id or self.config.experiment_id,
            "command": command,
            "created_at_utc": datetime.now(UTC).isoformat(),
            "configs": {
                name: {
                    "path": str(path),
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
                for name, path in effective_config_paths.items()
            },
            "code": git_state,
            "inputs": {
                str(path): {"sha256": self._sha256(path), "bytes": path.stat().st_size}
                for path in input_paths
            },
            "outputs": {
                name: {
                    "path": str(path),
                    "sha256": self._sha256(path),
                    "bytes": path.stat().st_size,
                }
                for name, path in outputs.items()
            },
            "known_limitations": [
                "Yahoo Finance é uma fonte de pesquisa, não point-in-time auditável.",
                "A lista candidata é congelada ex post e contém survivorship/selection bias.",
                "O benchmark inicial é financeiramente neutro, mas não impõe beta ou setor zero.",
            ],
        }
        target = directory or self.config.outputs.processed_directory
        target.mkdir(parents=True, exist_ok=True)
        self._write_json(target / "manifest.json", payload)

    @staticmethod
    def _sha256(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @staticmethod
    def _git_state() -> dict[str, object]:
        try:
            commit = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            status = subprocess.run(
                ["git", "status", "--porcelain"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.splitlines()
            return {
                "commit": commit,
                "worktree_dirty": bool(status),
                "changed_paths": status,
            }
        except (OSError, subprocess.CalledProcessError):
            return {"commit": None, "worktree_dirty": None, "changed_paths": []}

    @staticmethod
    def _write_json(path: Path, payload: dict[str, Any]) -> None:
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n",
            encoding="utf-8",
        )
