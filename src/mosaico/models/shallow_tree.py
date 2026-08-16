from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeRegressor

from mosaico.config.schemas import ShallowTreeConfig
from mosaico.data.contracts import PointInTimeContract
from mosaico.models.ridge import RidgeRanker


@dataclass(frozen=True)
class ShallowTreeFitResult:
    oof_predictions: pd.DataFrame
    leaf_training_summary: pd.DataFrame
    structure: pd.DataFrame


class PredictabilityRegionTree:
    """Learn regions where an out-of-fold Ridge ranking is historically concordant."""

    def __init__(self, config: ShallowTreeConfig, ridge_alpha: float) -> None:
        self.config = config
        self.ridge_alpha = ridge_alpha
        self.model = DecisionTreeRegressor(
            criterion="squared_error",
            max_depth=config.max_depth,
            min_samples_leaf=config.min_samples_leaf_fraction,
            random_state=config.random_state,
        )
        self._is_fitted = False
        self._leaf_names: tuple[str, ...] = ()

    @property
    def leaf_names(self) -> tuple[str, ...]:
        if not self._is_fitted:
            raise RuntimeError("A árvore deve ser treinada antes de consultar as folhas")
        return self._leaf_names

    def fit(self, train: pd.DataFrame) -> ShallowTreeFitResult:
        oof = self._generate_oof_predictions(train)
        oof = self._add_rank_concordance_target(oof)
        complete = oof.dropna(
            subset=[*self.config.region_feature_columns, "rank_concordance"]
        ).copy()
        if complete.empty:
            raise ValueError("Não há observações out-of-fold completas para treinar a árvore")
        self.model.fit(
            complete.loc[:, self.config.region_feature_columns],
            complete["rank_concordance"],
        )
        self._is_fitted = True
        complete["region"] = self._region_labels(
            self.model.apply(complete.loc[:, self.config.region_feature_columns])
        )
        self._leaf_names = tuple(sorted(complete["region"].unique().tolist()))
        summary = (
            complete.groupby("region", observed=True)
            .agg(
                training_rows=("asset", "size"),
                training_periods=("decision_date", "nunique"),
                mean_rank_concordance=("rank_concordance", "mean"),
            )
            .reset_index()
        )
        return ShallowTreeFitResult(
            oof_predictions=complete,
            leaf_training_summary=summary,
            structure=self.structure_frame(),
        )

    def assign(self, predictions: pd.DataFrame) -> pd.DataFrame:
        if not self._is_fitted:
            raise RuntimeError("A árvore deve ser treinada antes de atribuir folhas")
        complete = predictions.dropna(
            subset=list(self.config.region_feature_columns)
        ).copy()
        complete["region"] = self._region_labels(
            self.model.apply(complete.loc[:, self.config.region_feature_columns])
        )
        return complete

    def structure_frame(self) -> pd.DataFrame:
        if not self._is_fitted:
            raise RuntimeError("A árvore deve ser treinada antes de exportar sua estrutura")
        rows: list[dict[str, object]] = []
        tree = self.model.tree_
        for node_id in range(tree.node_count):
            feature_index = int(tree.feature[node_id])
            is_leaf = feature_index < 0
            rows.append(
                {
                    "node_id": node_id,
                    "is_leaf": is_leaf,
                    "region": f"leaf_{node_id}" if is_leaf else "",
                    "feature": (
                        "" if is_leaf else self.config.region_feature_columns[feature_index]
                    ),
                    "threshold": np.nan if is_leaf else float(tree.threshold[node_id]),
                    "left_child": int(tree.children_left[node_id]),
                    "right_child": int(tree.children_right[node_id]),
                    "training_rows": int(tree.n_node_samples[node_id]),
                    "mean_rank_concordance": float(tree.value[node_id, 0, 0]),
                    "impurity": float(tree.impurity[node_id]),
                }
            )
        return pd.DataFrame(rows)

    def _generate_oof_predictions(self, train: pd.DataFrame) -> pd.DataFrame:
        dates = pd.DatetimeIndex(
            sorted(pd.to_datetime(train["decision_date"]).unique())
        )
        frames: list[pd.DataFrame] = []
        first_score_index = self.config.inner_min_train_months + 1
        for score_index in range(first_score_index, len(dates)):
            score_date = pd.Timestamp(dates[score_index])
            inner_train_dates = dates[: score_index - 1]
            inner_train = train.loc[
                pd.to_datetime(train["decision_date"]).isin(inner_train_dates)
            ]
            score_frame = train.loc[
                pd.to_datetime(train["decision_date"]) == score_date
            ]
            PointInTimeContract.validate_training_cutoff(inner_train, score_date)
            ranker = RidgeRanker(
                self.ridge_alpha, self.config.ridge_feature_columns
            ).fit(inner_train)
            prediction = ranker.predict(score_frame)
            prediction["inner_score_date"] = score_date
            prediction["inner_training_max_label_end"] = pd.to_datetime(
                inner_train["label_end_date"]
            ).max()
            frames.append(prediction)
        if not frames:
            raise ValueError("Janela externa insuficiente para gerar scores out-of-fold")
        return pd.concat(frames, ignore_index=True)

    @staticmethod
    def _add_rank_concordance_target(predictions: pd.DataFrame) -> pd.DataFrame:
        enriched = predictions.copy()
        grouped = enriched.groupby("decision_date", observed=True)
        score_rank = grouped["score"].rank(method="average", pct=True) - 0.5
        target_rank = (
            grouped["target_residual_return"].rank(method="average", pct=True) - 0.5
        )
        enriched["rank_concordance"] = 4.0 * score_rank * target_rank
        return enriched

    @staticmethod
    def _region_labels(node_ids: np.ndarray) -> np.ndarray:
        return np.asarray([f"leaf_{int(node_id)}" for node_id in node_ids], dtype=object)
