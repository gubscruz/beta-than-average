from pathlib import Path

from beta_than_average.experiments.e410 import load_risk_controlled_config


def test_versioned_risk_control_configuration_is_explicit() -> None:
    config = load_risk_controlled_config(Path("configs/E410_risk_controlled.toml"))

    assert config.experiment_id == "E410_risk_controlled_global"
    assert config.maximum_absolute_weight == 0.02
    assert config.beta_column == "beta_231d_lag21"
    assert config.central_cost_bps == 10.0
