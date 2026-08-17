"""Generate conceptual and empirical SVGs for the conditional B3 final report."""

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
DARK = "#07111F"
PANEL = "#0E1B2B"
CYAN = "#32D5F2"


def generate_report_figures(output_dir: Path, *, overwrite: bool = False) -> dict[str, Any]:
    """Build deterministic B3 report SVGs and a provenance manifest."""

    sources = {
        "e220_portfolio": Path(
            "reports/experiments/E220_leaf_ridge_confidence/portfolio_strategies.csv"
        ),
        "e220_strategies": Path(
            "reports/experiments/E220_leaf_ridge_confidence/strategy_summary.csv"
        ),
        "e220_leaves": Path(
            "reports/experiments/E220_leaf_ridge_confidence/leaf_summary.csv"
        ),
        "e520_summary": Path(
            "reports/experiments/E520_conditional_validation/summary.json"
        ),
        "e520_sensitivity": Path(
            "reports/experiments/E520_conditional_validation/implementation_sensitivity.csv"
        ),
    }
    missing = [path for path in sources.values() if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Missing report figure sources: {', '.join(map(str, missing))}.")
    outputs = {
        "identity": output_dir / "mosaico-identidade.svg",
        "comparison": output_dir / "b3-conditional-comparison.svg",
        "leaves": output_dir / "b3-leaf-ic.svg",
        "robustness": output_dir / "b3-conditional-robustness.svg",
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
            "svg.hashsalt": "beta-than-average-b3-conditional-report-v2",
        }
    )
    portfolio = pd.read_csv(sources["e220_portfolio"])
    strategies = pd.read_csv(sources["e220_strategies"])
    leaves = pd.read_csv(sources["e220_leaves"])
    sensitivity = pd.read_csv(sources["e520_sensitivity"])
    summary = json.loads(sources["e520_summary"].read_text(encoding="utf-8"))
    _identity_figure(outputs["identity"])
    _conditional_comparison_figure(portfolio, strategies, outputs["comparison"])
    _leaf_ic_figure(leaves, outputs["leaves"])
    _conditional_robustness_figure(sensitivity, summary, outputs["robustness"])
    manifest: dict[str, Any] = {
        "market": "B3",
        "classification": {
            "identity": "conceptual illustration",
            "comparison": "empirical evidence",
            "leaves": "empirical evidence",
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


def _conditional_comparison_figure(
    portfolio: pd.DataFrame, strategies: pd.DataFrame, path: Path
) -> None:
    labels = {
        "nested_global": "Ridge global",
        "leaf_ridge": "Ridge por folha",
        "leaf_ridge_confidence": "Folha × confiança",
    }
    colors = {
        "nested_global": CYAN,
        "leaf_ridge": "#8190A5",
        "leaf_ridge_confidence": GOLD,
    }
    figure, (curve, bars) = plt.subplots(
        1, 2, figsize=(10.8, 4.15), gridspec_kw={"width_ratios": [2.25, 1]}
    )
    _dark_figure(figure, (curve, bars))
    for strategy, group in portfolio.groupby("strategy", sort=False, observed=True):
        data = group.sort_values("decision_date").copy()
        dates = pd.to_datetime(data["decision_date"])
        wealth = (1.0 + data["net_return_10bps"]).cumprod()
        curve.plot(dates, wealth, color=colors[strategy], lw=2.25, label=labels[strategy])
    curve.axhline(1.0, color="white", alpha=0.25, lw=0.8)
    curve.set_title("Crescimento de R$ 1 líquido de 10 bps", loc="left", color="white")
    curve.set_ylabel("Capital acumulado")
    curve.legend(frameon=False, ncol=3, loc="upper left", fontsize=8.5)
    curve.grid(axis="y", alpha=0.12, color="white")

    ordered = strategies.set_index("strategy").loc[list(labels)]
    positions = np.arange(len(ordered))
    bars.bar(
        positions,
        ordered["sharpe_zero_rate"],
        color=[colors[strategy] for strategy in ordered.index],
        width=0.62,
    )
    bars.axhline(0.0, color="white", alpha=0.4, lw=0.8)
    bars.set_title("Sharpe líquido", loc="left", color="white")
    bars.set_xticks(positions, ["Global", "Folha", "Folha\n× ICIR"])
    bars.set_ylim(0, 1.32)
    bars.grid(axis="y", alpha=0.12, color="white")
    for position, value in enumerate(ordered["sharpe_zero_rate"]):
        bars.text(
            position,
            value + 0.055,
            f"{value:.2f}".replace(".", ","),
            ha="center",
            color="white",
        )
    _dark_figure(figure, (curve, bars))
    _empirical_footer(
        curve, "E220 • 96 meses • mesmo universo, calendário, carteira e custos", y=-0.22
    )
    _save_svg(figure, path, dark=True)


def _leaf_ic_figure(leaves: pd.DataFrame, path: Path) -> None:
    names = {
        "log_median_dollar_volume_20d=high|volatility_63d=high": "Liquidez alta · vol alta",
        "log_median_dollar_volume_20d=high|volatility_63d=low": "Liquidez alta · vol baixa",
        "log_median_dollar_volume_20d=low|volatility_63d=high": "Liquidez baixa · vol alta",
        "log_median_dollar_volume_20d=low|volatility_63d=low": "Liquidez baixa · vol baixa",
    }
    data = leaves.copy()
    data["label"] = data["leaf"].map(names)
    data = data.sort_values("mean_ic")
    positions = np.arange(len(data))
    errors = np.vstack(
        [data["mean_ic"] - data["ci_low"], data["ci_high"] - data["mean_ic"]]
    )
    colors = [GOLD if "baixa · vol alta" in label else "#8190A5" for label in data["label"]]
    figure, axis = plt.subplots(figsize=(8.4, 3.65))
    _dark_figure(figure, (axis,))
    for position, (_, row) in enumerate(data.iterrows()):
        axis.errorbar(
            row["mean_ic"],
            position,
            xerr=np.array([[errors[0, position]], [errors[1, position]]]),
            fmt="none",
            ecolor=colors[position],
            elinewidth=2,
            capsize=4,
        )
    axis.scatter(data["mean_ic"], positions, color=colors, s=78, zorder=3)
    axis.axvline(0.0, color="white", alpha=0.45, lw=1)
    axis.set_yticks(positions, data["label"])
    axis.set_xlabel("IC médio de Spearman e intervalo HAC de 95%")
    axis.set_title(
        "O sinal concentrou-se em baixa liquidez e alta volatilidade",
        loc="left",
        color="white",
    )
    axis.grid(axis="x", alpha=0.12, color="white")
    _dark_figure(figure, (axis,))
    _empirical_footer(axis, "E220 • IC mensal por folha • correção de Holm", y=-0.28)
    _save_svg(figure, path, dark=True)


def _conditional_robustness_figure(
    sensitivity: pd.DataFrame, summary: dict[str, Any], path: Path
) -> None:
    data = sensitivity.loc[
        sensitivity["sensitivity"].isin(["cost_bps", "annual_short_borrow_bps"])
    ].copy()
    data["label"] = np.where(
        data["sensitivity"].eq("cost_bps"),
        "Custo " + data["value"].astype(int).astype(str) + " bps",
        "Aluguel " + data["value"].astype(int).astype(str) + " bps/ano",
    )
    figure, axis = plt.subplots(figsize=(8.4, 3.8))
    _dark_figure(figure, (axis,))
    colors = [BLUE if item == "cost_bps" else GOLD for item in data["sensitivity"]]
    positions = np.arange(len(data))
    axis.bar(positions, data["sharpe_zero_rate"], color=colors)
    axis.axhline(1.0, color=CYAN, lw=1.2, ls="--", label="Sharpe = 1")
    axis.set_xticks(positions, data["label"], rotation=32, ha="right")
    axis.set_ylabel("Sharpe líquido")
    axis.set_title("Sensibilidades uniformes de custo e aluguel")
    axis.grid(axis="y", alpha=0.12, color="white")
    axis.legend(frameon=False)
    probability = summary["deflated_sharpe"]["deflated_sharpe_probability"]
    axis.text(
        0.99,
        0.93,
        f"P(Sharpe deflacionado > 0) = {probability:.2f}".replace(".", ","),
        transform=axis.transAxes,
        ha="right",
        color="white",
        fontsize=9,
    )
    _dark_figure(figure, (axis,))
    _empirical_footer(axis, "E520 • custos, aluguel e 11 tentativas assumidas", y=-0.39)
    _save_svg(figure, path, dark=True)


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


def _dark_figure(figure: plt.Figure, axes: tuple[plt.Axes, ...]) -> None:
    figure.patch.set_facecolor(DARK)
    for axis in axes:
        axis.set_facecolor(DARK)
        axis.tick_params(colors="#D8E2EF")
        axis.xaxis.label.set_color("#D8E2EF")
        axis.yaxis.label.set_color("#D8E2EF")
        axis.title.set_color("white")
        for spine in axis.spines.values():
            spine.set_visible(False)
        legend = axis.get_legend()
        if legend is not None:
            for text in legend.get_texts():
                text.set_color("#D8E2EF")


def _save_svg(figure: plt.Figure, path: Path, *, dark: bool = False) -> None:
    figure.tight_layout()
    figure.savefig(
        path,
        format="svg",
        bbox_inches="tight",
        facecolor=DARK if dark else figure.get_facecolor(),
        metadata={"Date": None, "Creator": None},
    )
    plt.close(figure)
    normalized = "\n".join(line.rstrip() for line in path.read_text(encoding="utf-8").splitlines())
    path.write_text(normalized + "\n", encoding="utf-8")
