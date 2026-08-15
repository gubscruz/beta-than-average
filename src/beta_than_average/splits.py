"""Deterministic walk-forward windows with explicit embargo periods."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class WalkForwardConfig:
    train_periods: int
    validation_periods: int
    test_periods: int
    step_periods: int | None = None
    embargo_periods: int = 0
    expanding: bool = True

    def __post_init__(self) -> None:
        positive = {
            "train_periods": self.train_periods,
            "validation_periods": self.validation_periods,
            "test_periods": self.test_periods,
        }
        if self.step_periods is not None:
            positive["step_periods"] = self.step_periods
        invalid = [name for name, value in positive.items() if value <= 0]
        if invalid:
            raise ValueError(f"Periods must be positive: {', '.join(invalid)}.")
        if self.embargo_periods < 0:
            raise ValueError("embargo_periods must be non-negative.")

    @property
    def effective_step_periods(self) -> int:
        return self.test_periods if self.step_periods is None else self.step_periods


@dataclass(frozen=True)
class WalkForwardSplit:
    train: tuple[pd.Timestamp, ...]
    validation: tuple[pd.Timestamp, ...]
    test: tuple[pd.Timestamp, ...]


def walk_forward_splits(
    dates: Iterable[object], config: WalkForwardConfig
) -> Iterator[WalkForwardSplit]:
    """Yield chronological train/validation/test date windows.

    Embargo dates are excluded between train-validation and validation-test. For an
    expanding configuration, only the start of the training window remains fixed.
    """

    unique_dates = tuple(sorted(pd.DatetimeIndex(pd.to_datetime(list(dates), utc=True)).unique()))
    if not unique_dates:
        return

    offset = 0
    total_after_train = (
        config.embargo_periods
        + config.validation_periods
        + config.embargo_periods
        + config.test_periods
    )

    while True:
        train_start = 0 if config.expanding else offset
        train_end = offset + config.train_periods
        test_end = train_end + total_after_train
        if test_end > len(unique_dates):
            return

        validation_start = train_end + config.embargo_periods
        validation_end = validation_start + config.validation_periods
        test_start = validation_end + config.embargo_periods

        yield WalkForwardSplit(
            train=unique_dates[train_start:train_end],
            validation=unique_dates[validation_start:validation_end],
            test=unique_dates[test_start:test_end],
        )
        offset += config.effective_step_periods
