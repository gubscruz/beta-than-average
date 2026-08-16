from __future__ import annotations

import numpy as np
import pandas as pd

from mosaico.config.schemas import (
    PortfolioExperimentConfig,
    load_portfolio_experiment_config,
)
from mosaico.models.tree_backtest import ShallowTreeBacktester
from mosaico.portfolio.construction import PortfolioConstructionBacktester
from mosaico.portfolio.risk import PointInTimeCovarianceEstimator


def test_e400_e420_configuration_is_frozen() -> None:
    config = load_portfolio_experiment_config(
        "configs/E400_420_portfolio_construction.yaml"
    )
    settings = config.portfolio_construction
    assert config.tree_experiment.experiment_id == "E300_shallow_tree"
    assert settings.primary_cost_scenario == "base"
    assert settings.turnover_limit_levels == (2.5, 3.0, 4.0)
    assert [scenario.name for scenario in settings.cost_scenarios] == [
        "optimistic",
        "base",
        "stressed",
        "severe",
    ]


def test_covariance_cannot_use_labels_unknown_at_decision(
    synthetic_model_panel: pd.DataFrame,
) -> None:
    estimator = PointInTimeCovarianceEstimator(12, 6, 0.0001)
    decision_date = pd.Timestamp(synthetic_model_panel["decision_date"].iloc[-121])
    assets = sorted(synthetic_model_panel["asset"].unique())[:8]
    original = estimator.estimate(synthetic_model_panel, decision_date, assets)

    modified = synthetic_model_panel.copy()
    unknown = pd.to_datetime(modified["label_end_date"]) > decision_date
    modified.loc[unknown, "realized_return"] = np.linspace(
        -100.0, 100.0, int(unknown.sum())
    )
    changed = estimator.estimate(modified, decision_date, assets)
    pd.testing.assert_frame_equal(original.matrix, changed.matrix)
    assert original.history_end is None or original.history_end < decision_date


def test_portfolio_layers_preserve_financial_neutrality_and_cost_ablation(
    portfolio_experiment_config: PortfolioExperimentConfig,
    synthetic_model_panel: pd.DataFrame,
) -> None:
    tree_result = ShallowTreeBacktester(
        portfolio_experiment_config.tree_experiment
    ).run(synthetic_model_panel)
    result = PortfolioConstructionBacktester(portfolio_experiment_config).run(
        synthetic_model_panel, tree_result
    )
    assert set(result.cost_sensitivity["scenario"]) == {
        "optimistic",
        "base",
        "stressed",
        "severe",
    }
    assert not result.monthly_returns.empty
    for strategy in ("alpha_equal_weight", "risk_controlled", "optimized"):
        assert np.allclose(
            result.monthly_returns[f"{strategy}_net_exposure"].to_numpy(), 0.0
        )
        assert (
            result.monthly_returns[f"{strategy}_gross_exposure"]
            <= portfolio_experiment_config.portfolio_construction.gross_exposure + 1e-6
        ).all()
    for strategy in ("risk_controlled", "optimized"):
        assert np.allclose(
            result.monthly_returns[f"{strategy}_beta_exposure"].to_numpy(),
            0.0,
            atol=1e-10,
        )
        assert (
            result.monthly_returns[f"{strategy}_market_hedge"].abs()
            <= portfolio_experiment_config.portfolio_construction.maximum_market_hedge
            + 1e-6
        ).all()
    assert (~result.selection_audit["short_availability_verified"]).all()
    assert (~result.selection_audit["sector_neutrality_applied"]).all()


def test_current_test_returns_do_not_change_current_portfolio_weights(
    portfolio_experiment_config: PortfolioExperimentConfig,
    synthetic_model_panel: pd.DataFrame,
) -> None:
    tree_result = ShallowTreeBacktester(
        portfolio_experiment_config.tree_experiment
    ).run(synthetic_model_panel)
    original = PortfolioConstructionBacktester(portfolio_experiment_config).run(
        synthetic_model_panel, tree_result
    )
    last_date = pd.Timestamp(tree_result.test_predictions["decision_date"].max())
    modified_panel = synthetic_model_panel.copy()
    current = pd.to_datetime(modified_panel["decision_date"]) == last_date
    modified_panel.loc[current, "realized_return"] = np.linspace(
        50.0, -50.0, int(current.sum())
    )
    changed = PortfolioConstructionBacktester(portfolio_experiment_config).run(
        modified_panel, tree_result
    )
    columns = ["asset", "weight", "strategy"]
    original_last = (
        original.weights.loc[original.weights["decision_date"] == last_date, columns]
        .sort_values(["strategy", "asset"])
        .reset_index(drop=True)
    )
    changed_last = (
        changed.weights.loc[changed.weights["decision_date"] == last_date, columns]
        .sort_values(["strategy", "asset"])
        .reset_index(drop=True)
    )
    pd.testing.assert_frame_equal(original_last, changed_last, atol=1e-8, rtol=1e-8)
