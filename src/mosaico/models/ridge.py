from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge

from mosaico.backtest.walk_forward import WalkForwardSplitter
from mosaico.config.schemas import ExperimentConfig
from mosaico.portfolio.benchmark import (
    EqualWeightDecilePortfolio,
    LinearTransactionCostModel,
)


@dataclass(frozen=True)
class RidgeBenchmarkResult:
    predictions: pd.DataFrame
    weights: pd.DataFrame
    monthly_returns: pd.DataFrame


class RidgeBenchmarkBacktester:
    """One global Ridge per fold followed by the equal-weight D10-D1 baseline."""

    def __init__(self, config: ExperimentConfig) -> None:
        self.config = config
        self.splitter = WalkForwardSplitter(config.walk_forward)
        self.constructor = EqualWeightDecilePortfolio(
            config.portfolio.tail_fraction, config.portfolio.gross_exposure
        )
        self.cost_model = LinearTransactionCostModel(config.portfolio.transaction_cost_bps)

    def run(self, panel: pd.DataFrame) -> RidgeBenchmarkResult:
        feature_columns = list(self.config.model.feature_columns)
        prediction_frames: list[pd.DataFrame] = []
        weight_frames: list[pd.DataFrame] = []
        return_rows: list[dict[str, float | int | pd.Timestamp]] = []
        previous_weights = pd.Series(dtype=float)

        for fold in self.splitter.split(panel):
            train = self._complete_rows(fold.train, feature_columns)
            test = self._complete_rows(fold.test, feature_columns)
            if train.empty or test.empty:
                continue
            model = Ridge(alpha=self.config.model.ridge_alpha, fit_intercept=True)
            model.fit(train[feature_columns], train["target_residual_return"])
            raw_score = model.predict(test[feature_columns])
            score = self._zscore(pd.Series(raw_score, index=test.index))

            predictions = test.loc[
                :, ["decision_date", "asset", "target_residual_return", "realized_return"]
            ].copy()
            predictions["raw_score"] = raw_score
            predictions["score"] = score
            predictions["fold_id"] = fold.fold_id
            weights = self.constructor.construct(predictions)

            realized = predictions.set_index("asset")["realized_return"]
            gross_return = float((weights * realized.reindex(weights.index)).sum())
            turnover, cost = self.cost_model.evaluate(weights, previous_weights)
            net_return = gross_return - cost
            ic_result = spearmanr(
                predictions["score"], predictions["target_residual_return"], nan_policy="omit"
            )
            ic = float(ic_result.statistic) if np.isfinite(ic_result.statistic) else np.nan
            decision_date = pd.Timestamp(predictions["decision_date"].iloc[0])
            return_rows.append(
                {
                    "fold_id": fold.fold_id,
                    "decision_date": decision_date,
                    "gross_return": gross_return,
                    "net_return": net_return,
                    "turnover": turnover,
                    "cost": cost,
                    "ic_spearman": ic,
                    "assets": len(predictions),
                }
            )
            weight_frame = weights.rename_axis("asset").reset_index()
            weight_frame["decision_date"] = decision_date
            weight_frame["fold_id"] = fold.fold_id
            weight_frames.append(weight_frame)
            prediction_frames.append(predictions)
            previous_weights = weights

        if not return_rows:
            raise ValueError("Nenhum fold walk-forward pôde ser executado")
        return RidgeBenchmarkResult(
            predictions=pd.concat(prediction_frames, ignore_index=True),
            weights=pd.concat(weight_frames, ignore_index=True),
            monthly_returns=pd.DataFrame(return_rows).sort_values("decision_date"),
        )

    @staticmethod
    def _complete_rows(frame: pd.DataFrame, features: list[str]) -> pd.DataFrame:
        columns = [*features, "target_residual_return", "realized_return"]
        clean = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=columns)
        return clean.copy()

    @staticmethod
    def _zscore(values: pd.Series) -> pd.Series:
        scale = values.std(ddof=0)
        if not np.isfinite(scale) or scale <= 1e-12:
            return pd.Series(0.0, index=values.index)
        return (values - values.mean()) / scale
