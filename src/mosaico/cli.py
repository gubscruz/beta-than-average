from __future__ import annotations

import argparse
from pathlib import Path

from mosaico.config import (
    load_config,
    load_diagnostic_config,
    load_final_validation_config,
    load_fixed_region_config,
    load_portfolio_experiment_config,
    load_random_leaves_config,
    load_shallow_tree_config,
)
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
    fixed_regions = subparsers.add_parser(
        "run-fixed-regions",
        help="Executa quatro grupos fixos e confiança ICIR com shrinkage",
    )
    fixed_regions.add_argument(
        "--regions-config",
        type=Path,
        default=Path("configs/E200_fixed_regions.yaml"),
    )
    diagnostics = subparsers.add_parser(
        "run-diagnostics",
        help="Executa ablações, decomposição do IC e auditoria de perdas",
    )
    diagnostics.add_argument(
        "--diagnostic-config",
        type=Path,
        default=Path("configs/E120_ridge_diagnostics.yaml"),
    )
    shallow_tree = subparsers.add_parser(
        "run-shallow-tree",
        help="Executa árvore rasa causal e confiança ICIR por folha",
    )
    shallow_tree.add_argument(
        "--tree-config",
        type=Path,
        default=Path("configs/E300_shallow_tree.yaml"),
    )
    random_leaves = subparsers.add_parser(
        "run-random-leaves",
        help="Compara a árvore econômica com árvores placebo",
    )
    random_leaves.add_argument(
        "--random-config",
        type=Path,
        default=Path("configs/E320_random_leaves.yaml"),
    )
    portfolios = subparsers.add_parser(
        "run-portfolios",
        help="Executa E400-E420 com custos, risco e otimização",
    )
    portfolios.add_argument(
        "--portfolio-config",
        type=Path,
        default=Path("configs/E400_420_portfolio_construction.yaml"),
    )
    final_validation = subparsers.add_parser(
        "run-final-validation",
        help="Executa inferência e robustez E500 sem retunar o modelo",
    )
    final_validation.add_argument(
        "--validation-config",
        type=Path,
        default=Path("configs/E500_final_validation.yaml"),
    )
    final_validation.add_argument("--rebuild-data", action="store_true")
    subparsers.add_parser("run-all", help="Reconstrói dados e executa o benchmark")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "run-fixed-regions":
        region_config = load_fixed_region_config(args.regions_config)
        runner = ExperimentRunner(region_config.base, region_config.base_config_path)
        metrics = runner.run_fixed_regions(region_config, args.regions_config)
        print(metrics.to_string(float_format=lambda value: f"{value:.4f}"))
        return
    if args.command == "run-diagnostics":
        diagnostic_config = load_diagnostic_config(args.diagnostic_config)
        runner = ExperimentRunner(
            diagnostic_config.base, diagnostic_config.base_config_path
        )
        ablation, decomposition, subperiods = runner.run_diagnostics(
            diagnostic_config, args.diagnostic_config
        )
        print("\nABLAÇÕES\n" + ablation.to_string(index=False))
        print("\nENTRE × DENTRO\n" + decomposition.to_string(index=False))
        print("\nSUBPERÍODOS\n" + subperiods.to_string(index=False))
        return
    if args.command == "run-shallow-tree":
        tree_config = load_shallow_tree_config(args.tree_config)
        runner = ExperimentRunner(tree_config.base, tree_config.base_config_path)
        metrics = runner.run_shallow_tree(tree_config, args.tree_config)
        print(metrics.to_string(float_format=lambda value: f"{value:.4f}"))
        return
    if args.command == "run-random-leaves":
        random_config = load_random_leaves_config(args.random_config)
        runner = ExperimentRunner(
            random_config.tree_experiment.base,
            random_config.tree_experiment.base_config_path,
        )
        summary = runner.run_random_leaves(random_config, args.random_config)
        print(summary.to_string(float_format=lambda value: f"{value:.4f}"))
        return
    if args.command == "run-portfolios":
        portfolio_config = load_portfolio_experiment_config(args.portfolio_config)
        runner = ExperimentRunner(
            portfolio_config.tree_experiment.base,
            portfolio_config.tree_experiment.base_config_path,
        )
        metrics = runner.run_portfolio_construction(
            portfolio_config, args.portfolio_config
        )
        print(metrics.to_string(float_format=lambda value: f"{value:.4f}"))
        return
    if args.command == "run-final-validation":
        validation_config = load_final_validation_config(args.validation_config)
        runner = ExperimentRunner(
            validation_config.portfolio.tree_experiment.base,
            validation_config.portfolio.tree_experiment.base_config_path,
        )
        gates = runner.run_final_validation(
            validation_config,
            args.validation_config,
            rebuild_data=args.rebuild_data,
        )
        print(gates.to_string(float_format=lambda value: f"{value:.4f}"))
        return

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
