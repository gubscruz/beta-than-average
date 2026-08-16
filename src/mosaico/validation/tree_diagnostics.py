from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from mosaico.validation.metrics import multi_strategy_performance_table


@dataclass(frozen=True)
class TreeDiagnosticResult:
    leaf_transfer_detail: pd.DataFrame
    leaf_transfer_summary: pd.DataFrame
    split_stability: pd.DataFrame
    subperiod_performance: pd.DataFrame
    incremental_summary: pd.DataFrame


class TreeDiagnosticSuite:
    """Post-run summaries fixed by the E120 subperiod definitions."""

    SUBPERIODS = (
        ("2020_2021", "2020-01-01", "2021-12-31"),
        ("2022_2023", "2022-01-01", "2023-12-31"),
        ("2024_2025", "2024-01-01", "2025-12-31"),
    )
    STRATEGIES = {
        "momentum_global": "Momentum global D10-D1",
        "tree_filter": "Folhas elegíveis pesos iguais",
        "tree_confidence": "Árvore + confiança ICIR",
    }

    def run(
        self,
        monthly_returns: pd.DataFrame,
        confidence_history: pd.DataFrame,
        test_leaf_ic: pd.DataFrame,
        tree_structure: pd.DataFrame,
    ) -> TreeDiagnosticResult:
        transfer = confidence_history.merge(
            test_leaf_ic.loc[:, ["fold_id", "region", "ic_spearman", "assets"]],
            on=["fold_id", "region"],
            how="left",
            validate="one_to_one",
            suffixes=("_validation", "_test"),
        )
        transfer_summary = (
            transfer.groupby("eligible", observed=True)
            .agg(
                fold_leaves=("region", "size"),
                mean_validation_ic=("mean_ic", "mean"),
                mean_test_ic=("ic_spearman", "mean"),
                test_hit_rate=("ic_spearman", self._positive_rate),
                mean_confidence=("confidence", "mean"),
                mean_test_assets=("assets", "mean"),
            )
            .reset_index()
        )
        internal = tree_structure.loc[~tree_structure["is_leaf"]].copy()
        split_stability = (
            internal.groupby("feature", observed=True)
            .agg(
                splits=("node_id", "size"),
                root_splits=("node_id", self._zero_count),
                median_threshold=("threshold", "median"),
                threshold_standard_deviation=("threshold", "std"),
            )
            .reset_index()
        )
        split_stability["split_share"] = (
            split_stability["splits"] / split_stability["splits"].sum()
        )

        returns = monthly_returns.copy()
        returns["decision_date"] = pd.to_datetime(returns["decision_date"])
        subperiod_frames: list[pd.DataFrame] = []
        for name, start, end in self.SUBPERIODS:
            subset = returns.loc[
                (returns["decision_date"] >= pd.Timestamp(start))
                & (returns["decision_date"] <= pd.Timestamp(end))
            ]
            table = multi_strategy_performance_table(subset, self.STRATEGIES).reset_index()
            table.insert(0, "subperiod", name)
            subperiod_frames.append(table)

        difference = (
            returns["tree_filter_net_return"]
            - returns["momentum_global_net_return"]
        )
        changed = difference.abs() > 1e-12
        incremental_summary = pd.DataFrame(
            [
                {
                    "months": len(difference),
                    "different_months": int(changed.sum()),
                    "identical_months": int((~changed).sum()),
                    "mean_monthly_increment": float(difference.mean()),
                    "annualized_arithmetic_increment": float(difference.mean() * 12.0),
                    "win_rate_all_months": float((difference > 0).mean()),
                    "win_rate_changed_months": float(
                        (difference.loc[changed] > 0).mean()
                    ),
                    "return_correlation": float(
                        returns["tree_filter_net_return"].corr(
                            returns["momentum_global_net_return"]
                        )
                    ),
                }
            ]
        )
        return TreeDiagnosticResult(
            leaf_transfer_detail=transfer,
            leaf_transfer_summary=transfer_summary,
            split_stability=split_stability,
            subperiod_performance=pd.concat(subperiod_frames, ignore_index=True),
            incremental_summary=incremental_summary,
        )

    @staticmethod
    def _positive_rate(values: pd.Series) -> float:
        valid = values.dropna()
        return float((valid > 0).mean()) if not valid.empty else float("nan")

    @staticmethod
    def _zero_count(values: pd.Series) -> int:
        return int((values == 0).sum())
