from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from mosaico.backtest.walk_forward import WalkForwardSplitter
from mosaico.config.schemas import FixedRegionExperimentConfig
from mosaico.models.confidence import RegionConfidenceEstimator
from mosaico.models.regions import FixedRegionSegmenter
from mosaico.models.ridge import RidgeRanker
from mosaico.portfolio.benchmark import (
    EqualWeightDecilePortfolio,
    LinearTransactionCostModel,
)


@dataclass(frozen=True)
class FixedRegionBacktestResult:
    validation_period_ic: pd.DataFrame
    confidence_history: pd.DataFrame
    test_predictions: pd.DataFrame
    test_group_ic: pd.DataFrame
    weights: pd.DataFrame
    monthly_returns: pd.DataFrame


class FixedRegionBacktester:
    """Compare the global Ridge with validation-calibrated fixed-region confidence."""

    def __init__(self, config: FixedRegionExperimentConfig) -> None:
        self.config = config
        base = config.base
        self.splitter = WalkForwardSplitter(base.walk_forward)
        self.segmenter = FixedRegionSegmenter(config.regions)
        self.confidence_estimator = RegionConfidenceEstimator(config.regions)
        self.constructor = EqualWeightDecilePortfolio(
            base.portfolio.tail_fraction, base.portfolio.gross_exposure
        )
        self.cost_model = LinearTransactionCostModel(base.portfolio.transaction_cost_bps)

    def run(self, panel: pd.DataFrame) -> FixedRegionBacktestResult:
        validation_ic_frames: list[pd.DataFrame] = []
        confidence_frames: list[pd.DataFrame] = []
        prediction_frames: list[pd.DataFrame] = []
        test_ic_frames: list[pd.DataFrame] = []
        weight_frames: list[pd.DataFrame] = []
        return_rows: list[dict[str, object]] = []
        previous_baseline = pd.Series(dtype=float)
        previous_confidence = pd.Series(dtype=float)

        for fold in self.splitter.split(panel):
            ranker = RidgeRanker(
                self.config.base.model.ridge_alpha,
                self.config.base.model.feature_columns,
            ).fit(fold.train)
            validation = self.segmenter.assign(ranker.predict(fold.validation))
            test = self.segmenter.assign(ranker.predict(fold.test))
            test_date = pd.Timestamp(test["decision_date"].iloc[0])

            confidence_result = self.confidence_estimator.estimate(validation)
            validation_period_ic = confidence_result.period_ic.assign(
                fold_id=fold.fold_id, test_date=test_date
            )
            confidence_summary = confidence_result.summary.assign(
                fold_id=fold.fold_id, test_date=test_date
            )
            validation_ic_frames.append(validation_period_ic)
            confidence_frames.append(confidence_summary)

            test = test.merge(
                confidence_result.summary.loc[:, ["region", "confidence", "eligible"]],
                on="region",
                how="left",
                validate="many_to_one",
            )
            test["confidence"] = test["confidence"].fillna(0.0)
            test["eligible"] = test["eligible"].fillna(False).astype(bool)
            test["alpha"] = test["score"] * test["confidence"]
            test["fold_id"] = fold.fold_id
            prediction_frames.append(test)

            baseline_weights = self.constructor.construct(test)
            eligible = test.loc[test["eligible"] & (test["confidence"] > 0.0)]
            if len(eligible) >= self.config.regions.minimum_eligible_assets:
                alpha_predictions = eligible.loc[:, ["asset", "alpha"]].rename(
                    columns={"alpha": "score"}
                )
                confidence_weights = self.constructor.construct(alpha_predictions)
                confidence_invested = True
            else:
                confidence_weights = pd.Series(dtype=float, name="weight")
                confidence_invested = False

            realized = test.set_index("asset")["realized_return"]
            baseline_gross = self._portfolio_return(baseline_weights, realized)
            confidence_gross = self._portfolio_return(confidence_weights, realized)
            baseline_turnover, baseline_cost = self.cost_model.evaluate(
                baseline_weights, previous_baseline
            )
            confidence_turnover, confidence_cost = self.cost_model.evaluate(
                confidence_weights, previous_confidence
            )
            baseline_ic = self._spearman(test["score"], test["target_residual_return"])
            confidence_ic = self._spearman(
                eligible["alpha"], eligible["target_residual_return"]
            )
            return_rows.append(
                {
                    "fold_id": fold.fold_id,
                    "decision_date": test_date,
                    "ridge_global_gross_return": baseline_gross,
                    "ridge_global_net_return": baseline_gross - baseline_cost,
                    "ridge_global_turnover": baseline_turnover,
                    "ridge_global_cost": baseline_cost,
                    "ridge_global_ic": baseline_ic,
                    "fixed_regions_gross_return": confidence_gross,
                    "fixed_regions_net_return": confidence_gross - confidence_cost,
                    "fixed_regions_turnover": confidence_turnover,
                    "fixed_regions_cost": confidence_cost,
                    "fixed_regions_ic": confidence_ic,
                    "eligible_assets": len(eligible),
                    "invested": confidence_invested,
                }
            )
            weight_frames.extend(
                [
                    self._weight_frame(
                        baseline_weights, test_date, fold.fold_id, "ridge_global"
                    ),
                    self._weight_frame(
                        confidence_weights,
                        test_date,
                        fold.fold_id,
                        "fixed_regions_confidence",
                    ),
                ]
            )
            test_group_ic = self.confidence_estimator.calculate_period_ic(test).assign(
                fold_id=fold.fold_id
            )
            test_ic_frames.append(test_group_ic)
            previous_baseline = baseline_weights
            previous_confidence = confidence_weights

        if not return_rows:
            raise ValueError("Nenhum fold de grupos fixos pôde ser executado")
        return FixedRegionBacktestResult(
            validation_period_ic=pd.concat(validation_ic_frames, ignore_index=True),
            confidence_history=pd.concat(confidence_frames, ignore_index=True),
            test_predictions=pd.concat(prediction_frames, ignore_index=True),
            test_group_ic=pd.concat(test_ic_frames, ignore_index=True),
            weights=pd.concat(weight_frames, ignore_index=True),
            monthly_returns=pd.DataFrame(return_rows).sort_values("decision_date"),
        )

    @staticmethod
    def _portfolio_return(weights: pd.Series, realized: pd.Series) -> float:
        if weights.empty:
            return 0.0
        aligned = realized.reindex(weights.index)
        if aligned.isna().any():
            raise ValueError("Retorno realizado ausente para ativo com posição")
        return float((weights * aligned).sum())

    @staticmethod
    def _spearman(score: pd.Series, target: pd.Series) -> float:
        valid = pd.concat([score, target], axis=1).dropna()
        if len(valid) < 3 or valid.iloc[:, 0].nunique() < 2 or valid.iloc[:, 1].nunique() < 2:
            return np.nan
        statistic = spearmanr(valid.iloc[:, 0], valid.iloc[:, 1], nan_policy="omit").statistic
        return float(statistic) if np.isfinite(statistic) else np.nan

    @staticmethod
    def _weight_frame(
        weights: pd.Series, decision_date: pd.Timestamp, fold_id: int, strategy: str
    ) -> pd.DataFrame:
        if weights.empty:
            return pd.DataFrame(
                columns=["asset", "weight", "decision_date", "fold_id", "strategy"]
            )
        frame = weights.rename_axis("asset").reset_index(name="weight")
        frame["decision_date"] = decision_date
        frame["fold_id"] = fold_id
        frame["strategy"] = strategy
        return frame

