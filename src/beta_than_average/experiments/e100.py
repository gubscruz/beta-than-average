"""End-to-end runner for the frozen E100 global Ridge baseline."""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from beta_than_average.data.snapshots import (
    SnapshotExistsError,
    sha256_file,
    write_csv_snapshot,
)
from beta_than_average.models.ridge_walk_forward import (
    RidgeExperimentError,
    load_ridge_experiment_config,
    run_ridge_walk_forward,
)
from beta_than_average.portfolio.equal_weight import (
    build_equal_weight_deciles,
    cost_column_name,
    portfolio_returns_with_costs,
    turnover_column_name,
)
from beta_than_average.validation.metrics import ic_summary, performance_summary


def run_e100_file(
    panel_path: Path,
    config_path: Path,
    output_dir: Path,
    *,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Run frozen E100 and write deterministic data products plus a run manifest."""

    config = load_ridge_experiment_config(config_path)
    if config.experiment_id != "E100_ridge_global":
        raise RidgeExperimentError("The E100 runner received a different experiment id.")
    if config.status != "frozen":
        raise RidgeExperimentError("E100 must be frozen before empirical execution.")

    summary_path = output_dir / "summary.json"
    artifact_paths = (
        output_dir / "predictions.csv.gz",
        output_dir / "folds.csv",
        output_dir / "monthly_ic.csv",
        output_dir / "portfolio.csv",
        summary_path,
    )
    existing = [path for path in artifact_paths if path.exists()]
    if existing and not overwrite:
        raise SnapshotExistsError(f"Experiment artifacts exist: {', '.join(map(str, existing))}.")

    panel = pd.read_csv(panel_path, low_memory=False)
    result = run_ridge_walk_forward(panel, config)
    weighted = build_equal_weight_deciles(
        result.predictions,
        date_column="decision_date",
        symbol_column="symbol",
        score_column="score_z",
        tail_fraction=config.tail_fraction,
        gross_exposure=config.gross_exposure,
    )
    selected = weighted.loc[weighted["weight"].ne(0)].copy()
    if selected[config.realized_return].isna().any():
        missing = selected.loc[
            selected[config.realized_return].isna(), ["symbol", "decision_date"]
        ]
        raise RidgeExperimentError(
            "A selected test asset has no future return; define a delisting rule before "
            f"portfolio evaluation: {missing.to_dict('records')}."
        )
    portfolio = portfolio_returns_with_costs(
        selected,
        date_column="decision_date",
        symbol_column="symbol",
        return_column=config.realized_return,
        cost_bps=config.cost_bps,
    )

    common_manifest = {
        "experiment_id": config.experiment_id,
        "configuration_sha256": sha256_file(config_path),
        "input_panel_file_sha256": sha256_file(panel_path),
    }
    predictions_path, predictions_manifest = write_csv_snapshot(
        result.predictions,
        artifact_paths[0],
        {**common_manifest, "artifact": "untouched_test_predictions"},
        compress=True,
        overwrite=overwrite,
    )
    folds_path, folds_manifest = write_csv_snapshot(
        result.folds,
        artifact_paths[1],
        {**common_manifest, "artifact": "walk_forward_folds"},
        compress=False,
        overwrite=overwrite,
    )
    ic_path, ic_manifest = write_csv_snapshot(
        result.test_ic,
        artifact_paths[2],
        {**common_manifest, "artifact": "monthly_test_ic"},
        compress=False,
        overwrite=overwrite,
    )
    portfolio_path, portfolio_manifest = write_csv_snapshot(
        portfolio,
        artifact_paths[3],
        {**common_manifest, "artifact": "equal_weight_long_short_returns"},
        compress=False,
        overwrite=overwrite,
    )

    central_return = cost_column_name(config.central_cost_bps)
    summary: dict[str, Any] = {
        **common_manifest,
        "status": "completed_exploratory",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "code_revision": _git_revision(),
        "fold_count": len(result.folds),
        "test_prediction_rows": len(result.predictions),
        "first_test_decision": _date_string(result.predictions["decision_date"].min()),
        "last_test_decision": _date_string(result.predictions["decision_date"].max()),
        "selected_alpha_counts": {
            str(key): int(value)
            for key, value in result.folds["selected_alpha"].value_counts().sort_index().items()
        },
        "test_ic": ic_summary(result.test_ic["ic"]),
        "gross_portfolio": performance_summary(portfolio["gross_return"], portfolio["turnover"]),
        "central_net_portfolio": {
            "cost_bps": config.central_cost_bps,
            **performance_summary(portfolio[central_return], portfolio["turnover"]),
        },
        "cost_sensitivity": {
            str(cost): performance_summary(
                portfolio[cost_column_name(cost)], portfolio[turnover_column_name(cost)]
            )
            for cost in config.cost_bps
        },
        "artifacts": {
            "predictions": str(predictions_path),
            "predictions_manifest": str(predictions_manifest),
            "folds": str(folds_path),
            "folds_manifest": str(folds_manifest),
            "monthly_ic": str(ic_path),
            "monthly_ic_manifest": str(ic_manifest),
            "portfolio": str(portfolio_path),
            "portfolio_manifest": str(portfolio_manifest),
        },
        "limitations": [
            "Current Ibovespa membership creates survivorship bias.",
            "yfinance is an exploratory source without a point-in-time service guarantee.",
            "No statistical inference or multiple-testing correction is included in E100.",
        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    temporary_summary = output_dir / ".summary.json.tmp"
    temporary_summary.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary_summary.replace(summary_path)
    return summary


def _git_revision() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _date_string(value: object) -> str:
    return pd.Timestamp(value).date().isoformat()
