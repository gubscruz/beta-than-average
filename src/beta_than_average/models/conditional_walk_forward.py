"""Ridge walk-forward with independent score selection, confidence calibration and test."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from beta_than_average.models.ridge_walk_forward import (
    RidgeExperimentConfig,
    RidgeExperimentError,
)
from beta_than_average.validation.metrics import cross_sectional_spearman


@dataclass(frozen=True)
class ConditionalWalkForwardConfig:
    train_periods: int
    selection_periods: int
    calibration_periods: int
    test_periods: int
    step_periods: int
    embargo_periods: int = 1
    expanding: bool = True

    def __post_init__(self) -> None:
        values = (
            self.train_periods,
            self.selection_periods,
            self.calibration_periods,
            self.test_periods,
            self.step_periods,
        )
        if any(value <= 0 for value in values):
            raise ValueError("All conditional walk-forward role lengths must be positive.")
        if self.embargo_periods < 1:
            raise ValueError("Conditional walk-forward requires at least one embargo period.")


@dataclass(frozen=True)
class ConditionalSplit:
    train: tuple[pd.Timestamp, ...]
    selection: tuple[pd.Timestamp, ...]
    calibration: tuple[pd.Timestamp, ...]
    test: tuple[pd.Timestamp, ...]


@dataclass(frozen=True)
class ConditionalWalkForwardResult:
    calibration_predictions: pd.DataFrame
    test_predictions: pd.DataFrame
    folds: pd.DataFrame


def conditional_walk_forward_splits(
    dates: Iterable[object], config: ConditionalWalkForwardConfig
) -> Iterator[ConditionalSplit]:
    """Yield four-role chronological splits with an embargo before every later role."""

    unique_dates = tuple(sorted(pd.DatetimeIndex(pd.to_datetime(list(dates), utc=True)).unique()))
    offset = 0
    while True:
        train_start = 0 if config.expanding else offset
        train_end = offset + config.train_periods
        selection_start = train_end + config.embargo_periods
        selection_end = selection_start + config.selection_periods
        calibration_start = selection_end + config.embargo_periods
        calibration_end = calibration_start + config.calibration_periods
        test_start = calibration_end + config.embargo_periods
        test_end = test_start + config.test_periods
        if test_end > len(unique_dates):
            return
        yield ConditionalSplit(
            train=unique_dates[train_start:train_end],
            selection=unique_dates[selection_start:selection_end],
            calibration=unique_dates[calibration_start:calibration_end],
            test=unique_dates[test_start:test_end],
        )
        offset += config.step_periods


def run_conditional_ridge_walk_forward(
    panel: pd.DataFrame,
    model_config: RidgeExperimentConfig,
    split_config: ConditionalWalkForwardConfig,
) -> ConditionalWalkForwardResult:
    """Fit scores without ever using confidence-calibration or test labels."""

    required = {
        "symbol",
        "gics_sector",
        "decision_date",
        "execution_date",
        "label_end_date",
        "usable_for_training",
        model_config.target,
        model_config.realized_return,
        *model_config.features,
    }
    missing = sorted(required.difference(panel.columns))
    if missing:
        raise RidgeExperimentError(f"Panel is missing conditional columns: {', '.join(missing)}.")
    usable = panel.loc[panel["usable_for_training"].astype(bool)].copy()
    for column in ("decision_date", "execution_date", "label_end_date"):
        usable[column] = pd.to_datetime(usable[column], errors="raise", utc=True)
    transformed = _cross_sectional_zscore(
        usable, model_config.features, model_config.cross_sectional_clip
    )
    model_features = tuple(f"model_{feature}" for feature in model_config.features)
    usable[list(model_features)] = transformed.to_numpy()

    calibration_frames: list[pd.DataFrame] = []
    test_frames: list[pd.DataFrame] = []
    fold_rows: list[dict[str, object]] = []
    dates = tuple(sorted(usable["decision_date"].unique()))
    for fold, split in enumerate(
        conditional_walk_forward_splits(dates, split_config), start=1
    ):
        train = usable.loc[usable["decision_date"].isin(split.train)]
        selection = usable.loc[usable["decision_date"].isin(split.selection)]
        calibration = usable.loc[usable["decision_date"].isin(split.calibration)]
        test = usable.loc[usable["decision_date"].isin(split.test)]
        _assert_boundary(train, selection, "train", "selection")
        _assert_boundary(selection, calibration, "selection", "calibration")
        _assert_boundary(calibration, test, "calibration", "test")
        selected_alpha, selection_ic = _select_alpha(
            train, selection, model_features, model_config
        )
        score_fit = pd.concat([train, selection], ignore_index=True)
        model = _pipeline(selected_alpha, model_config.fit_intercept)
        model.fit(score_fit[list(model_features)], score_fit[model_config.target])
        calibration_frames.append(
            _predict_role(calibration, model, model_features, model_config, fold, selected_alpha)
        )
        test_frames.append(
            _predict_role(test, model, model_features, model_config, fold, selected_alpha)
        )
        fold_rows.append(
            {
                "fold": fold,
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
                "calibration_rows": len(calibration),
                "test_rows": len(test),
                "selected_alpha": selected_alpha,
                "selection_mean_ic": selection_ic,
            }
        )
    if not calibration_frames or not test_frames:
        raise RidgeExperimentError("No complete conditional walk-forward fold is available.")
    calibration_predictions = pd.concat(calibration_frames, ignore_index=True)
    test_predictions = pd.concat(test_frames, ignore_index=True)
    if test_predictions.duplicated(["symbol", "decision_date"]).any():
        raise RidgeExperimentError("Conditional test predictions contain duplicate keys.")
    return ConditionalWalkForwardResult(
        calibration_predictions=calibration_predictions,
        test_predictions=test_predictions,
        folds=pd.DataFrame(fold_rows),
    )


def _predict_role(
    role: pd.DataFrame,
    model: Pipeline,
    model_features: tuple[str, ...],
    config: RidgeExperimentConfig,
    fold: int,
    alpha: float,
) -> pd.DataFrame:
    columns = [
        "symbol",
        "gics_sector",
        "decision_date",
        "execution_date",
        "label_end_date",
        config.target,
        config.realized_return,
        *config.features,
    ]
    predictions = role[columns].copy()
    predictions["score"] = model.predict(role[list(model_features)])
    predictions["score_z"] = _cross_sectional_zscore(predictions, ("score",), 5.0)["score"]
    predictions["fold"] = fold
    predictions["selected_alpha"] = alpha
    return predictions


def _select_alpha(
    train: pd.DataFrame,
    selection: pd.DataFrame,
    features: tuple[str, ...],
    config: RidgeExperimentConfig,
) -> tuple[float, float]:
    candidates: list[tuple[float, float]] = []
    for alpha in config.alpha_grid:
        model = _pipeline(alpha, config.fit_intercept)
        model.fit(train[list(features)], train[config.target])
        candidate = selection[["decision_date", config.target]].copy()
        candidate["score"] = model.predict(selection[list(features)])
        mean_ic = cross_sectional_spearman(
            candidate,
            date_column="decision_date",
            score_column="score",
            target_column=config.target,
            minimum_assets=config.minimum_assets_per_ic,
        )["ic"].mean()
        candidates.append((float(mean_ic), alpha))
    valid = [candidate for candidate in candidates if np.isfinite(candidate[0])]
    if not valid:
        raise RidgeExperimentError("Every conditional alpha has non-finite selection IC.")
    selection_ic, selected_alpha = max(valid, key=lambda item: (item[0], -item[1]))
    return selected_alpha, selection_ic


def _pipeline(alpha: float, fit_intercept: bool) -> Pipeline:
    return Pipeline(
        [("scale", StandardScaler()), ("ridge", Ridge(alpha=alpha, fit_intercept=fit_intercept))]
    )


def _cross_sectional_zscore(
    frame: pd.DataFrame, features: tuple[str, ...], clip: float
) -> pd.DataFrame:
    grouped = frame.groupby("decision_date", sort=False, observed=True)
    means = grouped[list(features)].transform("mean")
    deviations = grouped[list(features)].transform(lambda values: values.std(ddof=0))
    if deviations.eq(0).any().any():
        raise RidgeExperimentError("Conditional feature is constant within a cross section.")
    result = (frame[list(features)] - means) / deviations
    if (~np.isfinite(result)).any().any():
        raise RidgeExperimentError("Conditional preprocessing produced non-finite values.")
    return result.clip(-clip, clip)


def _assert_boundary(
    earlier: pd.DataFrame, later: pd.DataFrame, earlier_name: str, later_name: str
) -> None:
    if earlier.empty or later.empty:
        raise RidgeExperimentError(f"Empty conditional role: {earlier_name} or {later_name}.")
    if earlier["label_end_date"].max() >= later["decision_date"].min():
        raise RidgeExperimentError(
            f"Conditional {earlier_name} labels overlap the {later_name} role."
        )
