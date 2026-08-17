import tomllib
from pathlib import Path


def test_experiment_registry_covers_planned_sequence() -> None:
    with Path("configs/experiment_registry.toml").open("rb") as file:
        registry = tomllib.load(file)

    experiments = {item["id"]: item for item in registry["experiments"]}
    expected = {
        "E000_contract",
        "E001_b3_calendar_amendment",
        "E100_ridge_global",
        "E110_ridge_ablation",
        "E200_fixed_regions",
        "E210_fixed_regions_shrinkage",
        "E220_leaf_ridge_confidence",
        "E410_risk_controlled_global",
        "E500_final_validation",
        "E520_conditional_validation",
        "E560_adversarial_review",
        "E570_conditional_adversarial_review",
    }
    assert set(experiments) == expected
    assert experiments["E200_fixed_regions"]["status"] == "deferred"
    assert experiments["E410_risk_controlled_global"]["status"] == "deferred"
    assert experiments["E500_final_validation"]["status"] == "completed"
    assert experiments["E560_adversarial_review"]["status"] == "completed"


def test_completed_experiments_point_to_existing_snapshots() -> None:
    with Path("configs/experiment_registry.toml").open("rb") as file:
        registry = tomllib.load(file)

    for experiment in registry["experiments"]:
        assert Path(experiment["source"]).exists(), experiment["id"]


def test_multiple_testing_registry_matches_dsr_assumption() -> None:
    with Path("configs/multiple_testing_registry.toml").open("rb") as file:
        registry = tomllib.load(file)
    with Path("configs/E500_final_validation.toml").open("rb") as file:
        e500 = tomllib.load(file)

    paths = registry["paths"]
    assert len(paths) == registry["registry"]["path_count"]
    assert [path["number"] for path in paths] == list(range(1, 10))
    assert e500["deflated_sharpe"]["independent_trials_assumed"] == len(paths)

    with Path("configs/E110_ridge_ablation.toml").open("rb") as file:
        e110_variants = set(tomllib.load(file)["variants"])
    registered = {(path["experiment"], path["variant"]) for path in paths}
    assert e110_variants <= {
        variant for experiment, variant in registered if experiment.startswith("E1")
    }
