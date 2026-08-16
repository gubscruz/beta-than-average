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
    coefficients: pd.DataFrame


class RidgeRanker:
    """Global Ridge model with independent cross-sectional score standardization."""

    def __init__(self, alpha: float, feature_columns: tuple[str, ...]) -> None:
        self.feature_columns = list(feature_columns)
        self.model = Ridge(alpha=alpha, fit_intercept=True)
        self._is_fitted = False

    def fit(self, train: pd.DataFrame) -> RidgeRanker:
        clean = self.training_rows(train)
        if clean.empty:
            raise ValueError("Não há observações completas para treinar o Ridge")
        self.model.fit(clean[self.feature_columns], clean["target_residual_return"])
        self._is_fitted = True
        return self

    def predict(self, frame: pd.DataFrame) -> pd.DataFrame:
        if not self._is_fitted:
            raise RuntimeError("RidgeRanker deve ser treinado antes da previsão")
        clean = self.feature_rows(frame)
        predictions = clean.copy()
        predictions["raw_score"] = self.model.predict(clean[self.feature_columns])
        predictions["score"] = predictions.groupby(
            "decision_date", sort=False, observed=True
        )["raw_score"].transform(self._zscore)
        return predictions

    def complete_rows(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Backward-compatible alias for rows suitable for model fitting."""

        return self.training_rows(frame)

    def training_rows(self, frame: pd.DataFrame) -> pd.DataFrame:
        columns = [*self.feature_columns, "target_residual_return"]
        return frame.replace([np.inf, -np.inf], np.nan).dropna(subset=columns).copy()

    def feature_rows(self, frame: pd.DataFrame) -> pd.DataFrame:
        columns = list(self.feature_columns)
        return frame.replace([np.inf, -np.inf], np.nan).dropna(subset=columns).copy()

    @staticmethod
    def _zscore(values: pd.Series) -> pd.Series:
        scale = values.std(ddof=0)
        if not np.isfinite(scale) or scale <= 1e-12:
            return pd.Series(0.0, index=values.index)
        return (values - values.mean()) / scale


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
        coefficient_rows: list[dict[str, float | int | pd.Timestamp | str]] = []
        previous_weights = pd.Series(dtype=float)

        for fold in self.splitter.split(panel):
            train = self._training_rows(fold.train, feature_columns)
            test = self._prediction_rows(fold.test, feature_columns)
            if train.empty or test.empty:
                continue
            model = Ridge(alpha=self.config.model.ridge_alpha, fit_intercept=True)
            model.fit(train[feature_columns], train["target_residual_return"])
            test_date = pd.Timestamp(test["decision_date"].iloc[0])
            for feature, coefficient in zip(
                feature_columns, model.coef_, strict=True
            ):
                coefficient_rows.append(
                    {
                        "fold_id": fold.fold_id,
                        "test_date": test_date,
                        "feature": feature,
                        "coefficient": float(coefficient),
                        "intercept": float(model.intercept_),
                    }
                )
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
            coefficients=pd.DataFrame(coefficient_rows),
        )

    @staticmethod
    def _training_rows(frame: pd.DataFrame, features: list[str]) -> pd.DataFrame:
        columns = [*features, "target_residual_return"]
        clean = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=columns)
        return clean.copy()

    @staticmethod
    def _prediction_rows(frame: pd.DataFrame, features: list[str]) -> pd.DataFrame:
        columns = list(features)
        clean = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=columns)
        return clean.copy()

    @staticmethod
    def _zscore(values: pd.Series) -> pd.Series:
        scale = values.std(ddof=0)
        if not np.isfinite(scale) or scale <= 1e-12:
            return pd.Series(0.0, index=values.index)
        return (values - values.mean()) / scale
