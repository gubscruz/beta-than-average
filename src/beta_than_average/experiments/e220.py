"""E220 per-leaf Ridge and causal IC/ICIR confidence experiment."""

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
from beta_than_average.models.conditional_walk_forward import ConditionalWalkForwardConfig
from beta_than_average.models.leaf_ridge_walk_forward import (
    LeafTreeConfig,
    run_leaf_ridge_walk_forward,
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
from beta_than_average.regions.leaf_confidence import (
    apply_causal_leaf_confidence,
    leaf_monthly_ic,
)
from beta_than_average.validation.inference import holm_adjust, newey_west_mean_test
from beta_than_average.validation.metrics import (
    cross_sectional_spearman,
    ic_summary,
    performance_summary,
)


@dataclass(frozen=True)
class LeafConfidenceExperimentConfig:
    experiment_id: str
    status: str
    base_model_config: Path
    reference_strategy: str
    primary_strategy: str
    split: ConditionalWalkForwardConfig
    tree: LeafTreeConfig
    expected_leaf_count: int
    leaf_features: tuple[str, ...]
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


def load_leaf_confidence_config(path: Path) -> LeafConfidenceExperimentConfig:
    with path.open("rb") as file:
        data = tomllib.load(file)
    required = {
        "experiment",
        "input",
        "walk_forward",
        "tree",
        "leaf_model",
        "confidence",
        "portfolio",
        "statistics",
        "governance",
    }
    missing = sorted(required.difference(data))
    if missing:
        raise RidgeExperimentError(f"Missing E220 sections: {', '.join(missing)}.")
    experiment = data["experiment"]
    input_config = data["input"]
    walk = data["walk_forward"]
    tree = data["tree"]
    leaf_model = data["leaf_model"]
    confidence = data["confidence"]
    portfolio = data["portfolio"]
    statistics = data["statistics"]
    if tree["split_rule"] != (
        "deterministic within-parent median rank with symbol ascending tie break"
    ):
        raise RidgeExperimentError("E220 requires the frozen balanced tree split.")
    if tree["maximum_depth"] != 2 or tree["expected_leaf_count"] != 4:
        raise RidgeExperimentError("E220 requires exactly four depth-two leaves.")
    if leaf_model["model"] != "one independent Ridge per leaf":
        raise RidgeExperimentError("E220 requires a separate Ridge in every leaf.")
    if confidence["shrinkage_target"] != 0.0:
        raise RidgeExperimentError("E220 confidence must shrink mean IC toward zero.")
    if confidence["test_history_update"] != (
        "only leaf labels with label_end_date strictly before decision_date"
    ):
        raise RidgeExperimentError("E220 requires the frozen causal confidence update.")
    if confidence["lower_bound"] != 0.0 or confidence["upper_bound"] != 1.0:
        raise RidgeExperimentError("E220 confidence must stay in [0, 1].")
    if portfolio["zero_confidence_policy"] != (
        "exclude asset; hold cash if fewer than two eligible assets"
    ):
        raise RidgeExperimentError("E220 requires the frozen zero-confidence policy.")
    if statistics["multiple_testing_adjustment"] != "holm":
        raise RidgeExperimentError("E220 requires Holm adjustment.")
    return LeafConfidenceExperimentConfig(
        experiment_id=str(experiment["id"]),
        status=str(experiment["status"]),
        base_model_config=Path(input_config["base_model_config"]),
        reference_strategy=str(input_config["reference_strategy"]),
        primary_strategy=str(input_config["primary_strategy"]),
        split=ConditionalWalkForwardConfig(
            train_periods=int(walk["training_periods"]),
            selection_periods=int(walk["alpha_selection_periods"]),
            calibration_periods=int(walk["confidence_calibration_periods"]),
            test_periods=int(walk["test_periods"]),
            step_periods=int(walk["step_periods"]),
            embargo_periods=int(walk["embargo_periods_between_roles"]),
            expanding=bool(walk["expanding"]),
        ),
        tree=LeafTreeConfig(
            root_feature=str(tree["root_feature"]),
            child_feature=str(tree["child_feature"]),
            minimum_assets_per_leaf_month=int(tree["minimum_assets_per_leaf_month"]),
        ),
        expected_leaf_count=int(tree["expected_leaf_count"]),
        leaf_features=tuple(leaf_model["features"]),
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


def run_e220_file(
    panel_path: Path,
    config_path: Path,
    output_dir: Path,
    *,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Run the frozen conditional strategy without test-driven model changes."""

    config = load_leaf_confidence_config(config_path)
    if config.experiment_id != "E220_leaf_ridge_confidence" or config.status != "frozen":
        raise RidgeExperimentError("E220 must have its expected id and be frozen.")
    base_config_path = _resolve(config.base_model_config, config_path)
    model_config = load_ridge_experiment_config(base_config_path)
    if config.leaf_features != model_config.features:
        raise RidgeExperimentError("E220 leaf features differ from the frozen global model.")
    if config.central_cost_bps not in config.cost_bps:
        raise RidgeExperimentError("E220 central cost must be one configured scenario.")
    panel = pd.read_csv(panel_path, low_memory=False)
    nested = run_leaf_ridge_walk_forward(panel, model_config, config.split, config.tree)
    scored, confidence_history = apply_causal_leaf_confidence(
        nested.calibration_predictions,
        nested.test_predictions,
        leaf_column="leaf",
        score_column="leaf_score",
        target_column=model_config.target,
        minimum_assets=config.tree.minimum_assets_per_leaf_month,
        minimum_history_periods=config.minimum_history_periods,
        prior_strength_periods=config.prior_strength_periods,
        ic_standard_deviation_floor=config.ic_standard_deviation_floor,
        confidence_icir_scale=config.confidence_icir_scale,
    )
    scored["adjusted_alpha"] = scored["leaf_score_z"] * scored["confidence"]
    portfolio = _portfolio_strategies(scored, model_config.realized_return, config)
    strategy_ic = _strategy_monthly_ic(
        scored, model_config.target, model_config.minimum_assets_per_ic
    )
    strategy_summary = _strategy_summary(portfolio, strategy_ic, config)
    comparisons = _paired_comparisons(portfolio, config)
    leaf_ic = leaf_monthly_ic(
        scored,
        leaf_column="leaf",
        score_column="leaf_score",
        target_column=model_config.target,
        minimum_assets=config.tree.minimum_assets_per_leaf_month,
    )
    leaf_summary = _leaf_summary(leaf_ic, config)
    primary_scores = scored.loc[scored["confidence"] > 0].copy()
    if primary_scores.empty:
        raise RidgeExperimentError("E220 primary strategy has no positive-confidence scores.")

    artifact_paths = {
        "scores": output_dir / "test_scores.csv.gz",
        "primary_scores": output_dir / "primary_scores.csv.gz",
        "confidence": output_dir / "confidence_history.csv",
        "portfolio": output_dir / "portfolio_strategies.csv",
        "strategy_ic": output_dir / "strategy_monthly_ic.csv",
        "strategy_summary": output_dir / "strategy_summary.csv",
        "comparisons": output_dir / "paired_comparisons.csv",
        "leaf_ic": output_dir / "leaf_monthly_ic.csv",
        "leaf_summary": output_dir / "leaf_summary.csv",
        "folds": output_dir / "folds.csv",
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
        ("primary_scores", primary_scores, True),
        ("confidence", confidence_history, False),
        ("portfolio", portfolio, False),
        ("strategy_ic", strategy_ic, False),
        ("strategy_summary", strategy_summary, False),
        ("comparisons", comparisons, False),
        ("leaf_ic", leaf_ic, False),
        ("leaf_summary", leaf_summary, False),
        ("folds", nested.folds, False),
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

    primary = strategy_summary.loc[
        strategy_summary["strategy"].eq(config.primary_strategy)
    ].iloc[0]
    summary: dict[str, Any] = {
        **common_manifest,
        "status": "completed_exploratory",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "code_revision": _git_revision(),
        "fold_count": int(nested.folds["fold"].nunique()),
        "test_months": int(scored["decision_date"].nunique()),
        "test_start": str(scored["decision_date"].min()),
        "test_end": str(scored["decision_date"].max()),
        "leaf_count": int(scored["leaf"].nunique()),
        "reference_strategy": config.reference_strategy,
        "primary_strategy": config.primary_strategy,
        "primary_mean_ic": float(primary["mean_ic"]),
        "primary_net_sharpe": float(primary["sharpe_zero_rate"]),
        "primary_net_hac_p_value": float(primary["net_hac_p_value"]),
        "holm_significant_improvements": comparisons.loc[
            (comparisons["mean_net_return_delta"] > 0)
            & (comparisons["holm_p_value"] < config.alpha),
            "strategy",
        ].tolist(),
        "mean_confidence_by_leaf": {
            str(key): float(value)
            for key, value in confidence_history.groupby("leaf")["confidence"].mean().items()
        },
        "zero_confidence_rate": float(scored["confidence"].eq(0).mean()),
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


def _portfolio_strategies(
    scored: pd.DataFrame,
    realized_return: str,
    config: LeafConfidenceExperimentConfig,
) -> pd.DataFrame:
    definitions = (
        ("nested_global", "global_score_z", None),
        ("leaf_ridge", "leaf_score_z", None),
        ("leaf_ridge_confidence", "adjusted_alpha", "confidence"),
    )
    if tuple(name for name, _, _ in definitions) != config.strategies:
        raise RidgeExperimentError("E220 strategies differ from the frozen order.")
    frames: list[pd.DataFrame] = []
    for strategy, score_column, confidence_column in definitions:
        weights = _strategy_weights(
            scored,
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
            turnover_reference_bps=config.central_cost_bps,
        )
        returns.insert(0, "strategy", strategy)
        frames.append(returns)
    return pd.concat(frames, ignore_index=True)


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
        result = current.copy()
        result["weight"] = 0.0
        result["side"] = "not_selected"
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
            result = result.drop(columns=["weight", "side"]).merge(
                selected,
                on="symbol",
                how="left",
                validate="one_to_one",
            )
            result["weight"] = result["weight"].fillna(0.0)
            result["side"] = result["side"].fillna("not_selected")
        frames.append(result)
    return pd.concat(frames, ignore_index=True)


def _strategy_monthly_ic(
    scored: pd.DataFrame, target: str, minimum_assets: int
) -> pd.DataFrame:
    definitions = (
        ("nested_global", "global_score_z", scored),
        ("leaf_ridge", "leaf_score_z", scored),
        (
            "leaf_ridge_confidence",
            "adjusted_alpha",
            scored.loc[scored["confidence"] > 0],
        ),
    )
    rows: list[pd.DataFrame] = []
    for strategy, score_column, frame in definitions:
        monthly = cross_sectional_spearman(
            frame,
            date_column="decision_date",
            score_column=score_column,
            target_column=target,
            minimum_assets=minimum_assets,
        )
        monthly.insert(0, "strategy", strategy)
        rows.append(monthly)
    return pd.concat(rows, ignore_index=True)


def _strategy_summary(
    portfolio: pd.DataFrame,
    strategy_ic: pd.DataFrame,
    config: LeafConfidenceExperimentConfig,
) -> pd.DataFrame:
    central_return = cost_column_name(config.central_cost_bps)
    rows: list[dict[str, Any]] = []
    for strategy, monthly in portfolio.groupby("strategy", sort=False, observed=True):
        inference = newey_west_mean_test(
            monthly[central_return], lags=config.hac_lags, alpha=config.alpha
        )
        ic = strategy_ic.loc[strategy_ic["strategy"].eq(strategy), "ic"].dropna()
        ic_inference = newey_west_mean_test(ic, lags=config.hac_lags, alpha=config.alpha)
        ic_statistics = ic_summary(ic)
        return_statistics = performance_summary(
            monthly[central_return], monthly["turnover"]
        )
        rows.append(
            {
                "strategy": strategy,
                "ic_months": ic_statistics.pop("months"),
                **ic_statistics,
                "ic_hac_p_value": ic_inference["two_sided_p_value"],
                "ic_ci_low": ic_inference["confidence_interval_low"],
                "ic_ci_high": ic_inference["confidence_interval_high"],
                "return_months": return_statistics.pop("months"),
                **return_statistics,
                "net_hac_p_value": inference["two_sided_p_value"],
                "net_return_ci_low": inference["confidence_interval_low"],
                "net_return_ci_high": inference["confidence_interval_high"],
            }
        )
    return pd.DataFrame(rows)


def _paired_comparisons(
    portfolio: pd.DataFrame, config: LeafConfidenceExperimentConfig
) -> pd.DataFrame:
    central_return = cost_column_name(config.central_cost_bps)
    reference = portfolio.loc[
        portfolio["strategy"].eq(config.reference_strategy),
        ["decision_date", central_return],
    ].rename(columns={central_return: "reference_return"})
    rows: list[dict[str, Any]] = []
    for strategy in config.strategies:
        if strategy == config.reference_strategy:
            continue
        candidate = portfolio.loc[
            portfolio["strategy"].eq(strategy), ["decision_date", central_return]
        ].rename(columns={central_return: "candidate_return"})
        paired = reference.merge(candidate, on="decision_date", validate="one_to_one")
        inference = newey_west_mean_test(
            paired["candidate_return"] - paired["reference_return"],
            lags=config.hac_lags,
            alpha=config.alpha,
        )
        rows.append(
            {
                "strategy": strategy,
                "reference_strategy": config.reference_strategy,
                "months": len(paired),
                "mean_net_return_delta": inference["mean"],
                "annualized_net_return_delta": inference["mean"] * 12.0,
                "hac_p_value": inference["two_sided_p_value"],
                "ci_low": inference["confidence_interval_low"],
                "ci_high": inference["confidence_interval_high"],
            }
        )
    result = pd.DataFrame(rows)
    result["holm_p_value"] = holm_adjust(result["hac_p_value"])
    return result


def _leaf_summary(
    monthly_ic: pd.DataFrame, config: LeafConfidenceExperimentConfig
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for leaf, monthly in monthly_ic.groupby("leaf", sort=True, observed=True):
        finite = monthly["ic"].dropna()
        inference = newey_west_mean_test(finite, lags=config.hac_lags, alpha=config.alpha)
        rows.append(
            {
                "leaf": leaf,
                "mean_assets": float(monthly["asset_count"].mean()),
                **ic_summary(finite),
                "hac_p_value": inference["two_sided_p_value"],
                "ci_low": inference["confidence_interval_low"],
                "ci_high": inference["confidence_interval_high"],
            }
        )
    result = pd.DataFrame(rows)
    result["holm_p_value"] = holm_adjust(result["hac_p_value"])
    return result


def _resolve(path: Path, config_path: Path) -> Path:
    if path.is_absolute() or path.exists():
        return path
    return config_path.parent.parent / path


def _git_revision() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()
