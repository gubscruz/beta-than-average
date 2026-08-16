from pathlib import Path

import numpy as np
import pandas as pd

from beta_than_average.experiments import e500
from beta_than_average.experiments.e500 import load_final_validation_config


def test_versioned_final_validation_configuration_is_fully_seeded() -> None:
    config = load_final_validation_config(Path("configs/E500_final_validation.toml"))

    assert config.experiment_id == "E500_final_validation"
    assert config.bootstrap_replications == 10_000
    assert config.permutation_replications == 5_000
    assert config.block_length == 6
    assert config.independent_trials == 16


def test_baseline_exposure_merge_preserves_existing_sector() -> None:
    weights = pd.DataFrame(
        {
            "symbol": ["A", "B"],
            "decision_date": ["2024-01-31", "2024-01-31"],
            "gics_sector": ["One", "Two"],
            "weight": [0.5, -0.5],
        }
    )
    panel = pd.DataFrame(
        {
            "symbol": ["A", "B"],
            "decision_date": ["2024-01-31", "2024-01-31"],
            "beta_231d_lag21": [1.0, 0.8],
        }
    )

    result = e500._baseline_exposures(weights, panel)

    assert np.isclose(result.loc[0, "beta_exposure"], 0.1)
    assert result.loc[0, "maximum_absolute_sector_exposure"] == 0.5
