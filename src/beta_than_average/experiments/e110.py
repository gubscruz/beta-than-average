"""Frozen Ridge feature ablations and individual-signal comparisons."""

from __future__ import annotations

import json
import subprocess
import tomllib
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from beta_than_average.data.snapshots import SnapshotExistsError, sha256_file, write_csv_snapshot
from beta_than_average.models.ridge_walk_forward import (
    RidgeExperimentError,
    load_ridge_experiment_config,
    run_ridge_walk_forward,
)
from beta_than_average.portfolio.equal_weight import (
    build_equal_weight_deciles,
    cost_column_name,
    portfolio_returns_with_costs,
)
from beta_than_average.validation.inference import holm_adjust, newey_west_mean_test
from beta_than_average.validation.metrics import ic_summary, performance_summary


@dataclass(frozen=True)
class AblationConfig:
    experiment_id: str
    status: str
    base_config: Path
    reference_variant: str
    retain_reference_model: bool
    variants: dict[str, tuple[str, ...]]
    hac_lags: int
    alpha: float
    adjustment: str


def load_ablation_config(path: Path) -> AblationConfig:
    with path.open("rb") as file:
        data = tomllib.load(file)
    required = {"experiment", "input", "variants", "statistics", "governance"}
    missing = sorted(required.difference(data))
    if missing:
        raise RidgeExperimentError(f"Missing E110 sections: {', '.join(missing)}.")
    variants = {name: tuple(section["features"]) for name, section in data["variants"].items()}
    experiment = data["experiment"]
    input_config = data["input"]
    statistics = data["statistics"]
    reference = str(input_config["reference_variant"])
    if reference not in variants:
        raise RidgeExperimentError("E110 reference variant is not defined.")
    if any(not features for features in variants.values()):
        raise RidgeExperimentError("Every E110 variant must contain at least one feature.")
    if str(statistics["multiple_testing_adjustment"]) != "holm":
        raise RidgeExperimentError("E110 supports only the frozen Holm adjustment.")
    return AblationConfig(
        experiment_id=str(experiment["id"]),
        status=str(experiment["status"]),
        base_config=Path(input_config["base_config"]),
        reference_variant=reference,
        retain_reference_model=bool(input_config["retain_reference_model"]),
        variants=variants,
        hac_lags=int(statistics["hac_lags"]),
        alpha=float(statistics["two_sided_alpha"]),
        adjustment=str(statistics["multiple_testing_adjustment"]),
    )


def run_e110_file(
    panel_path: Path,
    config_path: Path,
    output_dir: Path,
    *,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Run every frozen ablation on the exact E100 temporal and portfolio protocol."""

    config = load_ablation_config(config_path)
    if config.experiment_id != "E110_ridge_ablation" or config.status != "frozen":
        raise RidgeExperimentError("E110 must have its expected id and be frozen before execution.")
    if not config.retain_reference_model:
        raise RidgeExperimentError("E110 cannot use test results to replace the reference model.")
    base_config_path = _resolve_from_repository(config.base_config, config_path)
    base = load_ridge_experiment_config(base_config_path)
    if base.status != "frozen":
        raise RidgeExperimentError("The E100 base configuration must be frozen.")
    allowed_features = set(base.features)
    unknown = sorted(
        {
            feature
            for features in config.variants.values()
            for feature in features
            if feature not in allowed_features
        }
    )
    if unknown:
        raise RidgeExperimentError(f"E110 introduces unknown features: {', '.join(unknown)}.")

    artifact_paths = {
        "monthly": output_dir / "monthly_metrics.csv",
        "variants": output_dir / "variant_summary.csv",
        "comparisons": output_dir / "paired_comparisons.csv",
        "folds": output_dir / "folds.csv",
        "summary": output_dir / "summary.json",
    }
    existing = [path for path in artifact_paths.values() if path.exists()]
    if existing and not overwrite:
        raise SnapshotExistsError(f"Experiment artifacts exist: {', '.join(map(str, existing))}.")

    panel = pd.read_csv(panel_path, low_memory=False)
    monthly_frames: list[pd.DataFrame] = []
    fold_frames: list[pd.DataFrame] = []
    summary_rows: list[dict[str, Any]] = []
    central_return_column = cost_column_name(base.central_cost_bps)
    for variant, features in config.variants.items():
        result = run_ridge_walk_forward(panel, replace(base, features=features))
        weighted = build_equal_weight_deciles(
            result.predictions,
            date_column="decision_date",
            symbol_column="symbol",
            score_column="score_z",
            tail_fraction=base.tail_fraction,
            gross_exposure=base.gross_exposure,
        )
        selected = weighted.loc[weighted["weight"].ne(0)].copy()
        if selected[base.realized_return].isna().any():
            raise RidgeExperimentError(
                "A selected ablation asset has no future return; define a delisting rule."
            )
        portfolio = portfolio_returns_with_costs(
            selected,
            date_column="decision_date",
            symbol_column="symbol",
            return_column=base.realized_return,
            cost_bps=base.cost_bps,
        )
        monthly = result.test_ic.merge(portfolio, on="decision_date", validate="one_to_one")
        monthly.insert(0, "variant", variant)
        monthly_frames.append(monthly)
        folds = result.folds.copy()
        folds.insert(0, "variant", variant)
        fold_frames.append(folds)
        ic_hac = newey_west_mean_test(monthly["ic"], lags=config.hac_lags, alpha=config.alpha)
        return_hac = newey_west_mean_test(
            monthly[central_return_column], lags=config.hac_lags, alpha=config.alpha
        )
        summary_rows.append(
            {
                "variant": variant,
                "features": ",".join(features),
                "feature_count": len(features),
                **{f"ic_{key}": value for key, value in ic_summary(monthly["ic"]).items()},
                "ic_hac_p_value": ic_hac["two_sided_p_value"],
                "ic_hac_ci_low": ic_hac["confidence_interval_low"],
                "ic_hac_ci_high": ic_hac["confidence_interval_high"],
                **{
                    f"net_{key}": value
                    for key, value in performance_summary(
                        monthly[central_return_column], monthly["turnover"]
                    ).items()
                },
                "net_hac_p_value": return_hac["two_sided_p_value"],
                "net_hac_ci_low": return_hac["confidence_interval_low"],
                "net_hac_ci_high": return_hac["confidence_interval_high"],
            }
        )

    monthly_metrics = pd.concat(monthly_frames, ignore_index=True)
    fold_metrics = pd.concat(fold_frames, ignore_index=True)
    variant_summary = pd.DataFrame(summary_rows)
    comparisons = _paired_comparisons(monthly_metrics, config, central_return_column)

    common_manifest = {
        "experiment_id": config.experiment_id,
        "configuration_sha256": sha256_file(config_path),
        "base_configuration_sha256": sha256_file(base_config_path),
        "input_panel_file_sha256": sha256_file(panel_path),
    }
    artifact_manifest_paths: dict[str, str] = {}
    for name, frame in (
        ("monthly", monthly_metrics),
        ("variants", variant_summary),
        ("comparisons", comparisons),
        ("folds", fold_metrics),
    ):
        data_path, manifest_path = write_csv_snapshot(
            frame,
            artifact_paths[name],
            {**common_manifest, "artifact": name},
            compress=False,
            overwrite=overwrite,
        )
        artifact_manifest_paths[name] = str(manifest_path)
        artifact_manifest_paths[f"{name}_data"] = str(data_path)

    reference = variant_summary.loc[variant_summary["variant"].eq(config.reference_variant)].iloc[0]
    summary: dict[str, Any] = {
        **common_manifest,
        "status": "completed_exploratory",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "code_revision": _git_revision(),
        "reference_variant": config.reference_variant,
        "reference_retained": True,
        "variant_count": len(config.variants),
        "test_months_per_variant": int(reference["ic_months"]),
        "reference_mean_ic": float(reference["ic_mean_ic"]),
        "reference_ic_hac_p_value": float(reference["ic_hac_p_value"]),
        "reference_net_sharpe": float(reference["net_sharpe_zero_rate"]),
        "reference_net_hac_p_value": float(reference["net_hac_p_value"]),
        "holm_significant_ic_deltas": comparisons.loc[
            comparisons["ic_holm_p_value"] < config.alpha, "variant"
        ].tolist(),
        "holm_significant_net_deltas": comparisons.loc[
            comparisons["net_holm_p_value"] < config.alpha, "variant"
        ].tolist(),
        "artifacts": artifact_manifest_paths,
        "interpretation_rule": (
            "Variants explain the retained E100 baseline; test results do not select a replacement."
        ),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    temporary = output_dir / ".summary.json.tmp"
    temporary.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(artifact_paths["summary"])
    return summary


def _paired_comparisons(
    monthly: pd.DataFrame,
    config: AblationConfig,
    net_return_column: str,
) -> pd.DataFrame:
    reference = monthly.loc[monthly["variant"].eq(config.reference_variant)].set_index(
        "decision_date"
    )
    rows: list[dict[str, Any]] = []
    for variant in config.variants:
        if variant == config.reference_variant:
            continue
        candidate = monthly.loc[monthly["variant"].eq(variant)].set_index("decision_date")
        if not candidate.index.equals(reference.index):
            raise RidgeExperimentError("E110 variants do not share identical test dates.")
        ic_test = newey_west_mean_test(
            candidate["ic"] - reference["ic"],
            lags=config.hac_lags,
            alpha=config.alpha,
        )
        net_test = newey_west_mean_test(
            candidate[net_return_column] - reference[net_return_column],
            lags=config.hac_lags,
            alpha=config.alpha,
        )
        rows.append(
            {
                "variant": variant,
                "mean_ic_delta_vs_full": ic_test["mean"],
                "ic_delta_hac_standard_error": ic_test["hac_standard_error"],
                "ic_delta_p_value": ic_test["two_sided_p_value"],
                "mean_net_return_delta_vs_full": net_test["mean"],
                "net_delta_hac_standard_error": net_test["hac_standard_error"],
                "net_delta_p_value": net_test["two_sided_p_value"],
            }
        )
    comparisons = pd.DataFrame(rows)
    comparisons["ic_holm_p_value"] = holm_adjust(comparisons["ic_delta_p_value"])
    comparisons["net_holm_p_value"] = holm_adjust(comparisons["net_delta_p_value"])
    return comparisons


def _resolve_from_repository(path: Path, config_path: Path) -> Path:
    if path.is_absolute() or path.exists():
        return path
    repository_candidate = config_path.parent.parent / path
    return repository_candidate


def _git_revision() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()
