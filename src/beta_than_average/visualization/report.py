"""Generate selected conceptual and empirical SVGs for the final report."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch, Rectangle

from beta_than_average.data.snapshots import sha256_file

NAVY = "#14213D"
BLUE = "#2878B5"
TEAL = "#2A9D8F"
GOLD = "#F4A261"
RED = "#D1495B"
GRAY = "#667085"
LIGHT = "#F5F7FA"


def generate_report_figures(output_dir: Path, *, overwrite: bool = False) -> dict[str, Any]:
    """Build deterministic report SVGs and a provenance manifest."""

    sources = {
        "e200_regions": Path("reports/experiments/E200_fixed_regions/regional_summary.csv"),
        "e210_portfolio": Path(
            "reports/experiments/E210_fixed_regions_shrinkage/portfolio_strategies.csv"
        ),
        "e500_sensitivity": Path(
            "reports/experiments/E500_final_validation/implementation_sensitivity.csv"
        ),
    }
    missing = [path for path in sources.values() if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Missing report figure sources: {', '.join(map(str, missing))}.")
    outputs = {
        "identity": output_dir / "mosaico-identidade.svg",
        "performance": output_dir / "e210-performance.svg",
        "regions": output_dir / "e200-regional-ic.svg",
        "robustness": output_dir / "e500-robustness.svg",
    }
    manifest_path = output_dir / "report-figures.manifest.json"
    existing = [path for path in (*outputs.values(), manifest_path) if path.exists()]
    if existing and not overwrite:
        raise FileExistsError(f"Report figures exist: {', '.join(map(str, existing))}.")
    output_dir.mkdir(parents=True, exist_ok=True)
    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 12,
            "axes.labelsize": 9,
            "svg.hashsalt": "beta-than-average-report-v1",
        }
    )
    _identity_figure(outputs["identity"])
    _performance_figure(pd.read_csv(sources["e210_portfolio"]), outputs["performance"])
    _regions_figure(pd.read_csv(sources["e200_regions"]), outputs["regions"])
    _robustness_figure(pd.read_csv(sources["e500_sensitivity"]), outputs["robustness"])
    manifest: dict[str, Any] = {
        "classification": {
            "identity": "conceptual illustration",
            "performance": "empirical evidence",
            "regions": "empirical evidence",
            "robustness": "empirical evidence",
        },
        "sources": {
            name: {"path": str(path), "sha256": sha256_file(path)}
            for name, path in sources.items()
        },
        "outputs": {
            name: {"path": str(path), "sha256": sha256_file(path)}
            for name, path in outputs.items()
        },
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {**manifest, "manifest": str(manifest_path)}


def _identity_figure(path: Path) -> None:
    figure, axis = plt.subplots(figsize=(8, 2.4))
    figure.patch.set_facecolor(LIGHT)
    axis.set_xlim(0, 12)
    axis.set_ylim(0, 3.6)
    axis.axis("off")
    colors = [BLUE, TEAL, GOLD, RED, NAVY, TEAL, GOLD, BLUE, NAVY, RED, BLUE, TEAL]
    for index, color in enumerate(colors):
        row, column = divmod(index, 4)
        axis.add_patch(
            Rectangle((0.5 + column * 0.72, 0.55 + (2 - row) * 0.72), 0.62, 0.62, color=color)
        )
    axis.add_patch(
        FancyBboxPatch(
            (1.08, 1.1),
            1.55,
            1.05,
            boxstyle="round,pad=0.08",
            fc=LIGHT,
            ec=NAVY,
            lw=2,
        )
    )
    axis.plot([1.55, 2.18], [1.72, 1.72], "o", color=NAVY, ms=5)
    axis.plot([1.65, 2.08], [1.38, 1.38], color=TEAL, lw=2)
    axis.text(4.0, 2.15, "MOSAICO", color=NAVY, fontsize=24, weight="bold", va="center")
    axis.text(
        4.02,
        1.38,
        "Predizer onde há evidência — e saber quando não há.",
        color=GRAY,
        fontsize=11,
    )
    axis.text(11.7, 0.2, "ILUSTRAÇÃO CONCEITUAL", ha="right", color=GRAY, fontsize=7, weight="bold")
    _save_svg(figure, path)


def _performance_figure(portfolio: pd.DataFrame, path: Path) -> None:
    portfolio["decision_date"] = pd.to_datetime(portfolio["decision_date"])
    selected = {
        "nested_global": ("Ridge global", NAVY, 2.4),
        "liquidity_x_volatility_binary": ("Confiança: liquidez × volatilidade", TEAL, 1.5),
        "volatility_x_residual_momentum_binary": (
            "Confiança: volatilidade × mom. residual",
            GOLD,
            1.5,
        ),
    }
    figure, axis = plt.subplots(figsize=(8, 4.1))
    for strategy, (label, color, width) in selected.items():
        data = portfolio.loc[portfolio["strategy"].eq(strategy)].sort_values("decision_date")
        wealth = (1.0 + data["net_return_10bps"]).cumprod()
        axis.plot(data["decision_date"], wealth, label=label, color=color, lw=width)
    axis.axhline(1.0, color=GRAY, lw=0.8, alpha=0.5)
    axis.set_title("Confiança regional reduz risco, mas não aumenta o retorno médio")
    axis.set_ylabel("Crescimento de US$ 1 (líquido, 10 bps)")
    axis.grid(axis="y", alpha=0.18)
    axis.legend(frameon=False, loc="upper left")
    _empirical_footer(axis, "E210 • 96 meses • configs/E210_result_snapshot.toml")
    _save_svg(figure, path)


def _regions_figure(summary: pd.DataFrame, path: Path) -> None:
    labels = [
        _short_region_label(grid, region)
        for grid, region in zip(summary["grid"], summary["region"], strict=True)
    ]
    means = summary["mean_ic"].to_numpy()
    lower = means - summary["mean_ic_ci_low"].to_numpy()
    upper = summary["mean_ic_ci_high"].to_numpy() - means
    colors = np.where(summary["mean_ic_holm_p_value"] < 0.05, TEAL, BLUE)
    figure, axis = plt.subplots(figsize=(8, 4.6))
    positions = np.arange(len(summary))
    axis.barh(positions, means, color=colors, alpha=0.9)
    axis.errorbar(means, positions, xerr=[lower, upper], fmt="none", ecolor=NAVY, capsize=2, lw=0.8)
    axis.axvline(0, color=GRAY, lw=0.8)
    axis.set_yticks(positions, labels)
    axis.invert_yaxis()
    axis.set_xlabel("IC médio mensal (barra) e IC 95% HAC (linha)")
    axis.set_title("Duas regiões têm IC positivo, mas nenhuma supera o global após Holm")
    axis.grid(axis="x", alpha=0.18)
    _empirical_footer(axis, "E200 • grades fixas • configs/E200_result_snapshot.toml")
    _save_svg(figure, path)


def _robustness_figure(sensitivity: pd.DataFrame, path: Path) -> None:
    data = sensitivity.loc[
        sensitivity["sensitivity"].isin(["cost_bps", "annual_short_borrow_bps"])
    ].copy()
    data["label"] = np.where(
        data["sensitivity"].eq("cost_bps"),
        "Custo " + data["value"].astype(int).astype(str) + " bps",
        "Borrow " + data["value"].astype(int).astype(str) + " bps/ano",
    )
    figure, axis = plt.subplots(figsize=(8, 4.2))
    colors = [BLUE if item == "cost_bps" else GOLD for item in data["sensitivity"]]
    positions = np.arange(len(data))
    axis.bar(positions, data["sharpe_zero_rate"], color=colors)
    axis.axhline(1.0, color=TEAL, lw=1.2, ls="--", label="Sharpe = 1")
    axis.set_xticks(positions, data["label"], rotation=35, ha="right")
    axis.set_ylabel("Sharpe líquido (taxa zero)")
    axis.set_title("O sinal sobrevive a custos e borrow paramétrico, com perda gradual")
    axis.grid(axis="y", alpha=0.18)
    axis.legend(frameon=False)
    _empirical_footer(
        axis,
        "E500 • sensibilidade • configs/E500_result_snapshot.toml",
        y=-0.42,
    )
    _save_svg(figure, path)


def _short_region_label(grid: str, region: str) -> str:
    values = [part.split("=")[-1][0].upper() for part in region.split("|")]
    prefix = "Liq×Vol" if grid == "liquidity_x_volatility" else "Vol×MomR"
    return f"{prefix}: {values[0]} / {values[1]}"


def _empirical_footer(axis: plt.Axes, text: str, *, y: float = -0.23) -> None:
    axis.text(
        1.0,
        y,
        f"EVIDÊNCIA EMPÍRICA • {text}",
        transform=axis.transAxes,
        ha="right",
        color=GRAY,
        fontsize=7,
        weight="bold",
    )


def _save_svg(figure: plt.Figure, path: Path) -> None:
    figure.tight_layout()
    figure.savefig(
        path,
        format="svg",
        bbox_inches="tight",
        metadata={"Date": None, "Creator": "beta-than-average reproducible report pipeline"},
    )
    plt.close(figure)
