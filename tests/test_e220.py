from pathlib import Path

from beta_than_average.experiments.e220 import load_leaf_confidence_config


def test_e220_configuration_freezes_leaf_ridge_and_icir_roles() -> None:
    config = load_leaf_confidence_config(Path("configs/E220_leaf_ridge_confidence.toml"))

    assert config.experiment_id == "E220_leaf_ridge_confidence"
    assert config.split.selection_periods == 11
    assert config.split.calibration_periods == 12
    assert config.expected_leaf_count == 4
    assert config.tree.minimum_assets_per_leaf_month == 8
    assert config.strategies == (
        "nested_global",
        "leaf_ridge",
        "leaf_ridge_confidence",
    )
