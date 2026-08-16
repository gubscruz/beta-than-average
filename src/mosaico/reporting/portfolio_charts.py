from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


class PortfolioChartBuilder:
    COLORS = {
        "alpha_equal_weight": "#003B70",
        "risk_controlled": "#4D8FC3",
        "optimized": "#EC7000",
    }
    LABELS = {
        "alpha_equal_weight": "E400 alpha D10-D1 pesos iguais",
        "risk_controlled": "E410 controle de risco",
        "optimized": "E420 alpha-risco-turnover",
    }

    def build_all(
        self,
        monthly_returns: pd.DataFrame,
        performance: pd.DataFrame,
        cost_sensitivity: pd.DataFrame,
        output_directory: Path,
    ) -> dict[str, Path]:
        output_directory.mkdir(parents=True, exist_ok=True)
        outputs = {
            "cumulative_and_drawdown": output_directory
            / "cumulative_return_and_drawdown.png",
            "risk_comparison": output_directory / "risk_comparison.png",
            "cost_sensitivity_figure": output_directory / "cost_sensitivity.png",
        }
        self.cumulative_and_drawdown(monthly_returns, outputs["cumulative_and_drawdown"])
        self.risk_comparison(performance, outputs["risk_comparison"])
        self.cost_sensitivity(cost_sensitivity, outputs["cost_sensitivity_figure"])
        return outputs

    def cumulative_and_drawdown(self, monthly: pd.DataFrame, output: Path) -> None:
        dates = pd.to_datetime(monthly["decision_date"])
        figure, axes = plt.subplots(
            2,
            1,
            figsize=(10.5, 6.5),
            sharex=True,
            gridspec_kw={"height_ratios": [2.2, 1.0]},
        )
        for strategy in self.COLORS:
            returns = monthly[f"{strategy}_net_return"].astype(float)
            wealth = (1.0 + returns).cumprod()
            drawdown = wealth / wealth.cummax() - 1.0
            axes[0].plot(
                dates,
                wealth - 1.0,
                color=self.COLORS[strategy],
                linewidth=2.0,
                label=self.LABELS[strategy],
            )
            axes[1].plot(
                dates,
                drawdown,
                color=self.COLORS[strategy],
                linewidth=1.5,
            )
        axes[0].set_title("Construção da carteira: retorno líquido acumulado")
        axes[0].set_ylabel("Retorno acumulado")
        axes[0].legend(frameon=False, ncol=3, loc="upper left")
        axes[1].set_title("Drawdown")
        axes[1].set_ylabel("Queda do pico")
        axes[1].set_xlabel("Teste fora da amostra")
        self._format_axes(axes)
        figure.tight_layout()
        figure.savefig(output, dpi=180, bbox_inches="tight", facecolor="white")
        plt.close(figure)

    def risk_comparison(self, performance: pd.DataFrame, output: Path) -> None:
        ordered = performance.reindex(
            [self.LABELS[strategy] for strategy in self.COLORS]
        ).copy()
        labels = ["E400", "E410", "E420"]
        colors = list(self.COLORS.values())
        figure, axes = plt.subplots(1, 3, figsize=(10.5, 3.8))
        values = [
            ordered["annualized_volatility"].to_numpy(dtype=float),
            -ordered["max_drawdown"].to_numpy(dtype=float),
            ordered["average_monthly_turnover"].to_numpy(dtype=float),
        ]
        titles = ["Volatilidade anual", "Máximo drawdown", "Turnover mensal"]
        for axis, metric, title in zip(axes, values, titles, strict=True):
            bars = axis.bar(labels, metric, color=colors, width=0.68)
            axis.set_title(title)
            axis.bar_label(bars, fmt="%.2f", padding=3, fontsize=8)
            axis.spines[["top", "right"]].set_visible(False)
            axis.grid(axis="y", alpha=0.18)
        figure.suptitle("Risco e implementação por camada", fontsize=13)
        figure.tight_layout()
        figure.savefig(output, dpi=180, bbox_inches="tight", facecolor="white")
        plt.close(figure)

    def cost_sensitivity(self, sensitivity: pd.DataFrame, output: Path) -> None:
        figure, axis = plt.subplots(figsize=(8.5, 4.4))
        scenario_order = list(dict.fromkeys(sensitivity["scenario"].astype(str)))
        positions = np.arange(len(scenario_order))
        for strategy in self.COLORS:
            subset = (
                sensitivity.loc[sensitivity["strategy"] == strategy]
                .set_index("scenario")
                .reindex(scenario_order)
            )
            axis.plot(
                positions,
                subset["annualized_return"],
                marker="o",
                linewidth=2.0,
                color=self.COLORS[strategy],
                label=self.LABELS[strategy],
            )
        axis.axhline(0.0, color="#666666", linewidth=0.8)
        first = sensitivity.drop_duplicates("scenario").set_index("scenario")
        tick_labels = [
            (
                f"{scenario}\n{first.loc[scenario, 'transaction_cost_bps']:.0f} bps / "
                f"{first.loc[scenario, 'annual_short_borrow_bps']:.0f} bps a.a."
            )
            for scenario in scenario_order
        ]
        axis.set_xticks(positions, tick_labels)
        axis.set_title("Sensibilidade do retorno líquido a negociação e borrow")
        axis.set_xlabel("Cenário: negociação por turnover / borrow anual")
        axis.set_ylabel("Retorno anualizado")
        axis.legend(frameon=False)
        axis.spines[["top", "right"]].set_visible(False)
        axis.grid(alpha=0.18)
        figure.tight_layout()
        figure.savefig(output, dpi=180, bbox_inches="tight", facecolor="white")
        plt.close(figure)

    @staticmethod
    def _format_axes(axes: np.ndarray) -> None:
        for axis in axes:
            axis.spines[["top", "right"]].set_visible(False)
            axis.grid(alpha=0.18)
