"""E500 final statistical, subgroup and implementation robustness suite."""

from __future__ import annotations

import json
import subprocess
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from beta_than_average.data.snapshots import SnapshotExistsError, sha256_file, write_csv_snapshot
from beta_than_average.models.ridge_walk_forward import RidgeExperimentError
from beta_than_average.portfolio.equal_weight import (
    build_equal_weight_deciles,
    portfolio_returns_with_costs,
    turnover_column_name,
)
from beta_than_average.validation.inference import holm_adjust, newey_west_mean_test
from beta_than_average.validation.metrics import (
    cross_sectional_spearman,
    ic_summary,
    performance_summary,
)
from beta_than_average.validation.robustness import (
    bootstrap_interval,
    circular_time_shift_score_test,
    cross_sectional_score_permutation,
    deflated_sharpe_ratio,
    moving_block_bootstrap,
)


@dataclass(frozen=True)
class FinalValidationConfig:
    experiment_id: str
    status: str
    scores_path: Path
    portfolio_path: Path
    panel_path: Path
    primary_strategy: str
    score_column: str
    score_z_column: str
    eligibility_column: str | None
    target_column: str
    realized_return: str
    central_return: str
    hac_lags: int
    alpha: float
    bootstrap_replications: int
    block_length: int
    bootstrap_seed: int
    permutation_replications: int
    permutation_seed: int
    independent_trials: int
    dsr_sensitivity_trials: tuple[int, ...]
    minimum_global_assets: int
    minimum_subgroup_assets: int
    minimum_sector_assets: int
    regime_minimum_history: int
    subperiod_years: int
    cost_bps: tuple[float, ...]
    frequencies: tuple[int, ...]
    annual_borrow_bps: tuple[float, ...]
    expected_shortfall_probability: float


def load_final_validation_config(path: Path) -> FinalValidationConfig:
    with path.open("rb") as file:
        data = tomllib.load(file)
    required = {
        "experiment",
        "inputs",
        "newey_west",
        "block_bootstrap",
        "permutation",
        "deflated_sharpe",
        "subgroups",
        "sensitivity",
        "governance",
    }
    missing = sorted(required.difference(data))
    if missing:
        raise RidgeExperimentError(f"Missing E500 sections: {', '.join(missing)}.")
    experiment = data["experiment"]
    inputs = data["inputs"]
    hac = data["newey_west"]
    bootstrap = data["block_bootstrap"]
    permutation = data["permutation"]
    dsr = data["deflated_sharpe"]
    subgroups = data["subgroups"]
    sensitivity = data["sensitivity"]
    if permutation["alternative"] != "greater":
        raise RidgeExperimentError("E500 requires the frozen one-sided permutation alternative.")
    if subgroups["liquidity_split"] != "cross_sectional_median_with_symbol_tie_break":
        raise RidgeExperimentError("E500 requires the frozen deterministic liquidity split.")
    eligibility_column = inputs.get("eligibility_column")
    if eligibility_column is not None and inputs.get("eligibility_rule") != "strictly_positive":
        raise RidgeExperimentError("Conditional validation requires positive eligibility.")
    return FinalValidationConfig(
        experiment_id=str(experiment["id"]),
        status=str(experiment["status"]),
        scores_path=Path(inputs["scores"]),
        portfolio_path=Path(inputs["portfolio"]),
        panel_path=Path(inputs["panel"]),
        primary_strategy=str(inputs["primary_strategy"]),
        score_column=str(inputs["score_column"]),
        score_z_column=str(inputs["score_z_column"]),
        eligibility_column=(
            str(eligibility_column) if eligibility_column is not None else None
        ),
        target_column=str(inputs["target_column"]),
        realized_return=str(inputs["realized_return"]),
        central_return=str(inputs["central_net_return_column"]),
        hac_lags=int(hac["lags"]),
        alpha=float(hac["two_sided_alpha"]),
        bootstrap_replications=int(bootstrap["replications"]),
        block_length=int(bootstrap["block_length_months"]),
        bootstrap_seed=int(bootstrap["seed"]),
        permutation_replications=int(permutation["replications"]),
        permutation_seed=int(permutation["seed"]),
        independent_trials=int(dsr["independent_trials_assumed"]),
        dsr_sensitivity_trials=tuple(int(value) for value in dsr["sensitivity_trial_counts"]),
        minimum_global_assets=int(subgroups["minimum_assets_per_month"]),
        minimum_subgroup_assets=int(subgroups["minimum_assets_per_subgroup_month"]),
        minimum_sector_assets=int(subgroups["minimum_assets_per_sector_month"]),
        regime_minimum_history=int(subgroups["volatility_regime_minimum_history_months"]),
        subperiod_years=int(subgroups["subperiod_years"]),
        cost_bps=tuple(float(value) for value in sensitivity["cost_bps"]),
        frequencies=tuple(int(value) for value in sensitivity["rebalance_frequencies_months"]),
        annual_borrow_bps=tuple(float(value) for value in sensitivity["annual_short_borrow_bps"]),
        expected_shortfall_probability=float(sensitivity["expected_shortfall_probability"]),
    )


def run_e500_file(
    config_path: Path, output_dir: Path, *, overwrite: bool = False
) -> dict[str, Any]:
    """Run the frozen final validation without selecting a new strategy."""

    return _run_final_validation_file(
        config_path,
        output_dir,
        expected_experiment_id="E500_final_validation",
        overwrite=overwrite,
    )


def run_e520_file(
    config_path: Path, output_dir: Path, *, overwrite: bool = False
) -> dict[str, Any]:
    """Run the frozen conditional-strategy validation."""

    return _run_final_validation_file(
        config_path,
        output_dir,
        expected_experiment_id="E520_conditional_validation",
        overwrite=overwrite,
    )


def _run_final_validation_file(
    config_path: Path,
    output_dir: Path,
    *,
    expected_experiment_id: str,
    overwrite: bool,
) -> dict[str, Any]:
    """Run one frozen validation suite without selecting a new strategy."""

    config = load_final_validation_config(config_path)
    if config.experiment_id != expected_experiment_id or config.status != "frozen":
        raise RidgeExperimentError(
            f"Validation must have id {expected_experiment_id} and be frozen."
        )
    scores_path = _resolve(config.scores_path, config_path)
    portfolio_path = _resolve(config.portfolio_path, config_path)
    panel_path = _resolve(config.panel_path, config_path)
    artifact_paths = {
        "bootstrap": output_dir / "block_bootstrap.csv.gz",
        "sector": output_dir / "sector_ic.csv",
        "liquidity": output_dir / "liquidity_ic.csv",
        "subperiod": output_dir / "subperiod_performance.csv",
        "regime": output_dir / "volatility_regime_performance.csv",
        "sensitivity": output_dir / "implementation_sensitivity.csv",
        "exposure": output_dir / "baseline_exposures.csv",
        "run": output_dir / "summary.json",
    }
    existing = [path for path in artifact_paths.values() if path.exists()]
    if existing and not overwrite:
        raise SnapshotExistsError(f"Experiment artifacts exist: {', '.join(map(str, existing))}.")

    scores = pd.read_csv(scores_path, low_memory=False)
    portfolio = pd.read_csv(portfolio_path, low_memory=False)
    panel = pd.read_csv(panel_path, low_memory=False)
    for frame in (scores, portfolio, panel):
        frame["decision_date"] = pd.to_datetime(frame["decision_date"], utc=True)
    if "strategy" in portfolio:
        primary = portfolio.loc[portfolio["strategy"].eq(config.primary_strategy)].copy()
    else:
        primary = portfolio.copy()
        primary["strategy"] = config.primary_strategy
    primary = primary.sort_values("decision_date")
    if primary.empty:
        raise RidgeExperimentError("E500 primary strategy is absent from portfolio input.")

    score_attributes = ("log_median_dollar_volume_20d", "volatility_63d")
    missing_attributes = [column for column in score_attributes if column not in scores]
    if missing_attributes:
        attributes = panel[["symbol", "decision_date", *missing_attributes]]
        scores = scores.merge(
            attributes,
            on=["symbol", "decision_date"],
            how="left",
            validate="one_to_one",
        )
    if scores[list(score_attributes)].isna().any().any():
        raise RidgeExperimentError("E500 could not match subgroup attributes for every score.")
    eligible_scores = _eligible_scores(scores, config)

    hac_ic = newey_west_mean_test(
        cross_sectional_spearman(
            eligible_scores,
            date_column="decision_date",
            score_column=config.score_column,
            target_column=config.target_column,
            minimum_assets=config.minimum_global_assets,
        )["ic"],
        lags=config.hac_lags,
        alpha=config.alpha,
    )
    hac_return = newey_west_mean_test(
        primary[config.central_return], lags=config.hac_lags, alpha=config.alpha
    )
    bootstrap = moving_block_bootstrap(
        primary[config.central_return],
        replications=config.bootstrap_replications,
        block_length=config.block_length,
        seed=config.bootstrap_seed,
    )
    permutation = cross_sectional_score_permutation(
        eligible_scores,
        date_column="decision_date",
        score_column=config.score_column,
        target_column=config.target_column,
        replications=config.permutation_replications,
        seed=config.permutation_seed,
        minimum_assets=config.minimum_global_assets,
    )
    circular_shift = _descriptive_circular_shift(eligible_scores, config)
    dsr = deflated_sharpe_ratio(
        primary[config.central_return], independent_trials=config.independent_trials
    )
    sector_ic = _sector_ic(eligible_scores, config)
    liquidity_ic = _liquidity_ic(eligible_scores, config)
    subperiod = _subperiod_performance(primary, config)
    regime = _regime_performance(primary, eligible_scores, config)
    sensitivity, target_weights = _implementation_sensitivity(scores, primary, config)
    exposures = _baseline_exposures(target_weights, panel)

    common_manifest = {
        "experiment_id": config.experiment_id,
        "configuration_sha256": sha256_file(config_path),
        "input_scores_file_sha256": sha256_file(scores_path),
        "input_portfolio_file_sha256": sha256_file(portfolio_path),
        "input_panel_file_sha256": sha256_file(panel_path),
    }
    artifacts: dict[str, str] = {}
    for name, frame, compress in (
        ("bootstrap", bootstrap, True),
        ("sector", sector_ic, False),
        ("liquidity", liquidity_ic, False),
        ("subperiod", subperiod, False),
        ("regime", regime, False),
        ("sensitivity", sensitivity, False),
        ("exposure", exposures, False),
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
    es_cutoff = primary[config.central_return].quantile(config.expected_shortfall_probability)
    summary: dict[str, Any] = {
        **common_manifest,
        "status": "completed_exploratory",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "code_revision": _git_revision(),
        "primary_strategy": config.primary_strategy,
        "months": len(primary),
        "hac_ic": hac_ic,
        "hac_net_return": hac_return,
        "block_bootstrap": {
            "replications": config.bootstrap_replications,
            "block_length_months": config.block_length,
            "annualized_return": bootstrap_interval(bootstrap, "annualized_arithmetic_return"),
            "sharpe": bootstrap_interval(bootstrap, "sharpe_zero_rate"),
            "maximum_drawdown": bootstrap_interval(bootstrap, "maximum_drawdown"),
            "probability_positive_annualized_return": float(
                (bootstrap["annualized_arithmetic_return"] > 0).mean()
            ),
        },
        "permutation": permutation,
        "circular_time_shift": circular_shift,
        "deflated_sharpe": dsr,
        "deflated_sharpe_sensitivity": {
            str(trials): deflated_sharpe_ratio(
                primary[config.central_return], independent_trials=trials
            )
            for trials in config.dsr_sensitivity_trials
        },
        "expected_shortfall": {
            "probability": config.expected_shortfall_probability,
            "monthly_cutoff": float(es_cutoff),
            "monthly_expected_shortfall": float(
                primary.loc[
                    primary[config.central_return] <= es_cutoff, config.central_return
                ].mean()
            ),
        },
        "sector_positive_after_holm": sector_ic.loc[
            (sector_ic["mean_ic"] > 0) & (sector_ic["holm_p_value"] < config.alpha),
            "sector",
        ].tolist(),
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


def _sector_ic(scores: pd.DataFrame, config: FinalValidationConfig) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for sector, group in scores.groupby("sector", sort=True, observed=True):
        monthly = cross_sectional_spearman(
            group,
            date_column="decision_date",
            score_column=config.score_column,
            target_column=config.target_column,
            minimum_assets=config.minimum_sector_assets,
        )
        finite = monthly["ic"].dropna()
        enough_observations = len(finite) >= max(3, config.hac_lags + 2)
        sector_summary = (
            ic_summary(finite)
            if len(finite)
            else {
                "months": 0,
                "mean_ic": np.nan,
                "monthly_ic_standard_deviation": np.nan,
                "annualized_icir": np.nan,
                "positive_ic_rate": np.nan,
            }
        )
        inference = (
            newey_west_mean_test(finite, lags=config.hac_lags, alpha=config.alpha)
            if enough_observations
            else {
                "two_sided_p_value": np.nan,
                "confidence_interval_low": np.nan,
                "confidence_interval_high": np.nan,
            }
        )
        rows.append(
            {
                "sector": sector,
                "mean_assets": float(monthly["asset_count"].mean()),
                "estimable": enough_observations,
                **sector_summary,
                "hac_p_value": inference["two_sided_p_value"],
                "ci_low": inference["confidence_interval_low"],
                "ci_high": inference["confidence_interval_high"],
            }
        )
    result = pd.DataFrame(rows)
    result["holm_p_value"] = np.nan
    valid = result["hac_p_value"].notna()
    result.loc[valid, "holm_p_value"] = holm_adjust(result.loc[valid, "hac_p_value"])
    return result


def _liquidity_ic(scores: pd.DataFrame, config: FinalValidationConfig) -> pd.DataFrame:
    assigned_frames: list[pd.DataFrame] = []
    for _, group in scores.groupby("decision_date", sort=True, observed=True):
        ordered = group.sort_values(
            ["log_median_dollar_volume_20d", "symbol"], kind="stable"
        ).copy()
        midpoint = len(ordered) // 2
        ordered["liquidity_group"] = "high"
        ordered.iloc[:midpoint, ordered.columns.get_loc("liquidity_group")] = "low"
        assigned_frames.append(ordered)
    assigned = pd.concat(assigned_frames, ignore_index=True)
    rows: list[dict[str, Any]] = []
    for liquidity, group in assigned.groupby("liquidity_group", sort=True, observed=True):
        monthly = cross_sectional_spearman(
            group,
            date_column="decision_date",
            score_column=config.score_column,
            target_column=config.target_column,
            minimum_assets=config.minimum_subgroup_assets,
        )
        inference = newey_west_mean_test(monthly["ic"], lags=config.hac_lags, alpha=config.alpha)
        rows.append(
            {
                "liquidity_group": liquidity,
                **ic_summary(monthly["ic"]),
                "hac_p_value": inference["two_sided_p_value"],
                "ci_low": inference["confidence_interval_low"],
                "ci_high": inference["confidence_interval_high"],
            }
        )
    return pd.DataFrame(rows)


def _subperiod_performance(primary: pd.DataFrame, config: FinalValidationConfig) -> pd.DataFrame:
    period_start = (primary["decision_date"].dt.year // config.subperiod_years) * (
        config.subperiod_years
    )
    rows: list[dict[str, Any]] = []
    for start, group in primary.groupby(period_start, sort=True):
        rows.append(
            {
                "subperiod": f"{start}-{start + config.subperiod_years - 1}",
                **performance_summary(group[config.central_return], group["turnover"]),
            }
        )
    return pd.DataFrame(rows)


def _regime_performance(
    primary: pd.DataFrame, scores: pd.DataFrame, config: FinalValidationConfig
) -> pd.DataFrame:
    volatility = scores.groupby("decision_date", observed=True)["volatility_63d"].median()
    past_median = volatility.expanding(min_periods=config.regime_minimum_history).median().shift(1)
    regime = pd.Series(
        np.where(volatility > past_median, "high", "low"), index=volatility.index
    ).where(past_median.notna())
    merged = primary.merge(regime.rename("volatility_regime"), on="decision_date")
    rows: list[dict[str, Any]] = []
    for name, group in merged.dropna(subset=["volatility_regime"]).groupby(
        "volatility_regime", sort=True, observed=True
    ):
        rows.append(
            {
                "volatility_regime": name,
                **performance_summary(group[config.central_return], group["turnover"]),
            }
        )
    return pd.DataFrame(rows)


def _implementation_sensitivity(
    scores: pd.DataFrame, primary: pd.DataFrame, config: FinalValidationConfig
) -> tuple[pd.DataFrame, pd.DataFrame]:
    eligible_scores = _eligible_scores(scores, config)
    selected_weights = build_equal_weight_deciles(
        eligible_scores,
        date_column="decision_date",
        symbol_column="symbol",
        score_column=config.score_z_column,
        tail_fraction=0.1,
        gross_exposure=1.0,
    )
    target_weights = _expand_target_weights(selected_weights, scores)
    rows: list[dict[str, Any]] = []
    for cost in config.cost_bps:
        column = f"net_return_{int(cost)}bps"
        rows.append(
            {
                "sensitivity": "cost_bps",
                "value": cost,
                **performance_summary(primary[column], primary[turnover_column_name(cost)]),
            }
        )
    for borrow in config.annual_borrow_bps:
        borrow_return = _borrow_adjusted_return(
            primary,
            return_column=config.central_return,
            annual_borrow_bps=borrow,
        )
        rows.append(
            {
                "sensitivity": "annual_short_borrow_bps",
                "value": borrow,
                **performance_summary(borrow_return, primary["turnover"]),
            }
        )
    for frequency in config.frequencies:
        weights = (
            target_weights
            if frequency == 1
            else _carry_rebalance_weights(target_weights, scores, frequency)
        )
        returns = portfolio_returns_with_costs(
            weights,
            date_column="decision_date",
            symbol_column="symbol",
            return_column=config.realized_return,
            cost_bps=(10.0,),
            rebalance_column="rebalance" if frequency != 1 else None,
        )
        rows.append(
            {
                "sensitivity": "rebalance_frequency_months",
                "value": frequency,
                **performance_summary(returns["net_return_10bps"], returns["turnover"]),
            }
        )
    return pd.DataFrame(rows), target_weights


def _borrow_adjusted_return(
    primary: pd.DataFrame, *, return_column: str, annual_borrow_bps: float
) -> pd.Series:
    short_notional = primary["gross_exposure"] / 2.0
    return primary[return_column] - short_notional * annual_borrow_bps / 10_000.0 / 12.0


def _expand_target_weights(
    selected_weights: pd.DataFrame, scores: pd.DataFrame
) -> pd.DataFrame:
    columns = ["decision_date", "symbol", "weight", "side"]
    expanded = scores.drop(columns=["weight", "side"], errors="ignore").merge(
        selected_weights[columns],
        on=["decision_date", "symbol"],
        how="left",
        validate="one_to_one",
    )
    expanded["weight"] = expanded["weight"].fillna(0.0)
    expanded["side"] = expanded["side"].fillna("not_selected")
    return expanded


def _eligible_scores(
    scores: pd.DataFrame, config: FinalValidationConfig
) -> pd.DataFrame:
    if config.eligibility_column is None:
        return scores
    if config.eligibility_column not in scores:
        raise RidgeExperimentError(
            f"Missing score eligibility column: {config.eligibility_column}."
        )
    eligible = scores.loc[scores[config.eligibility_column] > 0].copy()
    if eligible.empty:
        raise RidgeExperimentError("Score eligibility rule removed every observation.")
    return eligible


def _descriptive_circular_shift(
    scores: pd.DataFrame, config: FinalValidationConfig
) -> dict[str, Any]:
    try:
        return circular_time_shift_score_test(
            scores,
            date_column="decision_date",
            symbol_column="symbol",
            score_column=config.score_column,
            target_column=config.target_column,
        )
    except ValueError as error:
        return {"status": "not_estimable", "reason": str(error)}


def _carry_rebalance_weights(
    target_weights: pd.DataFrame, scores: pd.DataFrame, frequency: int
) -> pd.DataFrame:
    dates = tuple(sorted(scores["decision_date"].unique()))
    latest_weights: dict[str, float] = {}
    rows: list[pd.DataFrame] = []
    for index, decision_date in enumerate(dates):
        if index % frequency == 0:
            rebalance = target_weights.loc[target_weights["decision_date"].eq(decision_date)]
            latest_weights = dict(zip(rebalance["symbol"], rebalance["weight"], strict=True))
        current = scores.loc[scores["decision_date"].eq(decision_date)].copy()
        current["weight"] = current["symbol"].map(latest_weights).fillna(0.0)
        current["side"] = np.where(
            current["weight"] > 0,
            "long",
            np.where(current["weight"] < 0, "short", "not_selected"),
        )
        current["rebalance"] = index % frequency == 0
        rows.append(current)
    return pd.concat(rows, ignore_index=True)


def _baseline_exposures(weights: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    attributes = panel[["symbol", "decision_date", "beta_231d_lag21"]]
    merged = weights.merge(attributes, on=["symbol", "decision_date"], validate="one_to_one")
    rows: list[dict[str, Any]] = []
    for decision_date, group in merged.groupby("decision_date", sort=True, observed=True):
        rows.append(
            {
                "decision_date": decision_date,
                "net_exposure": float(group["weight"].sum()),
                "gross_exposure": float(group["weight"].abs().sum()),
                "beta_exposure": float((group["weight"] * group["beta_231d_lag21"]).sum()),
                "maximum_absolute_sector_exposure": float(
                    group.groupby("sector", observed=True)["weight"].sum().abs().max()
                ),
                "maximum_absolute_name_weight": float(group["weight"].abs().max()),
            }
        )
    return pd.DataFrame(rows)


def _resolve(path: Path, config_path: Path) -> Path:
    if path.is_absolute() or path.exists():
        return path
    return config_path.parent.parent / path


def _git_revision() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()
