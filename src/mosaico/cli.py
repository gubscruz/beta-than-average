from __future__ import annotations

import argparse
from pathlib import Path

from mosaico.config import load_config
from mosaico.experiments.runner import ExperimentRunner


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="MVP da estratégia Mosaico")
    parser.add_argument("--config", type=Path, default=Path("configs/E000_contract.yaml"))
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("build-data", help="Baixa dados e constrói o painel point-in-time")
    benchmark = subparsers.add_parser(
        "run-benchmark", help="Executa Ridge global e benchmark D10-D1"
    )
    benchmark.add_argument("--rebuild-data", action="store_true")
    subparsers.add_parser("run-all", help="Reconstrói dados e executa o benchmark")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    config = load_config(args.config)
    runner = ExperimentRunner(config, args.config)
    if args.command == "build-data":
        panel = runner.build_data()
        print(f"Painel criado: {len(panel):,} linhas")
    elif args.command == "run-benchmark":
        metrics = runner.run_benchmark(rebuild_data=args.rebuild_data)
        print(metrics.to_string(float_format=lambda value: f"{value:.4f}"))
    else:
        metrics = runner.run_benchmark(rebuild_data=True)
        print(metrics.to_string(float_format=lambda value: f"{value:.4f}"))


if __name__ == "__main__":
    main()
