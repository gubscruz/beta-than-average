from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes


class FinalValidationChartBuilder:
    BLUE = "#003B70"
    LIGHT_BLUE = "#4D8FC3"
    ORANGE = "#EC7000"

    def build_all(
        self,
        benchmark_returns: pd.DataFrame,
        newey_west: pd.DataFrame,
        bootstrap_summary: pd.DataFrame,
        subperiods: pd.DataFrame,
        output_directory: Path,
    ) -> dict[str, Path]:
        output_directory.mkdir(parents=True, exist_ok=True)
        outputs = {
            "benchmark_figure": output_directory / "cumulative_vs_internal_and_cdi.png",
            "inference_figure": output_directory / "inference_intervals.png",
            "stability_figure": output_directory / "subperiod_stability.png",
        }
        self.cumulative_benchmarks(benchmark_returns, outputs["benchmark_figure"])
        self.inference_intervals(
            newey_west, bootstrap_summary, outputs["inference_figure"]
        )
        self.subperiod_stability(subperiods, outputs["stability_figure"])
        return outputs

    def cumulative_benchmarks(self, frame: pd.DataFrame, output: Path) -> None:
        dates = pd.to_datetime(frame["decision_date"])
        strategies = {
            "e400_equal_weight": ("Mosaico E400", self.BLUE),
            "tree_filter": ("Benchmark interno: filtro", self.ORANGE),
            "cdi_return": ("CDI", "#777777"),
        }
        figure, axes = plt.subplots(
            2,
            1,
            figsize=(10.5, 6.5),
            sharex=True,
            gridspec_kw={"height_ratios": [2.2, 1.0]},
        )
        for column, (label, color) in strategies.items():
            wealth = (1.0 + frame[column].astype(float)).cumprod()
            drawdown = wealth / wealth.cummax() - 1.0
            axes[0].plot(dates, wealth - 1.0, label=label, color=color, linewidth=2.0)
            axes[1].plot(dates, drawdown, color=color, linewidth=1.5)
        axes[0].set_title("Retorno líquido acumulado na janela walk-forward")
        axes[0].set_ylabel("Retorno acumulado")
        axes[0].legend(frameon=False, ncol=3, loc="upper left")
        axes[1].set_title("Drawdown")
        axes[1].set_ylabel("Queda do pico")
        axes[1].set_xlabel("Data da decisão")
        for axis in axes:
            axis.spines[["top", "right"]].set_visible(False)
            axis.grid(alpha=0.18)
        figure.tight_layout()
        figure.savefig(output, dpi=180, bbox_inches="tight", facecolor="white")
        plt.close(figure)

    def inference_intervals(
        self,
        newey_west: pd.DataFrame,
        bootstrap: pd.DataFrame,
        output: Path,
    ) -> None:
        ic = newey_west.loc[newey_west["metric"] == "primary_ic"].iloc[0]
        sharpe = bootstrap.loc[
            (bootstrap["strategy"] == "e400_equal_weight")
            & (bootstrap["metric"] == "sharpe")
        ].iloc[0]
        figure, axes = plt.subplots(1, 2, figsize=(9.0, 3.8))
        self._interval_axis(
            axes[0],
            float(ic["estimate"]),
            float(ic["confidence_lower"]),
            float(ic["confidence_upper"]),
            "IC médio",
            "Newey–West 95%",
            self.BLUE,
        )
        self._interval_axis(
            axes[1],
            float(sharpe["observed"]),
            float(sharpe["confidence_lower"]),
            float(sharpe["confidence_upper"]),
            "Sharpe anualizado",
            "Bootstrap em blocos 95%",
            self.ORANGE,
        )
        figure.suptitle("O ranking é mais robusto que sua monetização", fontsize=13)
        figure.tight_layout()
        figure.savefig(output, dpi=180, bbox_inches="tight", facecolor="white")
        plt.close(figure)

    def subperiod_stability(self, subperiods: pd.DataFrame, output: Path) -> None:
        selected = subperiods.loc[
            subperiods["strategy"].isin(
                ["e400_equal_weight", "tree_filter", "momentum"]
            )
        ].copy()
        pivot = selected.pivot(index="subperiod", columns="strategy", values="sharpe")
        pivot = pivot.sort_index()
        x = np.arange(len(pivot))
        width = 0.24
        figure, axis = plt.subplots(figsize=(8.8, 4.3))
        definitions = [
            ("e400_equal_weight", "Mosaico E400", self.BLUE),
            ("tree_filter", "Filtro binário", self.ORANGE),
            ("momentum", "Momentum", self.LIGHT_BLUE),
        ]
        for offset, (strategy, label, color) in enumerate(definitions):
            axis.bar(
                x + (offset - 1) * width,
                pivot[strategy].to_numpy(dtype=float),
                width,
                label=label,
                color=color,
            )
        axis.axhline(0.0, color="#666666", linewidth=0.8)
        axis.set_xticks(x, [self._format_subperiod(value) for value in pivot.index])
        axis.set_ylabel("Sharpe anualizado")
        axis.set_title("Estabilidade descritiva por subperíodo")
        axis.legend(frameon=False, ncol=3)
        axis.spines[["top", "right"]].set_visible(False)
        axis.grid(axis="y", alpha=0.18)
        figure.tight_layout()
        figure.savefig(output, dpi=180, bbox_inches="tight", facecolor="white")
        plt.close(figure)

    @staticmethod
    def _format_subperiod(value: object) -> str:
        text = str(value).replace("_", "")
        if len(text) == 8 and text.isdigit():
            return f"{text[:4]}–{text[4:]}"
        return str(value).replace("_", "–")

    @staticmethod
    def _interval_axis(
        axis: Axes,
        estimate: float,
        lower: float,
        upper: float,
        title: str,
        subtitle: str,
        color: str,
    ) -> None:
        axis.errorbar(
            [0.0],
            [estimate],
            yerr=[[estimate - lower], [upper - estimate]],
            fmt="o",
            color=color,
            capsize=7,
            markersize=8,
            linewidth=2,
        )
        axis.axhline(0.0, color="#666666", linewidth=0.8)
        axis.set_xlim(-0.7, 0.7)
        axis.set_xticks([])
        axis.set_title(f"{title}\n{subtitle}")
        axis.spines[["top", "right", "bottom"]].set_visible(False)
        axis.grid(axis="y", alpha=0.18)
