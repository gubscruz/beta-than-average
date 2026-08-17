"""Nested global and per-leaf Ridge models on identical temporal folds."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from beta_than_average.models.conditional_walk_forward import (
    ConditionalWalkForwardConfig,
    conditional_walk_forward_splits,
)
from beta_than_average.models.ridge_walk_forward import (
    RidgeExperimentConfig,
    RidgeExperimentError,
)
from beta_than_average.regions.tree import assign_balanced_tree_leaves
from beta_than_average.validation.metrics import cross_sectional_spearman


@dataclass(frozen=True)
class LeafTreeConfig:
    root_feature: str
    child_feature: str
    minimum_assets_per_leaf_month: int

    def __post_init__(self) -> None:
        if self.minimum_assets_per_leaf_month < 3:
            raise ValueError("A leaf IC requires at least three assets.")


@dataclass(frozen=True)
class LeafRidgeWalkForwardResult:
    calibration_predictions: pd.DataFrame
    test_predictions: pd.DataFrame
    folds: pd.DataFrame


def run_leaf_ridge_walk_forward(
    panel: pd.DataFrame,
    model_config: RidgeExperimentConfig,
    split_config: ConditionalWalkForwardConfig,
    tree_config: LeafTreeConfig,
) -> LeafRidgeWalkForwardResult:
    """Fit one Ridge per leaf while retaining a like-for-like global comparator."""

    required = {
        "symbol",
        "sector",
        "decision_date",
        "execution_date",
        "label_end_date",
        "eligible_at_decision",
        "usable_for_training",
        model_config.target,
        model_config.realized_return,
        *model_config.features,
    }
    missing = sorted(required.difference(panel.columns))
    if missing:
        raise RidgeExperimentError(f"Panel is missing leaf-model columns: {', '.join(missing)}.")

    modeling = panel.loc[panel["eligible_at_decision"].astype(bool)].copy()
    for column in ("decision_date", "execution_date", "label_end_date"):
        modeling[column] = pd.to_datetime(modeling[column], errors="raise", utc=True)
    sizes = modeling.groupby("decision_date", observed=True).size()
    valid_dates = sizes.loc[sizes.ge(model_config.minimum_assets_per_ic)].index
    modeling = modeling.loc[modeling["decision_date"].isin(valid_dates)].copy()
    modeling = assign_balanced_tree_leaves(
        modeling,
        root_feature=tree_config.root_feature,
        child_feature=tree_config.child_feature,
    )
    transformed = _group_zscore(
        modeling,
        model_config.features,
        group_columns=("decision_date",),
        clip=model_config.cross_sectional_clip,
    )
    model_features = tuple(f"model_{feature}" for feature in model_config.features)
    modeling[list(model_features)] = transformed.to_numpy()

    calibration_frames: list[pd.DataFrame] = []
    test_frames: list[pd.DataFrame] = []
    fold_rows: list[dict[str, object]] = []
    dates = tuple(sorted(modeling["decision_date"].unique()))
    for fold, split in enumerate(conditional_walk_forward_splits(dates, split_config), start=1):
        train = _role(modeling, split.train, require_label=True)
        selection = _role(modeling, split.selection, require_label=True)
        calibration = _role(modeling, split.calibration, require_label=False)
        test = _role(modeling, split.test, require_label=False)
        _assert_boundary(train, selection, "train", "selection")
        _assert_boundary(selection, calibration, "selection", "calibration")
        _assert_boundary(calibration, test, "calibration", "test")

        global_alpha, global_ic = _select_alpha(
            train,
            selection,
            model_features,
            model_config,
            minimum_assets=model_config.minimum_assets_per_ic,
        )
        global_model = _pipeline(global_alpha, model_config.fit_intercept)
        global_model.fit(
            pd.concat([train, selection], ignore_index=True)[list(model_features)],
            pd.concat([train, selection], ignore_index=True)[model_config.target],
        )
        calibration_prediction = _prediction_base(calibration, model_config, fold)
        test_prediction = _prediction_base(test, model_config, fold)
        calibration_prediction["global_score"] = global_model.predict(
            calibration[list(model_features)]
        )
        test_prediction["global_score"] = global_model.predict(test[list(model_features)])
        fold_rows.append(
            _fold_row(fold, "global", "all", split, train, selection, global_alpha, global_ic)
        )

        calibration_prediction["leaf_score"] = np.nan
        test_prediction["leaf_score"] = np.nan
        leaves = tuple(sorted(modeling["leaf"].unique()))
        if len(leaves) != 4:
            raise RidgeExperimentError(f"Expected four tree leaves, found {len(leaves)}.")
        for leaf in leaves:
            leaf_train = train.loc[train["leaf"].eq(leaf)]
            leaf_selection = selection.loc[selection["leaf"].eq(leaf)]
            leaf_alpha, leaf_ic = _select_alpha(
                leaf_train,
                leaf_selection,
                model_features,
                model_config,
                minimum_assets=tree_config.minimum_assets_per_leaf_month,
            )
            fit = pd.concat([leaf_train, leaf_selection], ignore_index=True)
            leaf_model = _pipeline(leaf_alpha, model_config.fit_intercept)
            leaf_model.fit(fit[list(model_features)], fit[model_config.target])
            for role, prediction in (
                (calibration, calibration_prediction),
                (test, test_prediction),
            ):
                role_leaf = role.loc[role["leaf"].eq(leaf)]
                values = leaf_model.predict(role_leaf[list(model_features)])
                prediction.loc[prediction["leaf"].eq(leaf), "leaf_score"] = values
            fold_rows.append(
                _fold_row(
                    fold,
                    "leaf",
                    leaf,
                    split,
                    leaf_train,
                    leaf_selection,
                    leaf_alpha,
                    leaf_ic,
                )
            )
        for prediction in (calibration_prediction, test_prediction):
            if prediction["leaf_score"].isna().any():
                raise RidgeExperimentError("At least one observation lacks its leaf Ridge score.")
            prediction["global_score_z"] = _group_zscore(
                prediction,
                ("global_score",),
                group_columns=("decision_date",),
                clip=model_config.cross_sectional_clip,
            )["global_score"]
            prediction["leaf_score_z"] = _group_zscore(
                prediction,
                ("leaf_score",),
                group_columns=("decision_date", "leaf"),
                clip=model_config.cross_sectional_clip,
            )["leaf_score"]
        calibration_frames.append(calibration_prediction)
        test_frames.append(test_prediction)

    if not calibration_frames or not test_frames:
        raise RidgeExperimentError("No complete leaf Ridge walk-forward fold is available.")
    calibration_predictions = pd.concat(calibration_frames, ignore_index=True)
    test_predictions = pd.concat(test_frames, ignore_index=True)
    if test_predictions.duplicated(["symbol", "decision_date"]).any():
        raise RidgeExperimentError("Leaf Ridge test predictions contain duplicate keys.")
    return LeafRidgeWalkForwardResult(
        calibration_predictions=calibration_predictions.sort_values(
            ["decision_date", "symbol"], kind="stable"
        ).reset_index(drop=True),
        test_predictions=test_predictions.sort_values(
            ["decision_date", "symbol"], kind="stable"
        ).reset_index(drop=True),
        folds=pd.DataFrame(fold_rows),
    )


def _role(
    modeling: pd.DataFrame, dates: tuple[pd.Timestamp, ...], *, require_label: bool
) -> pd.DataFrame:
    mask = modeling["decision_date"].isin(dates)
    if require_label:
        mask &= modeling["usable_for_training"].astype(bool)
    return modeling.loc[mask].copy()


def _prediction_base(
    role: pd.DataFrame, config: RidgeExperimentConfig, fold: int
) -> pd.DataFrame:
    columns = [
        "symbol",
        "sector",
        "leaf",
        "decision_date",
        "execution_date",
        "label_end_date",
        config.target,
        config.realized_return,
        *config.features,
    ]
    result = role[columns].copy()
    result["fold"] = fold
    return result


def _select_alpha(
    train: pd.DataFrame,
    selection: pd.DataFrame,
    model_features: tuple[str, ...],
    config: RidgeExperimentConfig,
    *,
    minimum_assets: int,
) -> tuple[float, float]:
    if train.empty or selection.empty:
        raise RidgeExperimentError("A Ridge fitting or alpha-selection role is empty.")
    candidates: list[tuple[float, float]] = []
    for alpha in config.alpha_grid:
        model = _pipeline(alpha, config.fit_intercept)
        model.fit(train[list(model_features)], train[config.target])
        candidate = selection[["decision_date", config.target]].copy()
        candidate["score"] = model.predict(selection[list(model_features)])
        mean_ic = cross_sectional_spearman(
            candidate,
            date_column="decision_date",
            score_column="score",
            target_column=config.target,
            minimum_assets=minimum_assets,
        )["ic"].mean()
        candidates.append((float(mean_ic), float(alpha)))
    valid = [candidate for candidate in candidates if np.isfinite(candidate[0])]
    if not valid:
        raise RidgeExperimentError("Every Ridge alpha has non-finite selection IC.")
    selection_ic, selected_alpha = max(valid, key=lambda item: (item[0], -item[1]))
    return selected_alpha, selection_ic


def _pipeline(alpha: float, fit_intercept: bool) -> Pipeline:
    return Pipeline(
        [("scale", StandardScaler()), ("ridge", Ridge(alpha=alpha, fit_intercept=fit_intercept))]
    )


def _group_zscore(
    frame: pd.DataFrame,
    features: tuple[str, ...],
    *,
    group_columns: tuple[str, ...],
    clip: float,
) -> pd.DataFrame:
    grouped = frame.groupby(list(group_columns), sort=False, observed=True)
    means = grouped[list(features)].transform("mean")
    deviations = grouped[list(features)].transform(lambda values: values.std(ddof=0))
    if deviations.eq(0).any().any():
        raise RidgeExperimentError("A score or feature is constant inside a standardization group.")
    result = (frame[list(features)] - means) / deviations
    if (~np.isfinite(result)).any().any():
        raise RidgeExperimentError("Grouped standardization produced non-finite values.")
    return result.clip(-clip, clip)


def _assert_boundary(
    earlier: pd.DataFrame, later: pd.DataFrame, earlier_name: str, later_name: str
) -> None:
    if earlier.empty or later.empty:
        raise RidgeExperimentError(f"Empty temporal role: {earlier_name} or {later_name}.")
    if earlier["label_end_date"].max() >= later["decision_date"].min():
        raise RidgeExperimentError(f"{earlier_name} labels overlap the {later_name} role.")


def _fold_row(
    fold: int,
    model_scope: str,
    leaf: str,
    split: object,
    train: pd.DataFrame,
    selection: pd.DataFrame,
    alpha: float,
    selection_ic: float,
) -> dict[str, object]:
    return {
        "fold": fold,
        "model_scope": model_scope,
        "leaf": leaf,
        "train_start": min(split.train),
        "train_end": max(split.train),
        "selection_start": min(split.selection),
        "selection_end": max(split.selection),
        "calibration_start": min(split.calibration),
        "calibration_end": max(split.calibration),
        "test_start": min(split.test),
        "test_end": max(split.test),
        "train_rows": len(train),
        "selection_rows": len(selection),
        "selected_alpha": alpha,
        "selection_mean_ic": selection_ic,
    }
