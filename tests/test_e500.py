from pathlib import Path

from beta_than_average.experiments.e500 import load_final_validation_config


def test_versioned_final_validation_configuration_is_fully_seeded() -> None:
    config = load_final_validation_config(Path("configs/E500_final_validation.toml"))

    assert config.experiment_id == "E500_final_validation"
    assert config.bootstrap_replications == 10_000
    assert config.permutation_replications == 5_000
    assert config.block_length == 6
    assert config.independent_trials == 16
