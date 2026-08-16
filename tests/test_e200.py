from pathlib import Path

from beta_than_average.experiments.e200 import load_fixed_regions_config


def test_versioned_fixed_region_configuration_is_predefined() -> None:
    config = load_fixed_regions_config(Path("configs/E200_fixed_regions.toml"))

    assert config.experiment_id == "E200_fixed_regions"
    assert len(config.grids) == 2
    assert config.minimum_assets == 30
    assert config.adjustment == "holm"
