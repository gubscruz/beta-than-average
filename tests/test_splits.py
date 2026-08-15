import pandas as pd

from beta_than_average.splits import WalkForwardConfig, walk_forward_splits


def _monthly_dates(periods: int) -> pd.DatetimeIndex:
    return pd.date_range("2020-01-31", periods=periods, freq="ME", tz="UTC")


def test_expanding_walk_forward_respects_embargo_and_roles() -> None:
    config = WalkForwardConfig(
        train_periods=6,
        validation_periods=2,
        test_periods=2,
        embargo_periods=1,
    )

    splits = list(walk_forward_splits(_monthly_dates(16), config))

    assert len(splits) == 3
    first = splits[0]
    assert len(first.train) == 6
    assert len(first.validation) == 2
    assert len(first.test) == 2
    assert first.validation[0] > first.train[-1]
    assert first.test[0] > first.validation[-1]
    assert _monthly_dates(16)[6] not in first.validation
    assert _monthly_dates(16)[9] not in first.test
    assert len(splits[1].train) == 8


def test_rolling_walk_forward_keeps_fixed_training_length() -> None:
    config = WalkForwardConfig(
        train_periods=5,
        validation_periods=2,
        test_periods=1,
        step_periods=1,
        expanding=False,
    )

    splits = list(walk_forward_splits(_monthly_dates(10), config))

    assert len(splits) == 3
    assert all(len(split.train) == 5 for split in splits)
    assert splits[1].train[0] > splits[0].train[0]


def test_dates_are_deduplicated_before_splitting() -> None:
    dates = list(_monthly_dates(8))
    dates.append(dates[0])
    config = WalkForwardConfig(train_periods=4, validation_periods=2, test_periods=2)

    split = next(walk_forward_splits(reversed(dates), config))

    assert len(split.train) + len(split.validation) + len(split.test) == 8
