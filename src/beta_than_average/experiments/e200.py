"""E200 predefined-region heterogeneity diagnostics on untouched E100 scores."""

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
from beta_than_average.regions.fixed import assign_fixed_regions, regional_monthly_ic
from beta_than_average.validation.inference import holm_adjust, newey_west_mean_test
from beta_than_average.validation.metrics import cross_sectional_spearman, ic_summary


@dataclass(frozen=True)
class FixedRegionsConfig:
    experiment_id: str
    status: str
    score_experiment: str
    score_column: str
    target_column: str
    minimum_assets: int
    grids: dict[str, tuple[str, str]]
    hac_lags: int
    alpha: float
    adjustment: str


def load_fixed_regions_config(path: Path) -> FixedRegionsConfig:
    with path.open("rb") as file:
        data = tomllib.load(file)
    required = {"experiment", "input", "grids", "statistics", "governance"}
    missing = sorted(required.difference(data))
    if missing:
        raise RidgeExperimentError(f"Missing E200 sections: {', '.join(missing)}.")
    grids: dict[str, tuple[str, str]] = {}
    for name, section in data["grids"].items():
        if section.get("split_rule") != "cross_sectional_median_with_symbol_tie_break":
            raise RidgeExperimentError("E200 requires the frozen deterministic median rule.")
        grids[name] = (str(section["first_feature"]), str(section["second_feature"]))
    experiment = data["experiment"]
    input_config = data["input"]
    statistics = data["statistics"]
    if statistics["multiple_testing_adjustment"] != "holm":
        raise RidgeExperimentError("E200 supports only Holm multiple-testing adjustment.")
    return FixedRegionsConfig(
        experiment_id=str(experiment["id"]),
        status=str(experiment["status"]),
        score_experiment=str(input_config["score_experiment"]),
        score_column=str(input_config["score_column"]),
        target_column=str(input_config["target_column"]),
        minimum_assets=int(input_config["minimum_assets_per_region_month"]),
        grids=grids,
        hac_lags=int(statistics["hac_lags"]),
        alpha=float(statistics["two_sided_alpha"]),
        adjustment=str(statistics["multiple_testing_adjustment"]),
    )


def run_e200_file(
    panel_path: Path,
    predictions_path: Path,
    config_path: Path,
    output_dir: Path,
    *,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Measure predefined regional IC and paired deltas against global IC."""

    config = load_fixed_regions_config(config_path)
    if config.experiment_id != "E200_fixed_regions" or config.status != "frozen":
        raise RidgeExperimentError("E200 must have its expected id and be frozen before execution.")
    artifact_paths = {
        "assignments": output_dir / "region_assignments.csv.gz",
        "monthly": output_dir / "regional_monthly_ic.csv",
        "summary": output_dir / "regional_summary.csv",
        "transitions": output_dir / "region_transitions.csv",
        "run": output_dir / "summary.json",
    }
    existing = [path for path in artifact_paths.values() if path.exists()]
    if existing and not overwrite:
        raise SnapshotExistsError(f"Experiment artifacts exist: {', '.join(map(str, existing))}.")

    predictions = pd.read_csv(predictions_path, low_memory=False)
    panel = pd.read_csv(panel_path, low_memory=False)
    for frame in (predictions, panel):
        frame["decision_date"] = pd.to_datetime(frame["decision_date"], utc=True)
    feature_columns = sorted({feature for pair in config.grids.values() for feature in pair})
    panel_features = panel[["symbol", "decision_date", *feature_columns]].copy()
    if panel_features.duplicated(["symbol", "decision_date"]).any():
        raise RidgeExperimentError("Panel contains duplicate keys before E200 merge.")
    assignments = predictions.merge(
        panel_features,
        on=["symbol", "decision_date"],
        how="left",
        validate="one_to_one",
    )
    if assignments[feature_columns].isna().any().any():
        raise RidgeExperimentError("E200 could not match every test prediction to region features.")
    assignments = assign_fixed_regions(assignments, grids=config.grids)
    monthly = regional_monthly_ic(
        assignments,
        grids=config.grids,
        score_column=config.score_column,
        target_column=config.target_column,
        minimum_assets=config.minimum_assets,
    )
    global_ic = cross_sectional_spearman(
        assignments,
        date_column="decision_date",
        score_column=config.score_column,
        target_column=config.target_column,
        minimum_assets=config.minimum_assets,
    ).rename(columns={"ic": "global_ic", "asset_count": "global_asset_count"})
    regional_summary = _regional_summary(monthly, global_ic, config)
    transitions = _region_transitions(assignments, config.grids)

    common_manifest = {
        "experiment_id": config.experiment_id,
        "configuration_sha256": sha256_file(config_path),
        "input_panel_file_sha256": sha256_file(panel_path),
        "input_predictions_file_sha256": sha256_file(predictions_path),
    }
    manifests: dict[str, str] = {}
    for name, frame, compress in (
        ("assignments", assignments, True),
        ("monthly", monthly, False),
        ("summary", regional_summary, False),
        ("transitions", transitions, False),
    ):
        data_path, manifest_path = write_csv_snapshot(
            frame,
            artifact_paths[name],
            {**common_manifest, "artifact": name},
            compress=compress,
            overwrite=overwrite,
        )
        manifests[name] = str(data_path)
        manifests[f"{name}_manifest"] = str(manifest_path)

    summary: dict[str, Any] = {
        **common_manifest,
        "status": "completed_exploratory",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "code_revision": _git_revision(),
        "grid_count": len(config.grids),
        "region_count": len(regional_summary),
        "test_months": int(assignments["decision_date"].nunique()),
        "holm_significant_positive_regions": regional_summary.loc[
            (regional_summary["mean_ic"] > 0)
            & (regional_summary["mean_ic_holm_p_value"] < config.alpha),
            ["grid", "region"],
        ].to_dict("records"),
        "holm_significant_deltas_vs_global": regional_summary.loc[
            regional_summary["delta_holm_p_value"] < config.alpha,
            ["grid", "region", "mean_ic_delta_vs_global"],
        ].to_dict("records"),
        "artifacts": manifests,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    temporary = output_dir / ".summary.json.tmp"
    temporary.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(artifact_paths["run"])
    return summary


def _regional_summary(
    monthly: pd.DataFrame,
    global_ic: pd.DataFrame,
    config: FixedRegionsConfig,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for (grid, region), region_monthly in monthly.groupby(
        ["grid", "region"], sort=True, observed=True
    ):
        aligned = region_monthly.merge(global_ic, on="decision_date", validate="one_to_one")
        finite = aligned.dropna(subset=["ic", "global_ic"])
        mean_test = newey_west_mean_test(
            finite["ic"], lags=config.hac_lags, alpha=config.alpha
        )
        delta_test = newey_west_mean_test(
            finite["ic"] - finite["global_ic"],
            lags=config.hac_lags,
            alpha=config.alpha,
        )
        rows.append(
            {
                "grid": grid,
                "region": region,
                "months": len(finite),
                "mean_assets": float(finite["asset_count"].mean()),
                **{key: value for key, value in ic_summary(finite["ic"]).items()},
                "mean_ic_hac_p_value": mean_test["two_sided_p_value"],
                "mean_ic_ci_low": mean_test["confidence_interval_low"],
                "mean_ic_ci_high": mean_test["confidence_interval_high"],
                "mean_ic_delta_vs_global": delta_test["mean"],
                "delta_hac_p_value": delta_test["two_sided_p_value"],
                "delta_ci_low": delta_test["confidence_interval_low"],
                "delta_ci_high": delta_test["confidence_interval_high"],
            }
        )
    summary = pd.DataFrame(rows)
    summary["mean_ic_holm_p_value"] = holm_adjust(summary["mean_ic_hac_p_value"])
    summary["delta_holm_p_value"] = holm_adjust(summary["delta_hac_p_value"])
    return summary


def _region_transitions(
    assignments: pd.DataFrame, grids: dict[str, tuple[str, str]]
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    dates = tuple(sorted(assignments["decision_date"].unique()))
    for grid in grids:
        region_column = f"region_{grid}"
        for previous_date, current_date in zip(dates, dates[1:], strict=False):
            previous = assignments.loc[
                assignments["decision_date"].eq(previous_date), ["symbol", region_column]
            ].rename(columns={region_column: "previous_region"})
            current = assignments.loc[
                assignments["decision_date"].eq(current_date), ["symbol", region_column]
            ].rename(columns={region_column: "current_region"})
            common = previous.merge(current, on="symbol", validate="one_to_one")
            rows.append(
                {
                    "grid": grid,
                    "previous_date": previous_date,
                    "current_date": current_date,
                    "common_assets": len(common),
                    "transition_rate": float(
                        common["previous_region"].ne(common["current_region"]).mean()
                    ),
                }
            )
    return pd.DataFrame(rows)


def _git_revision() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()
