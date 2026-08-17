"""Generate conceptual and empirical SVGs for the B3 final report."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from beta_than_average.data.snapshots import sha256_file

NAVY = "#14213D"
BLUE = "#2878B5"
TEAL = "#2A9D8F"
GOLD = "#F4A261"
RED = "#D1495B"
GRAY = "#667085"
LIGHT = "#F5F7FA"


def generate_report_figures(output_dir: Path, *, overwrite: bool = False) -> dict[str, Any]:
    """Build deterministic B3 report SVGs and a provenance manifest."""

    sources = {
        "e100_portfolio": Path("reports/experiments/E100_ridge_global/portfolio.csv"),
        "e500_summary": Path("reports/experiments/E500_final_validation/summary.json"),
        "e500_sensitivity": Path(
            "reports/experiments/E500_final_validation/implementation_sensitivity.csv"
        ),
    }
    missing = [path for path in sources.values() if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Missing report figure sources: {', '.join(map(str, missing))}.")
    outputs = {
        "identity": output_dir / "mosaico-identidade.svg",
        "performance": output_dir / "b3-performance.svg",
        "inference": output_dir / "b3-inference.svg",
        "robustness": output_dir / "b3-robustness.svg",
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
            "svg.hashsalt": "beta-than-average-b3-report-v1",
        }
    )
    portfolio = pd.read_csv(sources["e100_portfolio"])
    sensitivity = pd.read_csv(sources["e500_sensitivity"])
    summary = json.loads(sources["e500_summary"].read_text(encoding="utf-8"))
    _identity_figure(outputs["identity"])
    _performance_figure(portfolio, outputs["performance"])
    _inference_figure(summary, outputs["inference"])
    _robustness_figure(sensitivity, outputs["robustness"])
    manifest: dict[str, Any] = {
        "market": "B3",
        "classification": {
            "identity": "conceptual illustration",
            "performance": "empirical evidence",
            "inference": "empirical evidence",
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
    axis.plot([1.55, 1.55], [3.05, 3.35], color=NAVY, lw=2)
    axis.add_patch(Circle((1.55, 3.42), 0.09, color=RED))
    axis.add_patch(
        FancyBboxPatch(
            (0.45, 1.85), 2.2, 1.15, boxstyle="round,pad=0.08", fc=NAVY, ec="none"
        )
    )
    axis.add_patch(Circle((1.1, 2.43), 0.13, color="white"))
    axis.add_patch(Circle((2.0, 2.43), 0.13, color="white"))
    axis.plot([1.15, 1.95], [2.12, 2.12], color=TEAL, lw=2.2)
    axis.add_patch(
        FancyBboxPatch(
            (0.65, 0.25), 1.8, 1.42, boxstyle="round,pad=0.06", fc="white", ec=NAVY, lw=2
        )
    )
    colors = [BLUE, TEAL, GOLD, RED]
    for index, color in enumerate(colors):
        x = 0.88 + (index % 2) * 0.78
        y = 1.0 - (index // 2) * 0.62
        axis.add_patch(Rectangle((x, y), 0.58, 0.45, color=color))
    axis.plot([0.65, 0.25], [1.25, 0.75], color=NAVY, lw=2)
    axis.plot([2.45, 2.85], [1.25, 0.75], color=NAVY, lw=2)
    axis.text(4.0, 2.25, "MOSAICO", color=NAVY, fontsize=24, weight="bold", va="center")
    axis.text(
        4.02,
        1.45,
        "Encontrar onde prever — e quanto confiar.",
        color=GRAY,
        fontsize=11,
    )
    axis.text(11.7, 0.2, "ILUSTRAÇÃO CONCEITUAL", ha="right", color=GRAY, fontsize=7, weight="bold")
    _save_svg(figure, path)


def _performance_figure(portfolio: pd.DataFrame, path: Path) -> None:
    data = portfolio.sort_values("decision_date").copy()
    data["decision_date"] = pd.to_datetime(data["decision_date"])
    wealth = (1.0 + data["net_return_10bps"]).cumprod()
    running_peak = wealth.cummax()
    drawdown = wealth / running_peak - 1.0
    figure, (top, bottom) = plt.subplots(
        2, 1, figsize=(9, 4), sharex=True, gridspec_kw={"height_ratios": [3, 1]}
    )
    top.plot(data["decision_date"], wealth, color=NAVY, lw=2.2)
    top.axhline(1.0, color=GRAY, lw=0.8, alpha=0.5)
    top.set_ylabel("Crescimento de 1 unidade", fontsize=10.5)
    top.set_title(
        "Carteira long-short líquida de 10 bps unilaterais sobre o valor negociado",
        fontsize=13,
    )
    top.tick_params(axis="both", labelsize=10)
    top.grid(axis="y", alpha=0.18)
    bottom.fill_between(data["decision_date"], drawdown, 0, color=RED, alpha=0.75)
    bottom.set_ylabel("Drawdown", fontsize=10.5)
    bottom.tick_params(axis="both", labelsize=10)
    bottom.yaxis.set_major_formatter(mpl.ticker.PercentFormatter(1.0))
    bottom.grid(axis="y", alpha=0.18)
    _empirical_footer(bottom, "E100 • 96 meses • configs/E100_result_snapshot.toml", y=-0.45)
    _save_svg(figure, path)


def _inference_figure(summary: dict[str, Any], path: Path) -> None:
    p_values = np.array(
        [
            summary["hac_ic"]["two_sided_p_value"],
            summary["permutation"]["one_sided_p_value"],
            summary["circular_time_shift"]["one_sided_p_value"],
        ]
    )
    labels = ["Newey–West do IC", "Permutação transversal", "Deslocamento temporal"]
    evidence = -np.log10(p_values)
    figure, axis = plt.subplots(figsize=(8, 3.8))
    positions = np.arange(len(labels))
    axis.barh(positions, evidence, color=[BLUE, TEAL, RED])
    axis.axvline(
        -np.log10(0.05), color=GOLD, lw=1.4, ls="--", label="referência descritiva de 5%"
    )
    axis.set_yticks(positions, labels)
    axis.invert_yaxis()
    axis.set_xlabel("Força contra o acaso: −log10(p)")
    axis.set_title("O placebo temporal é mais fraco que os diagnósticos transversais")
    for position, value in enumerate(p_values):
        axis.text(evidence[position] + 0.06, position, f"p={value:.4f}", va="center", color=NAVY)
    axis.legend(frameon=False, loc="lower right")
    axis.grid(axis="x", alpha=0.18)
    _empirical_footer(axis, "E500 • configs/E500_result_snapshot.toml", y=-0.27)
    _save_svg(figure, path)


def _robustness_figure(sensitivity: pd.DataFrame, path: Path) -> None:
    data = sensitivity.loc[
        sensitivity["sensitivity"].isin(["cost_bps", "annual_short_borrow_bps"])
    ].copy()
    data["label"] = np.where(
        data["sensitivity"].eq("cost_bps"),
        "Custo " + data["value"].astype(int).astype(str) + " bps",
        "Aluguel " + data["value"].astype(int).astype(str) + " bps/ano",
    )
    figure, axis = plt.subplots(figsize=(8, 4.2))
    colors = [BLUE if item == "cost_bps" else GOLD for item in data["sensitivity"]]
    positions = np.arange(len(data))
    axis.bar(positions, data["sharpe_zero_rate"], color=colors)
    axis.axhline(1.0, color=TEAL, lw=1.2, ls="--", label="Sharpe = 1")
    axis.set_xticks(positions, data["label"], rotation=32, ha="right")
    axis.set_ylabel("Sharpe líquido")
    axis.set_title("Sensibilidades uniformes de custo e aluguel")
    axis.grid(axis="y", alpha=0.18)
    axis.legend(frameon=False)
    _empirical_footer(axis, "E500 • configs/E500_result_snapshot.toml", y=-0.4)
    _save_svg(figure, path)


def _empirical_footer(axis: plt.Axes, text: str, *, y: float = -0.23) -> None:
    axis.text(
        1.0,
        y,
        f"EVIDÊNCIA EMPÍRICA • {text}",
        transform=axis.transAxes,
        ha="right",
        color=GRAY,
        fontsize=8.5,
        weight="bold",
    )


def _save_svg(figure: plt.Figure, path: Path) -> None:
    figure.tight_layout()
    figure.savefig(
        path,
        format="svg",
        bbox_inches="tight",
        metadata={"Date": None, "Creator": None},
    )
    plt.close(figure)
    normalized = "\n".join(line.rstrip() for line in path.read_text(encoding="utf-8").splitlines())
    path.write_text(normalized + "\n", encoding="utf-8")
