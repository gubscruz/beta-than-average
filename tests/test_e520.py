from pathlib import Path

import pandas as pd

from beta_than_average.experiments.e500 import (
    _eligible_scores,
    load_final_validation_config,
)


def test_e520_configuration_freezes_positive_confidence_universe() -> None:
    config = load_final_validation_config(Path("configs/E520_conditional_validation.toml"))

    assert config.experiment_id == "E520_conditional_validation"
    assert config.primary_strategy == "leaf_ridge_confidence"
    assert config.eligibility_column == "confidence"
    assert config.independent_trials == 11


def test_conditional_validation_excludes_zero_confidence_scores() -> None:
    config = load_final_validation_config(Path("configs/E520_conditional_validation.toml"))
    scores = pd.DataFrame({"confidence": [0.0, 0.2, 1.0], "score": [1.0, 2.0, 3.0]})

    eligible = _eligible_scores(scores, config)

    assert eligible["score"].tolist() == [2.0, 3.0]
