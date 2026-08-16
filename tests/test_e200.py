from pathlib import Path

import pandas as pd

from beta_than_average.experiments import e200
from beta_than_average.experiments.e200 import load_fixed_regions_config


def test_versioned_fixed_region_configuration_is_predefined() -> None:
    config = load_fixed_regions_config(Path("configs/E200_fixed_regions.toml"))

    assert config.experiment_id == "E200_fixed_regions"
    assert len(config.grids) == 2
    assert config.minimum_assets == 30
    assert config.adjustment == "holm"


def test_region_transitions_pair_consecutive_dates() -> None:
    assignments = pd.DataFrame(
        {
            "decision_date": ["2024-01-31", "2024-01-31", "2024-02-29", "2024-02-29"],
            "symbol": ["A", "B", "A", "B"],
            "region_test": ["low", "high", "high", "high"],
        }
    )

    result = e200._region_transitions(assignments, {"test": ("one", "two")})

    assert len(result) == 1
    assert result.loc[0, "common_assets"] == 2
    assert result.loc[0, "transition_rate"] == 0.5
