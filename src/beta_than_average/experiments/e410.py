"""E410 transparent risk controls on the retained global Ridge signal."""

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
from beta_than_average.models.ridge_walk_forward import RidgeExperimentError
from beta_than_average.portfolio.equal_weight import (
    build_equal_weight_deciles,
    cost_column_name,
    portfolio_returns_with_costs,
)
from beta_than_average.portfolio.risk_controlled import build_sector_beta_neutral_weights
from beta_than_average.validation.inference import newey_west_mean_test
from beta_than_average.validation.metrics import performance_summary


@dataclass(frozen=True)
class RiskControlledConfig:
    experiment_id: str
    status: str
    reference_strategy: str
    score_column: str
    realized_return: str
    beta_column: str
    volatility_column: str
    sector_column: str
    tail_fraction: float
    minimum_names_per_side: int
    gross_exposure: float
    maximum_absolute_weight: float
    equality_tolerance: float
    cost_bps: tuple[float, ...]
    central_cost_bps: float
    hac_lags: int
    alpha: float


def load_risk_controlled_config(path: Path) -> RiskControlledConfig:
    with path.open("rb") as file:
        data = tomllib.load(file)
    required = {
        "experiment",
        "input",
        "selection",
        "constraints",
        "target",
        "costs",
        "statistics",
        "governance",
    }
    missing = sorted(required.difference(data))
    if missing:
        raise RidgeExperimentError(f"Missing E410 sections: {', '.join(missing)}.")
    experiment = data["experiment"]
    input_config = data["input"]
    selection = data["selection"]
    constraints = data["constraints"]
    target = data["target"]
    costs = data["costs"]
    statistics = data["statistics"]
    if constraints["failure_policy"] != (
        "record infeasibility and hold cash; never relax silently"
    ):
        raise RidgeExperimentError("E410 requires the frozen infeasibility policy.")
    if target["weighting"] != "inverse_volatility_with_equal_gross_per_sector":
        raise RidgeExperimentError("E410 requires the frozen inverse-volatility target.")
    return RiskControlledConfig(
        experiment_id=str(experiment["id"]),
        status=str(experiment["status"]),
        reference_strategy=str(input_config["reference_strategy"]),
        score_column=str(input_config["score_column"]),
        realized_return=str(input_config["realized_return"]),
        beta_column=str(input_config["beta_column"]),
        volatility_column=str(input_config["volatility_column"]),
        sector_column=str(input_config["sector_column"]),
        tail_fraction=float(selection["within_sector_tail_fraction"]),
        minimum_names_per_side=int(selection["minimum_names_per_side_per_sector"]),
        gross_exposure=float(constraints["gross_exposure"]),
        maximum_absolute_weight=float(constraints["maximum_absolute_single_name_weight"]),
        equality_tolerance=float(constraints["solver_equality_tolerance"]),
        cost_bps=tuple(float(value) for value in costs["cost_bps"]),
        central_cost_bps=float(costs["central_cost_bps"]),
        hac_lags=int(statistics["hac_lags"]),
        alpha=float(statistics["two_sided_alpha"]),
    )


def run_e410_file(
    panel_path: Path,
    scores_path: Path,
    config_path: Path,
    output_dir: Path,
    *,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Compare equal weights with exact sector, beta and single-name controls."""

    config = load_risk_controlled_config(config_path)
    if config.experiment_id != "E410_risk_controlled_global" or config.status != "frozen":
        raise RidgeExperimentError("E410 must have its expected id and be frozen.")
    artifact_paths = {
        "weights": output_dir / "weights.csv.gz",
        "diagnostics": output_dir / "constraint_diagnostics.csv",
        "portfolio": output_dir / "portfolio_strategies.csv",
        "strategies": output_dir / "strategy_summary.csv",
        "comparison": output_dir / "paired_comparison.csv",
        "run": output_dir / "summary.json",
    }
    existing = [path for path in artifact_paths.values() if path.exists()]
    if existing and not overwrite:
        raise SnapshotExistsError(f"Experiment artifacts exist: {', '.join(map(str, existing))}.")
    scores = pd.read_csv(scores_path, low_memory=False)
    panel = pd.read_csv(panel_path, low_memory=False)
    for frame in (scores, panel):
        frame["decision_date"] = pd.to_datetime(frame["decision_date"], utc=True)
    beta = panel[["symbol", "decision_date", config.beta_column]].copy()
    scores = scores.merge(beta, on=["symbol", "decision_date"], how="left", validate="one_to_one")
    if scores[config.beta_column].isna().any():
        raise RidgeExperimentError("E410 could not match beta for every score.")

    reference_weights = build_equal_weight_deciles(
        scores,
        date_column="decision_date",
        symbol_column="symbol",
        score_column=config.score_column,
        tail_fraction=config.tail_fraction,
        gross_exposure=config.gross_exposure,
    )
    reference_weights["strategy"] = config.reference_strategy
    controlled_frames: list[pd.DataFrame] = []
    diagnostic_rows: list[dict[str, Any]] = []
    for decision_date, cross_section in scores.groupby(
        "decision_date", sort=True, observed=True
    ):
        result = build_sector_beta_neutral_weights(
            cross_section,
            score_column=config.score_column,
            beta_column=config.beta_column,
            volatility_column=config.volatility_column,
            sector_column=config.sector_column,
            symbol_column="symbol",
            tail_fraction=config.tail_fraction,
            minimum_names_per_side=config.minimum_names_per_side,
            gross_exposure=config.gross_exposure,
            maximum_absolute_weight=config.maximum_absolute_weight,
            equality_tolerance=config.equality_tolerance,
        )
        weights = result.weights.copy()
        weights["strategy"] = "sector_beta_neutral_inverse_volatility"
        controlled_frames.append(weights)
        diagnostic_rows.append({"decision_date": decision_date, **result.diagnostics})
    controlled_weights = pd.concat(controlled_frames, ignore_index=True)
    all_weights = pd.concat([reference_weights, controlled_weights], ignore_index=True)
    diagnostics = pd.DataFrame(diagnostic_rows)

    portfolio_frames: list[pd.DataFrame] = []
    for strategy, weights in all_weights.groupby("strategy", sort=False, observed=True):
        returns = portfolio_returns_with_costs(
            weights,
            date_column="decision_date",
            symbol_column="symbol",
            return_column=config.realized_return,
            cost_bps=config.cost_bps,
        )
        returns.insert(0, "strategy", strategy)
        portfolio_frames.append(returns)
    portfolio = pd.concat(portfolio_frames, ignore_index=True)
    central_return = cost_column_name(config.central_cost_bps)
    strategy_summary = _strategy_summary(portfolio, central_return, config)
    comparison = _paired_comparison(portfolio, central_return, config)

    common_manifest = {
        "experiment_id": config.experiment_id,
        "configuration_sha256": sha256_file(config_path),
        "input_panel_file_sha256": sha256_file(panel_path),
        "input_scores_file_sha256": sha256_file(scores_path),
    }
    artifacts: dict[str, str] = {}
    for name, frame, compress in (
        ("weights", all_weights, True),
        ("diagnostics", diagnostics, False),
        ("portfolio", portfolio, False),
        ("strategies", strategy_summary, False),
        ("comparison", comparison, False),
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
    controlled = strategy_summary.loc[
        strategy_summary["strategy"].eq("sector_beta_neutral_inverse_volatility")
    ].iloc[0]
    summary: dict[str, Any] = {
        **common_manifest,
        "status": "completed_exploratory",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "code_revision": _git_revision(),
        "test_months": int(scores["decision_date"].nunique()),
        "feasible_months": int(diagnostics["feasible"].sum()),
        "infeasible_months": int((~diagnostics["feasible"]).sum()),
        "controlled_net_sharpe": float(controlled["sharpe_zero_rate"]),
        "mean_net_return_delta": float(comparison.loc[0, "mean_net_return_delta"]),
        "paired_hac_p_value": float(comparison.loc[0, "p_value"]),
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


def _strategy_summary(
    portfolio: pd.DataFrame, central_return: str, config: RiskControlledConfig
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for strategy, monthly in portfolio.groupby("strategy", sort=False, observed=True):
        inference = newey_west_mean_test(
            monthly[central_return], lags=config.hac_lags, alpha=config.alpha
        )
        rows.append(
            {
                "strategy": strategy,
                **performance_summary(monthly[central_return], monthly["turnover"]),
                "net_hac_p_value": inference["two_sided_p_value"],
                "net_hac_ci_low": inference["confidence_interval_low"],
                "net_hac_ci_high": inference["confidence_interval_high"],
            }
        )
    return pd.DataFrame(rows)


def _paired_comparison(
    portfolio: pd.DataFrame, central_return: str, config: RiskControlledConfig
) -> pd.DataFrame:
    reference = portfolio.loc[portfolio["strategy"].eq(config.reference_strategy)].set_index(
        "decision_date"
    )
    controlled = portfolio.loc[
        portfolio["strategy"].eq("sector_beta_neutral_inverse_volatility")
    ].set_index("decision_date")
    if not controlled.index.equals(reference.index):
        raise RidgeExperimentError("E410 strategies do not share identical dates.")
    inference = newey_west_mean_test(
        controlled[central_return] - reference[central_return],
        lags=config.hac_lags,
        alpha=config.alpha,
    )
    return pd.DataFrame(
        [
            {
                "strategy": "sector_beta_neutral_inverse_volatility",
                "mean_net_return_delta": inference["mean"],
                "hac_standard_error": inference["hac_standard_error"],
                "p_value": inference["two_sided_p_value"],
                "ci_low": inference["confidence_interval_low"],
                "ci_high": inference["confidence_interval_high"],
            }
        ]
    )


def _git_revision() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()
