from pathlib import Path

from beta_than_average.experiments.e110 import load_ablation_config


def test_versioned_ablation_configuration_is_complete() -> None:
    config = load_ablation_config(Path("configs/E110_ridge_ablation.toml"))

    assert config.experiment_id == "E110_ridge_ablation"
    assert config.reference_variant == "full"
    assert len(config.variants) == 9
    assert config.variants["full"] == (
        "log_median_dollar_volume_20d",
        "volatility_63d",
        "momentum_12_1",
        "residual_momentum_12_1",
    )
    assert config.adjustment == "holm"
