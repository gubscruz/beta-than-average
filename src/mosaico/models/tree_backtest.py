from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from mosaico.backtest.walk_forward import WalkForwardSplitter
from mosaico.config.schemas import ShallowTreeExperimentConfig
from mosaico.models.confidence import RegionConfidenceEstimator
from mosaico.models.ridge import RidgeRanker
from mosaico.models.shallow_tree import PredictabilityRegionTree
from mosaico.portfolio.benchmark import (
    EqualWeightDecilePortfolio,
    LinearTransactionCostModel,
)


@dataclass(frozen=True)
class ShallowTreeBacktestResult:
    oof_predictions: pd.DataFrame
    tree_structure: pd.DataFrame
    leaf_training_summary: pd.DataFrame
    validation_predictions: pd.DataFrame
    validation_period_ic: pd.DataFrame
    confidence_history: pd.DataFrame
    test_predictions: pd.DataFrame
    test_leaf_ic: pd.DataFrame
    weights: pd.DataFrame
    monthly_returns: pd.DataFrame


class ShallowTreeBacktester:
    """Nested walk-forward backtest for momentum regions and validation confidence."""

    def __init__(self, config: ShallowTreeExperimentConfig) -> None:
        self.config = config
        base = config.base
        self.splitter = WalkForwardSplitter(base.walk_forward)
        self.constructor = EqualWeightDecilePortfolio(
            base.portfolio.tail_fraction, base.portfolio.gross_exposure
        )
        self.cost_model = LinearTransactionCostModel(base.portfolio.transaction_cost_bps)

    def run(self, panel: pd.DataFrame) -> ShallowTreeBacktestResult:
        oof_frames: list[pd.DataFrame] = []
        structure_frames: list[pd.DataFrame] = []
        training_summary_frames: list[pd.DataFrame] = []
        validation_ic_frames: list[pd.DataFrame] = []
        validation_prediction_frames: list[pd.DataFrame] = []
        confidence_frames: list[pd.DataFrame] = []
        prediction_frames: list[pd.DataFrame] = []
        test_ic_frames: list[pd.DataFrame] = []
        weight_frames: list[pd.DataFrame] = []
        return_rows: list[dict[str, object]] = []
        previous = {
            "momentum_global": pd.Series(dtype=float),
            "tree_filter": pd.Series(dtype=float),
            "tree_confidence": pd.Series(dtype=float),
        }

        for fold in self.splitter.split(panel):
            region_tree = PredictabilityRegionTree(
                self.config.tree, self.config.base.model.ridge_alpha
            )
            fit_result = region_tree.fit(fold.train)
            ranker = RidgeRanker(
                self.config.base.model.ridge_alpha,
                self.config.tree.ridge_feature_columns,
            ).fit(fold.train)
            validation = region_tree.assign(ranker.predict(fold.validation))
            test = region_tree.assign(ranker.predict(fold.test))
            test_date = pd.Timestamp(test["decision_date"].iloc[0])

            confidence_estimator = RegionConfidenceEstimator(
                self.config.tree, region_tree.leaf_names
            )
            confidence_result = confidence_estimator.estimate(validation)
            validation_prediction_frames.append(
                validation.assign(fold_id=fold.fold_id, outer_test_date=test_date)
            )
            validation_ic_frames.append(
                confidence_result.period_ic.assign(
                    fold_id=fold.fold_id, test_date=test_date
                )
            )
            confidence_frames.append(
                confidence_result.summary.assign(
                    fold_id=fold.fold_id, test_date=test_date
                )
            )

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

            oof_frames.append(
                fit_result.oof_predictions.assign(
                    fold_id=fold.fold_id, outer_test_date=test_date
                )
            )
            structure_frames.append(
                fit_result.structure.assign(
                    fold_id=fold.fold_id, test_date=test_date
                )
            )
            training_summary_frames.append(
                fit_result.leaf_training_summary.assign(
                    fold_id=fold.fold_id, test_date=test_date
                )
            )

            baseline_weights = self.constructor.construct(test)
            eligible = test.loc[test["eligible"] & (test["confidence"] > 0.0)]
            if len(eligible) >= self.config.tree.minimum_eligible_assets:
                filter_weights = self.constructor.construct(eligible)
                confidence_weights = self.constructor.construct(
                    eligible.loc[:, ["asset", "alpha"]].rename(
                        columns={"alpha": "score"}
                    )
                )
                invested = True
            else:
                filter_weights = pd.Series(dtype=float, name="weight")
                confidence_weights = pd.Series(dtype=float, name="weight")
                invested = False

            strategies = {
                "momentum_global": (baseline_weights, test, "score"),
                "tree_filter": (filter_weights, eligible, "score"),
                "tree_confidence": (confidence_weights, eligible, "alpha"),
            }
            realized = test.set_index("asset")["realized_return"]
            row: dict[str, object] = {
                "fold_id": fold.fold_id,
                "decision_date": test_date,
                "eligible_assets": len(eligible),
                "invested": invested,
            }
            for strategy, (weights, predictions, score_column) in strategies.items():
                gross_return = self._portfolio_return(weights, realized)
                turnover, cost = self.cost_model.evaluate(weights, previous[strategy])
                row.update(
                    {
                        f"{strategy}_gross_return": gross_return,
                        f"{strategy}_net_return": gross_return - cost,
                        f"{strategy}_turnover": turnover,
                        f"{strategy}_cost": cost,
                        f"{strategy}_ic": self._spearman(
                            predictions[score_column],
                            predictions["target_residual_return"],
                        ),
                    }
                )
                weight_frames.append(
                    self._weight_frame(weights, test_date, fold.fold_id, strategy)
                )
                previous[strategy] = weights
            return_rows.append(row)
            test_ic_frames.append(
                confidence_estimator.calculate_period_ic(test).assign(
                    fold_id=fold.fold_id
                )
            )

        if not return_rows:
            raise ValueError("Nenhum fold da árvore rasa pôde ser executado")
        return ShallowTreeBacktestResult(
            oof_predictions=pd.concat(oof_frames, ignore_index=True),
            tree_structure=pd.concat(structure_frames, ignore_index=True),
            leaf_training_summary=pd.concat(training_summary_frames, ignore_index=True),
            validation_predictions=pd.concat(
                validation_prediction_frames, ignore_index=True
            ),
            validation_period_ic=pd.concat(validation_ic_frames, ignore_index=True),
            confidence_history=pd.concat(confidence_frames, ignore_index=True),
            test_predictions=pd.concat(prediction_frames, ignore_index=True),
            test_leaf_ic=pd.concat(test_ic_frames, ignore_index=True),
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
        statistic = spearmanr(
            valid.iloc[:, 0], valid.iloc[:, 1], nan_policy="omit"
        ).statistic
        return float(statistic) if np.isfinite(statistic) else np.nan

    @staticmethod
    def _weight_frame(
        weights: pd.Series,
        decision_date: pd.Timestamp,
        fold_id: int,
        strategy: str,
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
