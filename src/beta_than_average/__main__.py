"""Small command-line checks for research governance."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import pandas as pd

from beta_than_average.contracts import ContractError, ExperimentContract
from beta_than_average.data.quality import assess_price_file
from beta_than_average.data.snapshots import SnapshotExistsError
from beta_than_average.data.universe import UniverseSourceError, snapshot_ibovespa_universe
from beta_than_average.data.yfinance_source import (
    PriceDownloadConfig,
    PriceSourceError,
    download_prices,
)
from beta_than_average.experiments.e100 import run_e100_file
from beta_than_average.experiments.e110 import run_e110_file
from beta_than_average.experiments.e200 import run_e200_file
from beta_than_average.experiments.e210 import run_e210_file
from beta_than_average.experiments.e220 import run_e220_file
from beta_than_average.experiments.e410 import run_e410_file
from beta_than_average.experiments.e500 import run_e500_file
from beta_than_average.experiments.e520 import run_e520_file
from beta_than_average.features.monthly import (
    build_monthly_panel_file,
    load_monthly_feature_config,
)
from beta_than_average.visualization.report import generate_report_figures


def main() -> int:
    parser = argparse.ArgumentParser(prog="beta-than-average")
    subparsers = parser.add_subparsers(dest="command", required=True)
    contract_parser = subparsers.add_parser("check-contract")
    contract_parser.add_argument("path", type=Path)

    universe_parser = subparsers.add_parser("snapshot-ibovespa")
    universe_parser.add_argument("--output", type=Path, required=True)
    universe_parser.add_argument("--as-of", type=date.fromisoformat)
    universe_parser.add_argument("--overwrite", action="store_true")

    prices_parser = subparsers.add_parser("download-prices")
    prices_parser.add_argument("--universe", type=Path, required=True)
    prices_parser.add_argument("--output", type=Path, required=True)
    prices_parser.add_argument("--start", type=date.fromisoformat, required=True)
    prices_parser.add_argument("--end", type=date.fromisoformat, required=True)
    prices_parser.add_argument("--batch-size", type=int, default=50)
    prices_parser.add_argument("--limit", type=int)
    prices_parser.add_argument("--overwrite", action="store_true")

    quality_parser = subparsers.add_parser("check-prices")
    quality_parser.add_argument("--input", type=Path, required=True)
    quality_parser.add_argument("--output", type=Path, required=True)
    quality_parser.add_argument("--minimum-sessions", type=int, default=252)
    quality_parser.add_argument("--overwrite", action="store_true")

    panel_parser = subparsers.add_parser("build-monthly-panel")
    panel_parser.add_argument("--prices", type=Path, required=True)
    panel_parser.add_argument("--benchmark", type=Path, required=True)
    panel_parser.add_argument("--universe", type=Path, required=True)
    panel_parser.add_argument("--config", type=Path, required=True)
    panel_parser.add_argument("--output", type=Path, required=True)
    panel_parser.add_argument("--overwrite", action="store_true")

    e100_parser = subparsers.add_parser("run-e100")
    e100_parser.add_argument("--panel", type=Path, required=True)
    e100_parser.add_argument("--config", type=Path, required=True)
    e100_parser.add_argument("--output-dir", type=Path, required=True)
    e100_parser.add_argument("--overwrite", action="store_true")

    e110_parser = subparsers.add_parser("run-e110")
    e110_parser.add_argument("--panel", type=Path, required=True)
    e110_parser.add_argument("--config", type=Path, required=True)
    e110_parser.add_argument("--output-dir", type=Path, required=True)
    e110_parser.add_argument("--overwrite", action="store_true")

    e200_parser = subparsers.add_parser("run-e200")
    e200_parser.add_argument("--panel", type=Path, required=True)
    e200_parser.add_argument("--predictions", type=Path, required=True)
    e200_parser.add_argument("--config", type=Path, required=True)
    e200_parser.add_argument("--output-dir", type=Path, required=True)
    e200_parser.add_argument("--overwrite", action="store_true")

    e210_parser = subparsers.add_parser("run-e210")
    e210_parser.add_argument("--panel", type=Path, required=True)
    e210_parser.add_argument("--config", type=Path, required=True)
    e210_parser.add_argument("--output-dir", type=Path, required=True)
    e210_parser.add_argument("--overwrite", action="store_true")

    e220_parser = subparsers.add_parser("run-e220")
    e220_parser.add_argument("--panel", type=Path, required=True)
    e220_parser.add_argument("--config", type=Path, required=True)
    e220_parser.add_argument("--output-dir", type=Path, required=True)
    e220_parser.add_argument("--overwrite", action="store_true")

    e410_parser = subparsers.add_parser("run-e410")
    e410_parser.add_argument("--panel", type=Path, required=True)
    e410_parser.add_argument("--scores", type=Path, required=True)
    e410_parser.add_argument("--config", type=Path, required=True)
    e410_parser.add_argument("--output-dir", type=Path, required=True)
    e410_parser.add_argument("--overwrite", action="store_true")

    e500_parser = subparsers.add_parser("run-e500")
    e500_parser.add_argument("--config", type=Path, required=True)
    e500_parser.add_argument("--output-dir", type=Path, required=True)
    e500_parser.add_argument("--overwrite", action="store_true")

    e520_parser = subparsers.add_parser("run-e520")
    e520_parser.add_argument("--config", type=Path, required=True)
    e520_parser.add_argument("--output-dir", type=Path, required=True)
    e520_parser.add_argument("--overwrite", action="store_true")

    figures_parser = subparsers.add_parser("build-report-figures")
    figures_parser.add_argument("--output-dir", type=Path, required=True)
    figures_parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    if args.command == "check-contract":
        return _check_contract(args.path)
    if args.command == "snapshot-ibovespa":
        return _snapshot_ibovespa(args.output, args.as_of, args.overwrite)
    if args.command == "download-prices":
        return _download_prices(
            args.universe,
            args.output,
            args.start,
            args.end,
            args.batch_size,
            args.limit,
            args.overwrite,
        )
    if args.command == "check-prices":
        return _check_prices(args.input, args.output, args.minimum_sessions, args.overwrite)
    if args.command == "build-monthly-panel":
        return _build_monthly_panel(
            args.prices,
            args.benchmark,
            args.universe,
            args.config,
            args.output,
            args.overwrite,
        )
    if args.command == "run-e100":
        return _run_e100(args.panel, args.config, args.output_dir, args.overwrite)
    if args.command == "run-e110":
        return _run_e110(args.panel, args.config, args.output_dir, args.overwrite)
    if args.command == "run-e200":
        return _run_e200(args.panel, args.predictions, args.config, args.output_dir, args.overwrite)
    if args.command == "run-e210":
        return _run_e210(args.panel, args.config, args.output_dir, args.overwrite)
    if args.command == "run-e220":
        return _run_e220(args.panel, args.config, args.output_dir, args.overwrite)
    if args.command == "run-e410":
        return _run_e410(args.panel, args.scores, args.config, args.output_dir, args.overwrite)
    if args.command == "run-e500":
        return _run_e500(args.config, args.output_dir, args.overwrite)
    if args.command == "run-e520":
        return _run_e520(args.config, args.output_dir, args.overwrite)
    if args.command == "build-report-figures":
        return _build_report_figures(args.output_dir, args.overwrite)
    return 1


def _check_contract(path: Path) -> int:
    try:
        contract = ExperimentContract.load(path)
    except (ContractError, OSError) as error:
        print(f"invalid: {error}")
        return 2

    unresolved = contract.unresolved_paths()
    print(f"id: {contract.experiment_id}")
    print(f"status: {contract.status}")
    if unresolved:
        print("unresolved:")
        for field in unresolved:
            print(f"- {field}")
    else:
        print("unresolved: none")
    return 0


def _snapshot_ibovespa(output: Path, as_of: date | None, overwrite: bool) -> int:
    try:
        snapshot_path, manifest_path = snapshot_ibovespa_universe(
            output, as_of=as_of, overwrite=overwrite
        )
    except (OSError, SnapshotExistsError, UniverseSourceError, ValueError) as error:
        print(f"snapshot failed: {error}")
        return 2
    print(f"snapshot: {snapshot_path}")
    print(f"manifest: {manifest_path}")
    return 0


def _download_prices(
    universe: Path,
    output: Path,
    start: date,
    end: date,
    batch_size: int,
    limit: int | None,
    overwrite: bool,
) -> int:
    try:
        symbols = pd.read_csv(universe, usecols=["symbol"])["symbol"].dropna().astype(str).tolist()
        if limit is not None:
            if limit <= 0:
                raise ValueError("limit must be positive.")
            symbols = symbols[:limit]
        config = PriceDownloadConfig(start=start, end=end, batch_size=batch_size)
        snapshot_path, manifest_path = download_prices(symbols, output, config, overwrite=overwrite)
    except (OSError, SnapshotExistsError, PriceSourceError, ValueError) as error:
        print(f"download failed: {error}")
        return 2
    print(f"snapshot: {snapshot_path}")
    print(f"manifest: {manifest_path}")
    return 0


def _check_prices(
    input_path: Path, output_path: Path, minimum_sessions: int, overwrite: bool
) -> int:
    try:
        report = assess_price_file(
            input_path,
            output_path,
            minimum_sessions=minimum_sessions,
            overwrite=overwrite,
        )
    except (OSError, SnapshotExistsError, ValueError) as error:
        print(f"quality check failed: {error}")
        return 2
    print(f"status: {report['status']}")
    print(f"rows: {report['row_count']}")
    print(f"symbols: {report['symbol_count']}")
    print(f"eligible symbols: {report['eligible_symbol_count']}")
    print(f"report: {output_path}")
    return 1 if report["status"] == "fail" else 0


def _build_monthly_panel(
    prices: Path,
    benchmark: Path,
    universe: Path,
    config_path: Path,
    output: Path,
    overwrite: bool,
) -> int:
    try:
        config = load_monthly_feature_config(config_path)
        snapshot_path, manifest_path, manifest = build_monthly_panel_file(
            prices,
            benchmark,
            universe,
            output,
            config=config,
            config_source_path=config_path,
            overwrite=overwrite,
        )
    except (OSError, SnapshotExistsError, ValueError) as error:
        print(f"panel build failed: {error}")
        return 2
    print(f"snapshot: {snapshot_path}")
    print(f"manifest: {manifest_path}")
    print(f"rows: {manifest['row_count']}")
    print(f"usable rows: {manifest['usable_row_count']}")
    return 0


def _run_e100(panel: Path, config: Path, output_dir: Path, overwrite: bool) -> int:
    try:
        summary = run_e100_file(panel, config, output_dir, overwrite=overwrite)
    except (OSError, SnapshotExistsError, ValueError) as error:
        print(f"E100 failed: {error}")
        return 2
    print(f"status: {summary['status']}")
    print(f"folds: {summary['fold_count']}")
    print(f"test months: {summary['test_ic']['months']}")
    print(f"mean test IC: {summary['test_ic']['mean_ic']:.6f}")
    print(f"summary: {output_dir / 'summary.json'}")
    return 0


def _run_e110(panel: Path, config: Path, output_dir: Path, overwrite: bool) -> int:
    try:
        summary = run_e110_file(panel, config, output_dir, overwrite=overwrite)
    except (OSError, SnapshotExistsError, ValueError) as error:
        print(f"E110 failed: {error}")
        return 2
    print(f"status: {summary['status']}")
    print(f"variants: {summary['variant_count']}")
    print(f"reference mean IC: {summary['reference_mean_ic']:.6f}")
    print(f"reference HAC p-value: {summary['reference_ic_hac_p_value']:.6f}")
    print(f"summary: {output_dir / 'summary.json'}")
    return 0


def _run_e200(
    panel: Path,
    predictions: Path,
    config: Path,
    output_dir: Path,
    overwrite: bool,
) -> int:
    try:
        summary = run_e200_file(panel, predictions, config, output_dir, overwrite=overwrite)
    except (OSError, SnapshotExistsError, ValueError) as error:
        print(f"E200 failed: {error}")
        return 2
    print(f"status: {summary['status']}")
    print(f"regions: {summary['region_count']}")
    print(f"significant positive regions: {len(summary['holm_significant_positive_regions'])}")
    print(f"summary: {output_dir / 'summary.json'}")
    return 0


def _run_e210(panel: Path, config: Path, output_dir: Path, overwrite: bool) -> int:
    try:
        summary = run_e210_file(panel, config, output_dir, overwrite=overwrite)
    except (OSError, SnapshotExistsError, ValueError) as error:
        print(f"E210 failed: {error}")
        return 2
    print(f"status: {summary['status']}")
    print(f"test months: {summary['test_months']}")
    print(f"reference net Sharpe: {summary['reference_net_sharpe']:.6f}")
    print(f"significant improvements: {len(summary['holm_significant_improvements'])}")
    print(f"summary: {output_dir / 'summary.json'}")
    return 0


def _run_e220(panel: Path, config: Path, output_dir: Path, overwrite: bool) -> int:
    try:
        summary = run_e220_file(panel, config, output_dir, overwrite=overwrite)
    except (OSError, SnapshotExistsError, ValueError) as error:
        print(f"E220 failed: {error}")
        return 2
    print(f"status: {summary['status']}")
    print(f"test months: {summary['test_months']}")
    print(f"leaves: {summary['leaf_count']}")
    print(f"primary mean IC: {summary['primary_mean_ic']:.6f}")
    print(f"primary net Sharpe: {summary['primary_net_sharpe']:.6f}")
    print(f"summary: {output_dir / 'summary.json'}")
    return 0


def _run_e410(
    panel: Path,
    scores: Path,
    config: Path,
    output_dir: Path,
    overwrite: bool,
) -> int:
    try:
        summary = run_e410_file(panel, scores, config, output_dir, overwrite=overwrite)
    except (OSError, SnapshotExistsError, ValueError) as error:
        print(f"E410 failed: {error}")
        return 2
    print(f"status: {summary['status']}")
    print(f"feasible months: {summary['feasible_months']}")
    print(f"controlled net Sharpe: {summary['controlled_net_sharpe']:.6f}")
    print(f"paired HAC p-value: {summary['paired_hac_p_value']:.6f}")
    print(f"summary: {output_dir / 'summary.json'}")
    return 0


def _run_e500(config: Path, output_dir: Path, overwrite: bool) -> int:
    try:
        summary = run_e500_file(config, output_dir, overwrite=overwrite)
    except (OSError, SnapshotExistsError, ValueError) as error:
        print(f"E500 failed: {error}")
        return 2
    print(f"status: {summary['status']}")
    print(f"months: {summary['months']}")
    print(f"permutation p-value: {summary['permutation']['one_sided_p_value']:.6f}")
    print(
        "deflated Sharpe probability: "
        f"{summary['deflated_sharpe']['deflated_sharpe_probability']:.6f}"
    )
    print(f"summary: {output_dir / 'summary.json'}")
    return 0


def _run_e520(config: Path, output_dir: Path, overwrite: bool) -> int:
    try:
        summary = run_e520_file(config, output_dir, overwrite=overwrite)
    except (OSError, SnapshotExistsError, ValueError) as error:
        print(f"E520 failed: {error}")
        return 2
    print(f"status: {summary['status']}")
    print(f"months: {summary['months']}")
    print(f"permutation p-value: {summary['permutation']['one_sided_p_value']:.6f}")
    print(
        "deflated Sharpe probability: "
        f"{summary['deflated_sharpe']['deflated_sharpe_probability']:.6f}"
    )
    print(f"summary: {output_dir / 'summary.json'}")
    return 0


def _build_report_figures(output_dir: Path, overwrite: bool) -> int:
    try:
        result = generate_report_figures(output_dir, overwrite=overwrite)
    except (OSError, ValueError) as error:
        print(f"report figures failed: {error}")
        return 2
    print(f"figures: {len(result['outputs'])}")
    print(f"manifest: {result['manifest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
