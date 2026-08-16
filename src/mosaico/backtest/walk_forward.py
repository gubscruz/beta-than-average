from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import pandas as pd

from mosaico.config.schemas import WalkForwardConfig
from mosaico.data.contracts import PointInTimeContract


@dataclass(frozen=True)
class WalkForwardFold:
    fold_id: int
    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame


class WalkForwardSplitter:
    """Monthly splitter with a one-period label-realization embargo."""

    def __init__(self, config: WalkForwardConfig) -> None:
        self.config = config

    def split(self, panel: pd.DataFrame) -> Iterator[WalkForwardFold]:
        dates = pd.DatetimeIndex(sorted(pd.to_datetime(panel["decision_date"]).unique()))
        first_test = self.config.train_months + self.config.validation_months + 2
        fold_id = 0
        for test_index in range(first_test, len(dates), self.config.step_months):
            validation_start = test_index - self.config.validation_months - 1
            validation_end = test_index - 1
            train_end = validation_start - 1
            train_start = 0 if self.config.expanding_train else train_end - self.config.train_months
            if train_start < 0:
                continue

            train_dates = dates[train_start:train_end]
            validation_dates = dates[validation_start:validation_end]
            test_dates = dates[test_index : test_index + self.config.test_months]
            if len(test_dates) < self.config.test_months:
                break

            train = panel.loc[panel["decision_date"].isin(train_dates)].copy()
            validation = panel.loc[panel["decision_date"].isin(validation_dates)].copy()
            test = panel.loc[panel["decision_date"].isin(test_dates)].copy()
            PointInTimeContract.validate_training_cutoff(train, validation_dates[0])
            PointInTimeContract.validate_training_cutoff(validation, test_dates[0])
            yield WalkForwardFold(fold_id, train, validation, test)
            fold_id += 1
