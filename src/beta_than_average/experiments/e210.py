"""E210 causal fixed-region confidence and equal-weight portfolio comparison."""

from __future__ import annotations

import json
import subprocess
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from beta_than_average.data.snapshots import SnapshotExistsError, sha256_file, write_csv_snapshot
from beta_than_average.models.conditional_walk_forward import (
    ConditionalWalkForwardConfig,
    run_conditional_ridge_walk_forward,
)
from beta_than_average.models.ridge_walk_forward import (
    RidgeExperimentError,
    load_ridge_experiment_config,
)
from beta_than_average.portfolio.equal_weight import (
    build_equal_weight_deciles,
    cost_column_name,
    portfolio_returns_with_costs,
)
from beta_than_average.regions.confidence import apply_causal_fixed_region_confidence
from beta_than_average.validation.inference import holm_adjust, newey_west_mean_test
from beta_than_average.validation.metrics import cross_sectional_spearman, performance_summary


@dataclass(frozen=True)
class FixedConfidenceConfig:
    experiment_id: str
    status: str
    base_model_config: Path
    reference_strategy: str
    retain_reference_model: bool
    split: ConditionalWalkForwardConfig
    grids: dict[str, tuple[str, str]]
    minimum_assets: int
    minimum_history_periods: int
    prior_strength_periods: float
    ic_standard_deviation_floor: float
    confidence_icir_scale: float
    strategies: tuple[str, ...]
    tail_fraction: float
    gross_exposure: float
    cost_bps: tuple[float, ...]
    central_cost_bps: float
    hac_lags: int
    alpha: float


def load_fixed_confidence_config(path: Path) -> FixedConfidenceConfig:
    with path.open("rb") as file:
        data = tomllib.load(file)
    required = {
        "experiment",
        "input",
        "walk_forward",
        "grids",
        "confidence",
        "portfolio",
        "statistics",
        "governance",
    }
    missing = sorted(required.difference(data))
    if missing:
        raise RidgeExperimentError(f"Missing E210 sections: {', '.join(missing)}.")
    experiment = data["experiment"]
    input_config = data["input"]
    walk = data["walk_forward"]
    confidence = data["confidence"]
    portfolio = data["portfolio"]
    statistics = data["statistics"]
    if confidence["test_history_update"] != (
        "only regional labels with label_end_date strictly before decision_date"
    ):
        raise RidgeExperimentError("E210 requires the frozen causal label-availability rule.")
    if confidence["lower_bound"] != 0.0 or confidence["upper_bound"] != 1.0:
        raise RidgeExperimentError("E210 confidence must be bounded to [0, 1].")
    if portfolio["zero_confidence_policy"] != "cash":
        raise RidgeExperimentError("E210 only supports cash when no region has confidence.")
    if statistics["multiple_testing_adjustment"] != "holm":
        raise RidgeExperimentError("E210 requires Holm adjustment.")
    return FixedConfidenceConfig(
        experiment_id=str(experiment["id"]),
        status=str(experiment["status"]),
        base_model_config=Path(input_config["base_model_config"]),
        reference_strategy=str(input_config["reference_strategy"]),
        retain_reference_model=bool(input_config["retain_reference_model"]),
        split=ConditionalWalkForwardConfig(
            train_periods=int(walk["training_periods"]),
            selection_periods=int(walk["alpha_selection_periods"]),
            calibration_periods=int(walk["confidence_calibration_periods"]),
            test_periods=int(walk["test_periods"]),
            step_periods=int(walk["step_periods"]),
            embargo_periods=int(walk["embargo_periods_between_roles"]),
            expanding=bool(walk["expanding"]),
        ),
        grids={
            name: (str(section["first_feature"]), str(section["second_feature"]))
            for name, section in data["grids"].items()
        },
        minimum_assets=int(confidence["minimum_assets_per_region_month"]),
        minimum_history_periods=int(confidence["minimum_history_periods"]),
        prior_strength_periods=float(confidence["prior_strength_periods"]),
        ic_standard_deviation_floor=float(confidence["ic_standard_deviation_floor"]),
        confidence_icir_scale=float(confidence["confidence_icir_scale"]),
        strategies=tuple(portfolio["strategies"]),
        tail_fraction=float(portfolio["tail_fraction"]),
        gross_exposure=float(portfolio["gross_exposure"]),
        cost_bps=tuple(float(value) for value in portfolio["cost_bps"]),
        central_cost_bps=float(portfolio["central_cost_bps"]),
        hac_lags=int(statistics["hac_lags"]),
        alpha=float(statistics["two_sided_alpha"]),
    )


def run_e210_file(
    panel_path: Path,
    config_path: Path,
    output_dir: Path,
    *,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Run independently calibrated regional confidence on nested test folds."""

    config = load_fixed_confidence_config(config_path)
    if config.experiment_id != "E210_fixed_regions_shrinkage" or config.status != "frozen":
        raise RidgeExperimentError("E210 must have its expected id and be frozen.")
    if not config.retain_reference_model:
        raise RidgeExperimentError("E210 cannot select a test-winning replacement model.")
    base_config_path = _resolve_from_repository(config.base_model_config, config_path)
    model_config = load_ridge_experiment_config(base_config_path)
    panel = pd.read_csv(panel_path, low_memory=False)
    nested = run_conditional_ridge_walk_forward(panel, model_config, config.split)
    scored, confidence_history = apply_causal_fixed_region_confidence(
        nested.calibration_predictions,
        nested.test_predictions,
        grids=config.grids,
        score_column="score",
        target_column=model_config.target,
        minimum_assets=config.minimum_assets,
        minimum_history_periods=config.minimum_history_periods,
        prior_strength_periods=config.prior_strength_periods,
        ic_standard_deviation_floor=config.ic_standard_deviation_floor,
        confidence_icir_scale=config.confidence_icir_scale,
    )
    portfolio = _all_strategy_returns(scored, model_config.realized_return, config)
    central_return = cost_column_name(config.central_cost_bps)
    strategy_summary, comparisons = _summarize_strategies(
        portfolio, central_return, config
    )
    nested_ic = cross_sectional_spearman(
        scored,
        date_column="decision_date",
        score_column="score",
        target_column=model_config.target,
        minimum_assets=model_config.minimum_assets_per_ic,
    )

    artifact_paths = {
        "scores": output_dir / "test_scores_with_confidence.csv.gz",
        "confidence": output_dir / "confidence_history.csv",
        "portfolio": output_dir / "portfolio_strategies.csv",
        "strategies": output_dir / "strategy_summary.csv",
        "comparisons": output_dir / "paired_comparisons.csv",
        "folds": output_dir / "folds.csv",
        "ic": output_dir / "nested_global_ic.csv",
        "run": output_dir / "summary.json",
    }
    existing = [path for path in artifact_paths.values() if path.exists()]
    if existing and not overwrite:
        raise SnapshotExistsError(f"Experiment artifacts exist: {', '.join(map(str, existing))}.")
    common_manifest = {
        "experiment_id": config.experiment_id,
        "configuration_sha256": sha256_file(config_path),
        "base_configuration_sha256": sha256_file(base_config_path),
        "input_panel_file_sha256": sha256_file(panel_path),
    }
    artifacts: dict[str, str] = {}
    for name, frame, compress in (
        ("scores", scored, True),
        ("confidence", confidence_history, False),
        ("portfolio", portfolio, False),
        ("strategies", strategy_summary, False),
        ("comparisons", comparisons, False),
        ("folds", nested.folds, False),
        ("ic", nested_ic, False),
    ):
        data_path, manifest_path = write_csv_snapshot(
            frame,
            artifact_paths[name],
            {**common_manifest, "artifact": name},
            compress=compress,
            overwrite=overwrite,
        )
        artifacts[name] = str(data_path)
        artifacts[f"{name}_manifest"] = str(manifest_path)
    reference = strategy_summary.loc[
        strategy_summary["strategy"].eq(config.reference_strategy)
    ].iloc[0]
    summary: dict[str, Any] = {
        **common_manifest,
        "status": "completed_exploratory",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "code_revision": _git_revision(),
        "fold_count": len(nested.folds),
        "test_months": int(scored["decision_date"].nunique()),
        "reference_strategy": config.reference_strategy,
        "reference_net_sharpe": float(reference["sharpe_zero_rate"]),
        "reference_net_hac_p_value": float(reference["net_hac_p_value"]),
        "holm_significant_improvements": comparisons.loc[
            (comparisons["mean_net_return_delta"] > 0)
            & (comparisons["holm_p_value"] < config.alpha),
            "strategy",
        ].tolist(),
        "mean_confidence_by_grid": {
            str(key): float(value)
            for key, value in confidence_history.groupby("grid")["confidence"].mean().items()
        },
        "artifacts": artifacts,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    temporary = output_dir / ".summary.json.tmp"
    temporary.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(artifact_paths["run"])
    return summary


def _all_strategy_returns(
    scored: pd.DataFrame, realized_return: str, config: FixedConfidenceConfig
) -> pd.DataFrame:
    strategies: list[pd.DataFrame] = []
    definitions: list[tuple[str, str, str | None]] = [
        ("nested_global", "score_z", None)
    ]
    working = scored.copy()
    for grid in config.grids:
        confidence = f"confidence_{grid}"
        adjusted_score = f"adjusted_score_{grid}"
        working[adjusted_score] = working["score_z"] * working[confidence]
        definitions.extend(
            [
                (f"{grid}_binary", "score_z", confidence),
                (f"{grid}_continuous", adjusted_score, confidence),
            ]
        )
    if tuple(name for name, _, _ in definitions) != config.strategies:
        raise RidgeExperimentError("E210 strategy definitions differ from the frozen order.")
    for strategy, score_column, confidence_column in definitions:
        weights = _strategy_weights(
            working,
            score_column=score_column,
            confidence_column=confidence_column,
            tail_fraction=config.tail_fraction,
            gross_exposure=config.gross_exposure,
        )
        returns = portfolio_returns_with_costs(
            weights,
            date_column="decision_date",
            symbol_column="symbol",
            return_column=realized_return,
            cost_bps=config.cost_bps,
        )
        returns.insert(0, "strategy", strategy)
        strategies.append(returns)
    return pd.concat(strategies, ignore_index=True)


def _strategy_weights(
    frame: pd.DataFrame,
    *,
    score_column: str,
    confidence_column: str | None,
    tail_fraction: float,
    gross_exposure: float,
) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for _, current in frame.groupby("decision_date", sort=True, observed=True):
        all_weights = current.copy()
        all_weights["weight"] = 0.0
        all_weights["side"] = "not_selected"
        eligible = current
        if confidence_column is not None:
            eligible = current.loc[current[confidence_column] > 0]
        if len(eligible) >= 2:
            selected = build_equal_weight_deciles(
                eligible,
                date_column="decision_date",
                symbol_column="symbol",
                score_column=score_column,
                tail_fraction=tail_fraction,
                gross_exposure=gross_exposure,
            )[["symbol", "weight", "side"]]
            all_weights = all_weights.drop(columns=["weight", "side"]).merge(
                selected,
                on="symbol",
                how="left",
                validate="one_to_one",
            )
            all_weights["weight"] = all_weights["weight"].fillna(0.0)
            all_weights["side"] = all_weights["side"].fillna("not_selected")
        frames.append(all_weights)
    return pd.concat(frames, ignore_index=True)


def _summarize_strategies(
    portfolio: pd.DataFrame, central_return: str, config: FixedConfidenceConfig
) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows: list[dict[str, Any]] = []
    for strategy, monthly in portfolio.groupby("strategy", sort=False, observed=True):
        inference = newey_west_mean_test(
            monthly[central_return], lags=config.hac_lags, alpha=config.alpha
        )
        rows.append(
            {
                "strategy": strategy,
                **performance_summary(monthly[central_return], monthly["turnover"]),
                "net_hac_standard_error": inference["hac_standard_error"],
                "net_hac_p_value": inference["two_sided_p_value"],
                "net_hac_ci_low": inference["confidence_interval_low"],
                "net_hac_ci_high": inference["confidence_interval_high"],
            }
        )
    summary = pd.DataFrame(rows)
    reference = portfolio.loc[portfolio["strategy"].eq(config.reference_strategy)].set_index(
        "decision_date"
    )
    comparisons: list[dict[str, Any]] = []
    for strategy in config.strategies:
        if strategy == config.reference_strategy:
            continue
        candidate = portfolio.loc[portfolio["strategy"].eq(strategy)].set_index(
            "decision_date"
        )
        if not candidate.index.equals(reference.index):
            raise RidgeExperimentError("E210 strategies do not share identical test dates.")
        inference = newey_west_mean_test(
            candidate[central_return] - reference[central_return],
            lags=config.hac_lags,
            alpha=config.alpha,
        )
        comparisons.append(
            {
                "strategy": strategy,
                "mean_net_return_delta": inference["mean"],
                "hac_standard_error": inference["hac_standard_error"],
                "raw_p_value": inference["two_sided_p_value"],
                "ci_low": inference["confidence_interval_low"],
                "ci_high": inference["confidence_interval_high"],
            }
        )
    comparison_frame = pd.DataFrame(comparisons)
    comparison_frame["holm_p_value"] = holm_adjust(comparison_frame["raw_p_value"])
    return summary, comparison_frame


def _resolve_from_repository(path: Path, config_path: Path) -> Path:
    if path.is_absolute() or path.exists():
        return path
    return config_path.parent.parent / path


def _git_revision() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()
