from pathlib import Path

from beta_than_average.experiments.e210 import load_fixed_confidence_config


def test_versioned_fixed_confidence_configuration_separates_roles() -> None:
    config = load_fixed_confidence_config(Path("configs/E210_fixed_regions_shrinkage.toml"))

    assert config.experiment_id == "E210_fixed_regions_shrinkage"
    assert config.split.selection_periods == 11
    assert config.split.calibration_periods == 12
    assert config.reference_strategy == "nested_global"
    assert len(config.strategies) == 5
