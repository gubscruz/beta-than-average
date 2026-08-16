"""Global Ridge baseline with nested temporal validation and untouched test folds."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from beta_than_average.splits import WalkForwardConfig, walk_forward_splits
from beta_than_average.validation.metrics import cross_sectional_spearman


class RidgeExperimentError(ValueError):
    """Raised when the Ridge experiment would violate its frozen protocol."""


@dataclass(frozen=True)
class RidgeExperimentConfig:
    experiment_id: str
    status: str
    features: tuple[str, ...]
    target: str
    realized_return: str
    alpha_grid: tuple[float, ...]
    fit_intercept: bool
    cross_sectional_clip: float
    train_periods: int
    validation_periods: int
    test_periods: int
    step_periods: int
    embargo_periods: int
    expanding: bool
    minimum_assets_per_ic: int
    tail_fraction: float
    gross_exposure: float
    cost_bps: tuple[float, ...]
    central_cost_bps: float

    def __post_init__(self) -> None:
        if not self.features:
            raise ValueError("At least one feature is required.")
        if not self.alpha_grid or any(alpha <= 0 for alpha in self.alpha_grid):
            raise ValueError("Ridge alpha grid must contain positive values.")
        if self.cross_sectional_clip <= 0:
            raise ValueError("cross_sectional_clip must be positive.")
        if self.central_cost_bps not in self.cost_bps:
            raise ValueError("central_cost_bps must be one of cost_bps.")

    @property
    def split_config(self) -> WalkForwardConfig:
        return WalkForwardConfig(
            train_periods=self.train_periods,
            validation_periods=self.validation_periods,
            test_periods=self.test_periods,
            step_periods=self.step_periods,
            embargo_periods=self.embargo_periods,
            expanding=self.expanding,
        )


@dataclass(frozen=True)
class RidgeWalkForwardResult:
    predictions: pd.DataFrame
    folds: pd.DataFrame
    test_ic: pd.DataFrame


def load_ridge_experiment_config(path: Path) -> RidgeExperimentConfig:
    with path.open("rb") as file:
        data = tomllib.load(file)
    required_sections = {"experiment", "model", "preprocessing", "walk_forward", "portfolio"}
    missing = sorted(required_sections.difference(data))
    if missing:
        raise RidgeExperimentError(f"Missing Ridge config sections: {', '.join(missing)}.")

    preprocessing = data["preprocessing"]
    if not preprocessing.get("cross_sectional_zscore"):
        raise RidgeExperimentError("E100 requires cross-sectional z-scoring.")
    if not preprocessing.get("pooled_standard_scaler"):
        raise RidgeExperimentError("E100 requires the pooled training StandardScaler.")

    experiment = data["experiment"]
    model = data["model"]
    walk_forward = data["walk_forward"]
    portfolio = data["portfolio"]
    return RidgeExperimentConfig(
        experiment_id=str(experiment["id"]),
        status=str(experiment["status"]),
        features=tuple(model["features"]),
        target=str(model["target"]),
        realized_return=str(model["realized_return"]),
        alpha_grid=tuple(float(value) for value in model["alpha_grid"]),
        fit_intercept=bool(model["fit_intercept"]),
        cross_sectional_clip=float(preprocessing["cross_sectional_clip"]),
        train_periods=int(walk_forward["training_periods"]),
        validation_periods=int(walk_forward["validation_periods"]),
        test_periods=int(walk_forward["test_periods"]),
        step_periods=int(walk_forward["step_periods"]),
        embargo_periods=int(walk_forward["embargo_periods"]),
        expanding=bool(walk_forward["expanding"]),
        minimum_assets_per_ic=int(walk_forward["minimum_assets_per_ic"]),
        tail_fraction=float(portfolio["tail_fraction"]),
        gross_exposure=float(portfolio["gross_exposure"]),
        cost_bps=tuple(float(value) for value in portfolio["cost_bps"]),
        central_cost_bps=float(portfolio["central_cost_bps"]),
    )


def run_ridge_walk_forward(
    panel: pd.DataFrame, config: RidgeExperimentConfig
) -> RidgeWalkForwardResult:
    """Select alpha on validation only and predict each test observation exactly once."""

    required = {
        "symbol",
        "decision_date",
        "execution_date",
        "label_end_date",
        "sector",
        "eligible_at_decision",
        "label_available",
        "usable_for_training",
        config.target,
        config.realized_return,
        *config.features,
    }
    missing = sorted(required.difference(panel.columns))
    if missing:
        raise RidgeExperimentError(f"Panel is missing columns: {', '.join(missing)}.")

    modeling = panel.loc[panel["eligible_at_decision"].astype(bool)].copy()
    cross_section_sizes = modeling.groupby("decision_date", observed=True).size()
    valid_dates = cross_section_sizes.loc[
        cross_section_sizes.ge(config.minimum_assets_per_ic)
    ].index
    modeling = modeling.loc[modeling["decision_date"].isin(valid_dates)].copy()
    for column in ("decision_date", "execution_date", "label_end_date"):
        modeling[column] = pd.to_datetime(modeling[column], errors="raise", utc=True)
    if modeling.empty:
        raise RidgeExperimentError("Panel contains no eligible cross sections.")

    transformed_features = _cross_sectional_zscore(
        modeling, config.features, clip=config.cross_sectional_clip
    )
    feature_columns = tuple(f"model_{feature}" for feature in config.features)
    modeling[list(feature_columns)] = transformed_features.to_numpy()

    dates = tuple(sorted(modeling["decision_date"].unique()))
    predictions: list[pd.DataFrame] = []
    fold_rows: list[dict[str, object]] = []
    for fold_index, split in enumerate(walk_forward_splits(dates, config.split_config), start=1):
        train = modeling.loc[
            modeling["decision_date"].isin(split.train)
            & modeling["usable_for_training"].astype(bool)
        ]
        validation = modeling.loc[
            modeling["decision_date"].isin(split.validation)
            & modeling["usable_for_training"].astype(bool)
        ]
        test = modeling.loc[modeling["decision_date"].isin(split.test)]
        _assert_role_boundary(train, validation["decision_date"].min(), "train", "validation")
        _assert_role_boundary(validation, test["decision_date"].min(), "validation", "test")

        selected_alpha, validation_ic = _select_alpha(train, validation, feature_columns, config)
        refit = pd.concat([train, validation], ignore_index=True)
        model = _ridge_pipeline(selected_alpha, config.fit_intercept)
        model.fit(refit[list(feature_columns)], refit[config.target])

        fold_predictions = test[
            [
                "symbol",
                "decision_date",
                "execution_date",
                "label_end_date",
                "sector",
                config.target,
                config.realized_return,
            ]
        ].copy()
        fold_predictions["score"] = model.predict(test[list(feature_columns)])
        fold_predictions["fold"] = fold_index
        fold_predictions["selected_alpha"] = selected_alpha
        predictions.append(fold_predictions)
        fold_rows.append(
            {
                "fold": fold_index,
                "train_start": min(split.train),
                "train_end": max(split.train),
                "validation_start": min(split.validation),
                "validation_end": max(split.validation),
                "test_start": min(split.test),
                "test_end": max(split.test),
                "train_rows": len(train),
                "validation_rows": len(validation),
                "test_rows": len(test),
                "selected_alpha": selected_alpha,
                "validation_mean_ic": validation_ic,
            }
        )

    if not predictions:
        raise RidgeExperimentError("No complete walk-forward split fits the available dates.")
    prediction_frame = pd.concat(predictions, ignore_index=True)
    if prediction_frame.duplicated(["symbol", "decision_date"]).any():
        raise RidgeExperimentError("Test predictions contain duplicate symbol-date keys.")
    prediction_frame["score_z"] = _cross_sectional_zscore(
        prediction_frame, ("score",), clip=config.cross_sectional_clip
    )["score"]
    test_ic = cross_sectional_spearman(
        prediction_frame,
        date_column="decision_date",
        score_column="score",
        target_column=config.target,
        minimum_assets=config.minimum_assets_per_ic,
    )
    return RidgeWalkForwardResult(
        predictions=prediction_frame.sort_values(
            ["decision_date", "symbol"], kind="stable"
        ).reset_index(drop=True),
        folds=pd.DataFrame(fold_rows),
        test_ic=test_ic,
    )


def _select_alpha(
    train: pd.DataFrame,
    validation: pd.DataFrame,
    feature_columns: tuple[str, ...],
    config: RidgeExperimentConfig,
) -> tuple[float, float]:
    candidates: list[tuple[float, float]] = []
    for alpha in config.alpha_grid:
        model = _ridge_pipeline(alpha, config.fit_intercept)
        model.fit(train[list(feature_columns)], train[config.target])
        validation_predictions = validation[["decision_date", config.target]].copy()
        validation_predictions["score"] = model.predict(validation[list(feature_columns)])
        ic = cross_sectional_spearman(
            validation_predictions,
            date_column="decision_date",
            score_column="score",
            target_column=config.target,
            minimum_assets=config.minimum_assets_per_ic,
        )["ic"].mean()
        candidates.append((float(ic), alpha))
    valid = [candidate for candidate in candidates if np.isfinite(candidate[0])]
    if not valid:
        raise RidgeExperimentError("All validation IC values are non-finite.")
    validation_ic, selected_alpha = max(valid, key=lambda candidate: (candidate[0], -candidate[1]))
    return selected_alpha, validation_ic


def _ridge_pipeline(alpha: float, fit_intercept: bool) -> Pipeline:
    return Pipeline(
        [
            ("scale", StandardScaler()),
            ("ridge", Ridge(alpha=alpha, fit_intercept=fit_intercept)),
        ]
    )


def _cross_sectional_zscore(
    frame: pd.DataFrame, features: tuple[str, ...], *, clip: float
) -> pd.DataFrame:
    grouped = frame.groupby("decision_date", sort=False, observed=True)
    means = grouped[list(features)].transform("mean")
    standard_deviations = grouped[list(features)].transform(lambda values: values.std(ddof=0))
    if standard_deviations.eq(0).any().any():
        raise RidgeExperimentError("A feature is constant within at least one cross section.")
    transformed = (frame[list(features)] - means) / standard_deviations
    if (~np.isfinite(transformed)).any().any():
        raise RidgeExperimentError("Cross-sectional preprocessing produced non-finite values.")
    return transformed.clip(-clip, clip)


def _assert_role_boundary(
    earlier: pd.DataFrame, later_start: pd.Timestamp, earlier_name: str, later_name: str
) -> None:
    if earlier.empty:
        raise RidgeExperimentError(f"{earlier_name} role is empty.")
    if pd.isna(later_start):
        raise RidgeExperimentError(f"{later_name} role is empty.")
    if earlier["label_end_date"].max() >= later_start:
        raise RidgeExperimentError(
            f"{earlier_name} labels overlap the first {later_name} decision."
        )
