from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from mosaico.config.schemas import DiagnosticExperimentConfig, SubperiodConfig
from mosaico.models.regions import FixedRegionSegmenter
from mosaico.models.ridge import RidgeBenchmarkBacktester
from mosaico.validation.metrics import performance_table


@dataclass(frozen=True)
class FeatureAblationResult:
    summary: pd.DataFrame
    predictions: pd.DataFrame
    weights: pd.DataFrame
    monthly_returns: pd.DataFrame
    coefficients: pd.DataFrame


@dataclass(frozen=True)
class HoldingAuditResult:
    worst_months: pd.DataFrame
    worst_contributors: pd.DataFrame
    extreme_monthly_positions: pd.DataFrame
    portfolio_concentration: pd.DataFrame


class RidgeDiagnosticSuite:
    def __init__(self, config: DiagnosticExperimentConfig) -> None:
        self.config = config

    def run_feature_ablations(self, panel: pd.DataFrame) -> FeatureAblationResult:
        summaries: list[pd.DataFrame] = []
        predictions: list[pd.DataFrame] = []
        weights: list[pd.DataFrame] = []
        returns: list[pd.DataFrame] = []
        coefficients: list[pd.DataFrame] = []
        for variant in self.config.diagnostics.variants:
            variant_config = replace(
                self.config.base,
                model=replace(
                    self.config.base.model,
                    feature_columns=variant.features,
                ),
            )
            result = RidgeBenchmarkBacktester(variant_config).run(panel)
            metrics = performance_table(result.monthly_returns).loc[
                ["D10-D1 líquido"]
            ].reset_index()
            metrics.insert(0, "variant", variant.name)
            metrics.insert(1, "features", " + ".join(variant.features))
            summaries.append(metrics)
            predictions.append(result.predictions.assign(variant=variant.name))
            weights.append(result.weights.assign(variant=variant.name))
            returns.append(result.monthly_returns.assign(variant=variant.name))
            coefficients.append(result.coefficients.assign(variant=variant.name))
        return FeatureAblationResult(
            summary=pd.concat(summaries, ignore_index=True),
            predictions=pd.concat(predictions, ignore_index=True),
            weights=pd.concat(weights, ignore_index=True),
            monthly_returns=pd.concat(returns, ignore_index=True),
            coefficients=pd.concat(coefficients, ignore_index=True),
        )

    def decompose_between_within(
        self, all_feature_predictions: pd.DataFrame, panel: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        region_config = self.config.fixed_regions.regions
        feature_columns = [
            region_config.liquidity_column,
            region_config.volatility_column,
        ]
        enriched = all_feature_predictions.merge(
            panel.loc[:, ["decision_date", "asset", *feature_columns]],
            on=["decision_date", "asset"],
            how="left",
            validate="one_to_one",
        )
        assigned = FixedRegionSegmenter(region_config).assign(enriched)
        rows: list[dict[str, object]] = []
        for decision_date, frame in assigned.groupby(
            "decision_date", sort=True, observed=True
        ):
            grouped = frame.groupby("region", observed=True)
            group_means = grouped.agg(
                mean_score=("score", "mean"),
                mean_target=("target_residual_return", "mean"),
                assets=("asset", "size"),
            )
            score_group_mean = grouped["score"].transform("mean")
            target_group_mean = grouped["target_residual_return"].transform("mean")
            within_score = frame["score"] - score_group_mean
            within_target = frame["target_residual_return"] - target_group_mean

            region_ics: list[tuple[float, int]] = []
            for _, region_frame in grouped:
                if len(region_frame) < region_config.minimum_assets_per_group:
                    continue
                region_ic = self._spearman(
                    region_frame["score"], region_frame["target_residual_return"]
                )
                if np.isfinite(region_ic):
                    region_ics.append((region_ic, len(region_frame)))
            weighted_within_ic = (
                float(
                    np.average(
                        [item[0] for item in region_ics],
                        weights=[item[1] for item in region_ics],
                    )
                )
                if region_ics
                else np.nan
            )
            rows.append(
                {
                    "decision_date": pd.Timestamp(decision_date),
                    "global_ic": self._spearman(
                        frame["score"], frame["target_residual_return"]
                    ),
                    "between_group_ic": self._spearman(
                        group_means["mean_score"], group_means["mean_target"]
                    ),
                    "within_residual_ic": self._spearman(within_score, within_target),
                    "weighted_region_ic": weighted_within_ic,
                    "target_group_spread": float(
                        group_means["mean_target"].max()
                        - group_means["mean_target"].min()
                    ),
                    "groups": len(group_means),
                }
            )
        period = pd.DataFrame(rows).sort_values("decision_date")
        summary_rows: list[dict[str, object]] = []
        for column in (
            "global_ic",
            "between_group_ic",
            "within_residual_ic",
            "weighted_region_ic",
        ):
            values = period[column].dropna()
            summary_rows.append(
                {
                    "component": column,
                    "periods": len(values),
                    "mean_ic": float(values.mean()),
                    "ic_standard_deviation": float(values.std(ddof=1)),
                    "icir": float(values.mean() / values.std(ddof=1)),
                    "hit_rate": float((values > 0).mean()),
                }
            )
        return period, pd.DataFrame(summary_rows)

    def calculate_subperiods(
        self,
        ablation_returns: pd.DataFrame,
        fixed_region_returns: pd.DataFrame,
    ) -> pd.DataFrame:
        standardized: list[pd.DataFrame] = []
        for variant, frame in ablation_returns.groupby("variant", observed=True):
            standardized.append(
                frame.rename(
                    columns={
                        "net_return": "strategy_return",
                        "ic_spearman": "strategy_ic",
                        "turnover": "strategy_turnover",
                    }
                ).assign(strategy=str(variant))
            )
        standardized.extend(
            [
                fixed_region_returns.rename(
                    columns={
                        "ridge_global_net_return": "strategy_return",
                        "ridge_global_ic": "strategy_ic",
                        "ridge_global_turnover": "strategy_turnover",
                    }
                ).assign(strategy="ridge_global_recomputed"),
                fixed_region_returns.rename(
                    columns={
                        "fixed_regions_net_return": "strategy_return",
                        "fixed_regions_ic": "strategy_ic",
                        "fixed_regions_turnover": "strategy_turnover",
                    }
                ).assign(strategy="fixed_regions_confidence"),
            ]
        )
        combined = pd.concat(standardized, ignore_index=True)
        combined["decision_date"] = pd.to_datetime(combined["decision_date"])
        rows: list[dict[str, object]] = []
        for subperiod in self.config.diagnostics.subperiods:
            subset = self._select_subperiod(combined, subperiod)
            for strategy, frame in subset.groupby("strategy", observed=True):
                returns = frame["strategy_return"].dropna().astype(float)
                if returns.empty:
                    continue
                annualized_return = float(
                    (1.0 + returns).prod() ** (12.0 / len(returns)) - 1.0
                )
                annualized_volatility = float(returns.std(ddof=1) * np.sqrt(12.0))
                sharpe = (
                    float(returns.mean() / returns.std(ddof=1) * np.sqrt(12.0))
                    if returns.std(ddof=1) > 0
                    else np.nan
                )
                wealth = (1.0 + returns).cumprod()
                drawdown = wealth / wealth.cummax() - 1.0
                rows.append(
                    {
                        "subperiod": subperiod.name,
                        "strategy": str(strategy),
                        "months": len(returns),
                        "annualized_return": annualized_return,
                        "annualized_volatility": annualized_volatility,
                        "sharpe": sharpe,
                        "max_drawdown": float(drawdown.min()),
                        "mean_ic": float(frame["strategy_ic"].mean()),
                        "average_turnover": float(frame["strategy_turnover"].mean()),
                    }
                )
        return pd.DataFrame(rows)

    def audit_holdings(
        self,
        panel: pd.DataFrame,
        weights: pd.DataFrame,
        monthly_returns: pd.DataFrame,
    ) -> HoldingAuditResult:
        returns = monthly_returns.copy()
        returns["decision_date"] = pd.to_datetime(returns["decision_date"])
        worst_dates = (
            returns.sort_values(["strategy", "net_return"])
            .groupby("strategy", observed=True)
            .head(self.config.diagnostics.worst_months)
        )
        positions = weights.loc[weights["weight"] != 0].copy()
        positions["decision_date"] = pd.to_datetime(positions["decision_date"])
        positions = positions.merge(
            panel.loc[:, ["decision_date", "asset", "realized_return"]],
            on=["decision_date", "asset"],
            how="left",
            validate="many_to_one",
        )
        positions["side"] = np.where(positions["weight"] > 0, "long", "short")
        positions["gross_contribution"] = positions["weight"] * positions["realized_return"]
        marked = positions.merge(
            worst_dates.loc[:, ["strategy", "decision_date"]],
            on=["strategy", "decision_date"],
            how="inner",
            validate="many_to_many",
        )
        detractors = (
            marked.sort_values(["strategy", "decision_date", "gross_contribution"])
            .groupby(["strategy", "decision_date"], observed=True)
            .head(self.config.diagnostics.detractors_per_month)
        )
        extremes = positions.loc[
            positions["realized_return"].abs()
            >= self.config.diagnostics.extreme_monthly_return
        ].sort_values("realized_return")
        concentration = (
            positions.groupby(["strategy", "decision_date"], observed=True)
            .apply(self._concentration_row, include_groups=False)
            .reset_index()
        )
        return HoldingAuditResult(worst_dates, detractors, extremes, concentration)

    def audit_held_price_discontinuities(
        self,
        panel: pd.DataFrame,
        weights: pd.DataFrame,
        discontinuities: pd.DataFrame,
    ) -> pd.DataFrame:
        columns = [
            "strategy",
            "decision_date",
            "execution_date",
            "label_end_date",
            "asset",
            "weight",
            "date",
            "daily_close_return",
            "overnight_gap",
            "cache_file",
        ]
        if discontinuities.empty:
            return pd.DataFrame(columns=columns)
        positions = weights.loc[weights["weight"] != 0].copy()
        positions["decision_date"] = pd.to_datetime(positions["decision_date"])
        intervals = panel.loc[
            :, ["decision_date", "asset", "execution_date", "label_end_date"]
        ].drop_duplicates(["decision_date", "asset"])
        positions = positions.merge(
            intervals,
            on=["decision_date", "asset"],
            how="left",
            validate="many_to_one",
        )
        merged = positions.merge(
            discontinuities,
            on="asset",
            how="inner",
            validate="many_to_many",
        )
        for column in ("execution_date", "label_end_date", "date"):
            merged[column] = pd.to_datetime(merged[column])
        held = merged.loc[
            (merged["date"] >= merged["execution_date"])
            & (merged["date"] <= merged["label_end_date"])
        ]
        return held.loc[:, columns].sort_values(["strategy", "date", "asset"])

    @staticmethod
    def discontinuity_sensitivity(
        monthly_returns: pd.DataFrame,
        held_discontinuities: pd.DataFrame,
    ) -> pd.DataFrame:
        rows: list[dict[str, object]] = []
        affected = held_discontinuities.loc[
            :, ["strategy", "decision_date"]
        ].drop_duplicates()
        for strategy, frame in monthly_returns.groupby("strategy", observed=True):
            dates = set(
                pd.to_datetime(
                    affected.loc[
                        affected["strategy"] == strategy, "decision_date"
                    ]
                )
            )
            for scenario, sample in (
                ("reported", frame),
                (
                    "exclude_months_with_flagged_held_prices",
                    frame.loc[~pd.to_datetime(frame["decision_date"]).isin(dates)],
                ),
            ):
                returns = sample["net_return"].dropna().astype(float)
                volatility = float(returns.std(ddof=1))
                wealth = (1.0 + returns).cumprod()
                drawdown = wealth / wealth.cummax() - 1.0
                rows.append(
                    {
                        "strategy": str(strategy),
                        "scenario": scenario,
                        "months": len(returns),
                        "excluded_months": len(frame) - len(sample),
                        "annualized_return": float(
                            (1.0 + returns).prod() ** (12.0 / len(returns)) - 1.0
                        ),
                        "annualized_volatility": volatility * np.sqrt(12.0),
                        "sharpe": (
                            float(returns.mean() / volatility * np.sqrt(12.0))
                            if volatility > 0
                            else np.nan
                        ),
                        "max_drawdown": float(drawdown.min()),
                    }
                )
        return pd.DataFrame(rows)

    def audit_cached_daily_prices(self, raw_directory: Path) -> pd.DataFrame:
        rows: list[pd.DataFrame] = []
        for path in sorted(raw_directory.glob("*.csv")):
            frame = pd.read_csv(path, parse_dates=["date"]).sort_values("date")
            if frame.empty or not {"asset", "open", "close", "volume"}.issubset(frame.columns):
                continue
            frame["previous_close"] = frame["close"].shift(1)
            frame["daily_close_return"] = frame["close"].pct_change(fill_method=None)
            frame["overnight_gap"] = frame["open"] / frame["previous_close"] - 1.0
            flagged = frame.loc[
                (frame["daily_close_return"].abs() >= self.config.diagnostics.extreme_daily_return)
                | (frame["overnight_gap"].abs() >= self.config.diagnostics.extreme_overnight_gap)
            ].copy()
            if not flagged.empty:
                flagged["cache_file"] = path.name
                rows.append(
                    flagged.loc[
                        :,
                        [
                            "date",
                            "asset",
                            "open",
                            "close",
                            "volume",
                            "daily_close_return",
                            "overnight_gap",
                            "cache_file",
                        ],
                    ]
                )
        if not rows:
            return pd.DataFrame(
                columns=[
                    "date",
                    "asset",
                    "open",
                    "close",
                    "volume",
                    "daily_close_return",
                    "overnight_gap",
                    "cache_file",
                ]
            )
        return pd.concat(rows, ignore_index=True).sort_values(
            ["date", "asset"]
        )

    @staticmethod
    def _concentration_row(frame: pd.DataFrame) -> pd.Series:
        absolute = frame["weight"].abs()
        gross = float(absolute.sum())
        normalized = absolute / gross if gross > 0 else absolute
        return pd.Series(
            {
                "active_positions": int(len(frame)),
                "long_positions": int((frame["weight"] > 0).sum()),
                "short_positions": int((frame["weight"] < 0).sum()),
                "gross_exposure": gross,
                "net_exposure": float(frame["weight"].sum()),
                "maximum_absolute_weight": float(absolute.max()),
                "weight_hhi": float((normalized**2).sum()),
                "effective_positions": (
                    float(1.0 / (normalized**2).sum()) if gross > 0 else 0.0
                ),
            }
        )

    @staticmethod
    def _select_subperiod(
        frame: pd.DataFrame, subperiod: SubperiodConfig
    ) -> pd.DataFrame:
        start = pd.Timestamp(subperiod.start)
        end = pd.Timestamp(subperiod.end)
        return frame.loc[
            (frame["decision_date"] >= start) & (frame["decision_date"] <= end)
        ]

    @staticmethod
    def _spearman(left: pd.Series, right: pd.Series) -> float:
        valid = pd.concat([left, right], axis=1).dropna()
        if len(valid) < 3 or valid.iloc[:, 0].nunique() < 2 or valid.iloc[:, 1].nunique() < 2:
            return np.nan
        statistic = spearmanr(valid.iloc[:, 0], valid.iloc[:, 1], nan_policy="omit").statistic
        return float(statistic) if np.isfinite(statistic) else np.nan
