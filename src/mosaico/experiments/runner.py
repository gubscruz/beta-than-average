from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from mosaico.config.schemas import (
    DiagnosticExperimentConfig,
    ExperimentConfig,
    FixedRegionExperimentConfig,
    PortfolioExperimentConfig,
    RandomLeavesExperimentConfig,
    ShallowTreeExperimentConfig,
)
from mosaico.data.panel import PointInTimePanelBuilder
from mosaico.data.quality import DataQualityAuditor
from mosaico.data.sources import YFinancePriceSource
from mosaico.models.confidence import RegionConfidenceEstimator
from mosaico.models.fixed_regions import FixedRegionBacktester
from mosaico.models.ridge import RidgeBenchmarkBacktester
from mosaico.models.tree_backtest import ShallowTreeBacktester
from mosaico.portfolio.construction import PortfolioConstructionBacktester
from mosaico.reporting.portfolio_charts import PortfolioChartBuilder
from mosaico.validation.diagnostics import FeatureAblationResult, RidgeDiagnosticSuite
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
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        if rebuild_data or not panel_path.exists():
            panel = self.build_data()
        else:
            panel = pd.read_csv(panel_path, parse_dates=DATE_COLUMNS)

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
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        if not panel_path.exists():
            panel = self.build_data()
        else:
            panel = pd.read_csv(panel_path, parse_dates=DATE_COLUMNS)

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
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        if not panel_path.exists():
            panel = self.build_data()
        else:
            panel = pd.read_csv(panel_path, parse_dates=DATE_COLUMNS)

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
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        if not panel_path.exists():
            panel = self.build_data()
        else:
            panel = pd.read_csv(panel_path, parse_dates=DATE_COLUMNS)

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
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        if not panel_path.exists():
            panel = self.build_data()
        else:
            panel = pd.read_csv(panel_path, parse_dates=DATE_COLUMNS)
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
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        if not panel_path.exists():
            panel = self.build_data()
        else:
            panel = pd.read_csv(panel_path, parse_dates=DATE_COLUMNS)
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

    def _write_manifest(
        self,
        command: str,
        outputs: dict[str, Path],
        directory: Path | None = None,
        experiment_id: str | None = None,
        config_paths: dict[str, Path] | None = None,
    ) -> None:
        effective_config_paths = config_paths or {"base": self.config_path}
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
            "outputs": {name: str(path) for name, path in outputs.items()},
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
    def _write_json(path: Path, payload: dict[str, Any]) -> None:
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n",
            encoding="utf-8",
        )
