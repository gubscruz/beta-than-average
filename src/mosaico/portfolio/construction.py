from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
from scipy.optimize import OptimizeResult, minimize
from scipy.stats import spearmanr

from mosaico.config.schemas import (
    CostScenarioConfig,
    PortfolioExperimentConfig,
)
from mosaico.portfolio.risk import PointInTimeCovarianceEstimator

if TYPE_CHECKING:
    from mosaico.models.tree_backtest import ShallowTreeBacktestResult


@dataclass(frozen=True)
class OptimizationOutcome:
    weights: pd.Series
    status: str
    success: bool
    beta_tolerance_used: float | None
    turnover_limit_used: float | None
    leaf_limit_used: float | None
    objective_value: float | None


@dataclass(frozen=True)
class PortfolioConstructionResult:
    weights: pd.DataFrame
    monthly_returns: pd.DataFrame
    cost_sensitivity: pd.DataFrame
    selection_audit: pd.DataFrame
    covariance_diagnostics: pd.DataFrame
    constraint_summary: pd.DataFrame


class AlphaTailSelector:
    """Freeze eligible leaves, then select disjoint alpha tails."""

    def __init__(
        self,
        tail_fraction: float,
        minimum_holdings_per_side: int,
        minimum_liquidity_zscore: float,
    ) -> None:
        self.tail_fraction = tail_fraction
        self.minimum_holdings_per_side = minimum_holdings_per_side
        self.minimum_liquidity_zscore = minimum_liquidity_zscore

    def select(self, predictions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        finite = predictions.replace([np.inf, -np.inf], np.nan).dropna(
            subset=[
                "alpha",
                "beta_252d",
                "log_median_traded_value_63d",
                "realized_return",
            ]
        )
        eligible = finite.loc[
            finite["eligible"].astype(bool)
            & (finite["confidence"].astype(float) > 0.0)
            & (
                finite["log_median_traded_value_63d"].astype(float)
                >= self.minimum_liquidity_zscore
            )
        ].copy()
        eligible = eligible.sort_values(["alpha", "asset"])
        holdings = max(
            self.minimum_holdings_per_side,
            int(np.ceil(len(eligible) * self.tail_fraction)),
        )
        if len(eligible) < 2 * holdings:
            return eligible, pd.DataFrame(columns=[*eligible.columns, "side"])
        short = eligible.head(holdings).assign(side="short")
        long = eligible.tail(holdings).assign(side="long")
        return eligible, pd.concat([short, long], ignore_index=True)


class InstitutionalCostModel:
    MARKET_HEDGE = "__MARKET_HEDGE__"
    CASH = "__CASH__"

    def __init__(self, scenario: CostScenarioConfig) -> None:
        self.scenario = scenario

    def evaluate(
        self, current: pd.Series, previous: pd.Series
    ) -> tuple[float, float, float, float]:
        assets = current.index.union(previous.index).difference(pd.Index([self.CASH]))
        current_aligned = current.reindex(assets, fill_value=0.0)
        previous_aligned = previous.reindex(assets, fill_value=0.0)
        turnover = float((current_aligned - previous_aligned).abs().sum())
        trading_cost = turnover * self.scenario.transaction_cost_bps / 10_000.0
        equity = current_aligned.drop(index=self.MARKET_HEDGE, errors="ignore")
        short_gross = float(-equity[equity < 0].sum())
        borrow_cost = (
            short_gross * self.scenario.annual_short_borrow_bps / 10_000.0 / 12.0
        )
        return turnover, trading_cost + borrow_cost, trading_cost, borrow_cost


class ConstrainedLongShortOptimizer:
    """Long/short SLSQP with frozen sides and explicit relaxation logging."""

    def __init__(self, config: PortfolioExperimentConfig) -> None:
        self.config = config.portfolio_construction

    def optimize(
        self,
        selection: pd.DataFrame,
        covariance: pd.DataFrame,
        previous: pd.Series,
        *,
        alpha_scale: float,
        risk_aversion: float,
        turnover_penalty: float,
    ) -> OptimizationOutcome:
        if selection.empty:
            return OptimizationOutcome(
                pd.Series(dtype=float, name="weight"),
                "not_invested_insufficient_selection",
                False,
                None,
                None,
                None,
                None,
            )
        selection = selection.reset_index(drop=True)
        assets = selection["asset"].astype(str).tolist()
        long_mask = selection["side"].eq("long").to_numpy()
        short_mask = selection["side"].eq("short").to_numpy()
        side_exposure = self.config.gross_exposure / 2.0
        initial = np.where(
            long_mask,
            side_exposure / int(long_mask.sum()),
            side_exposure / int(short_mask.sum()),
        )
        signs = np.where(long_mask, 1.0, -1.0)
        alphas = selection["alpha"].to_numpy(dtype=float)
        regions = selection["region"].astype(str).to_numpy()
        sigma = covariance.reindex(index=assets, columns=assets).to_numpy(dtype=float)
        prior_selected = previous.reindex(assets, fill_value=0.0).to_numpy(dtype=float)
        closing_turnover = float(previous.drop(index=assets, errors="ignore").abs().sum())

        def actual_weights(magnitudes: np.ndarray) -> np.ndarray:
            return np.asarray(signs * magnitudes, dtype=float)

        def turnover(magnitudes: np.ndarray) -> float:
            weights = actual_weights(magnitudes)
            return closing_turnover + float(np.abs(weights - prior_selected).sum())

        def objective(magnitudes: np.ndarray) -> float:
            weights = actual_weights(magnitudes)
            risk = float(weights @ sigma @ weights)
            reward = float(alphas @ weights)
            smooth_turnover = closing_turnover + float(
                np.sqrt((weights - prior_selected) ** 2 + 1e-10).sum()
            )
            return (
                risk_aversion * risk
                + turnover_penalty * smooth_turnover
                - alpha_scale * reward
            )

        base_constraints: list[dict[str, object]] = [
            {"type": "eq", "fun": lambda x: float(x[long_mask].sum() - side_exposure)},
            {"type": "eq", "fun": lambda x: float(x[short_mask].sum() - side_exposure)},
        ]
        best_failure: OptimizeResult | None = None
        for turnover_limit in self.config.turnover_limit_levels:
            for leaf_limit in self.config.maximum_leaf_gross_exposure_levels:
                    constraints = [*base_constraints]
                    for region in sorted(set(regions.tolist())):
                        mask = regions == region
                        constraints.append(
                            {
                                "type": "ineq",
                                "fun": lambda x, mask=mask, limit=leaf_limit: float(
                                    limit - x[mask].sum()
                                ),
                            }
                        )
                    constraints.extend(
                        [
                        {
                            "type": "ineq",
                            "fun": lambda x, limit=turnover_limit: float(
                                limit - turnover(x)
                            ),
                        },
                        ]
                    )
                    result = minimize(
                        objective,
                        initial,
                        method="SLSQP",
                        bounds=[(0.0, self.config.maximum_position)] * len(assets),
                        constraints=constraints,
                        options={"maxiter": 1_000, "ftol": 1e-10, "disp": False},
                    )
                    best_failure = result
                    if result.success and self._is_feasible(
                        result.x,
                        long_mask,
                        short_mask,
                        signs,
                        regions,
                        previous,
                        assets,
                        turnover_limit,
                        leaf_limit,
                    ):
                        weights = pd.Series(
                            actual_weights(result.x), index=assets, name="weight"
                        )
                        relaxed = (
                            turnover_limit != self.config.turnover_limit_levels[0]
                            or leaf_limit
                            != self.config.maximum_leaf_gross_exposure_levels[0]
                        )
                        return OptimizationOutcome(
                            weights=weights,
                            status=(
                                "optimized_relaxed" if relaxed else "optimized_strict"
                            ),
                            success=True,
                            beta_tolerance_used=None,
                            turnover_limit_used=turnover_limit,
                            leaf_limit_used=leaf_limit,
                            objective_value=float(result.fun),
                        )

        fallback = self.equal_weights(selection, self.config.gross_exposure)
        objective_value = float(best_failure.fun) if best_failure is not None else None
        return OptimizationOutcome(
            weights=fallback,
            status="fallback_equal_weight_infeasible",
            success=False,
            beta_tolerance_used=None,
            turnover_limit_used=None,
            leaf_limit_used=None,
            objective_value=objective_value,
        )

    def _is_feasible(
        self,
        magnitudes: np.ndarray,
        long_mask: np.ndarray,
        short_mask: np.ndarray,
        signs: np.ndarray,
        regions: np.ndarray,
        previous: pd.Series,
        assets: list[str],
        turnover_limit: float,
        leaf_limit: float,
    ) -> bool:
        tolerance = 1e-5
        side = self.config.gross_exposure / 2.0
        weights = signs * magnitudes
        turnover = float(
            (pd.Series(weights, index=assets) - previous.reindex(assets, fill_value=0.0))
            .abs()
            .sum()
            + previous.drop(index=assets, errors="ignore").abs().sum()
        )
        leaf_max = max(
            float(magnitudes[regions == region].sum()) for region in set(regions.tolist())
        )
        return bool(
            abs(float(magnitudes[long_mask].sum()) - side) <= tolerance
            and abs(float(magnitudes[short_mask].sum()) - side) <= tolerance
            and turnover <= turnover_limit + tolerance
            and leaf_max <= leaf_limit + tolerance
            and float(magnitudes.max()) <= self.config.maximum_position + tolerance
        )

    @staticmethod
    def equal_weights(selection: pd.DataFrame, gross_exposure: float) -> pd.Series:
        if selection.empty:
            return pd.Series(dtype=float, name="weight")
        side = gross_exposure / 2.0
        weights = pd.Series(0.0, index=selection["asset"].astype(str), name="weight")
        long_assets = selection.loc[selection["side"] == "long", "asset"].astype(str)
        short_assets = selection.loc[selection["side"] == "short", "asset"].astype(str)
        weights.loc[long_assets] = side / len(long_assets)
        weights.loc[short_assets] = -side / len(short_assets)
        return weights


class PortfolioConstructionBacktester:
    STRATEGIES = ("alpha_equal_weight", "risk_controlled", "optimized")

    def __init__(self, config: PortfolioExperimentConfig) -> None:
        self.config = config
        settings = config.portfolio_construction
        self.selector = AlphaTailSelector(
            settings.tail_fraction,
            settings.minimum_holdings_per_side,
            settings.minimum_liquidity_zscore,
        )
        self.risk_model = PointInTimeCovarianceEstimator(
            settings.covariance_lookback_months,
            settings.covariance_minimum_observations,
            settings.covariance_variance_floor,
        )
        self.optimizer = ConstrainedLongShortOptimizer(config)
        scenarios = {scenario.name: scenario for scenario in settings.cost_scenarios}
        self.primary_cost = InstitutionalCostModel(
            scenarios[settings.primary_cost_scenario]
        )

    def run(
        self,
        panel: pd.DataFrame,
        tree_result: ShallowTreeBacktestResult,
    ) -> PortfolioConstructionResult:
        previous = {name: pd.Series(dtype=float) for name in self.STRATEGIES}
        previous_optimization = {
            "risk_controlled": pd.Series(dtype=float),
            "optimized": pd.Series(dtype=float),
        }
        weight_frames: list[pd.DataFrame] = []
        return_rows: list[dict[str, object]] = []
        selection_rows: list[dict[str, object]] = []
        covariance_rows: list[dict[str, object]] = []

        for fold_id, test in tree_result.test_predictions.groupby("fold_id", sort=True):
            test = test.copy()
            decision_date = pd.Timestamp(test["decision_date"].iloc[0])
            eligible_before = int(
                (test["eligible"].astype(bool) & (test["confidence"] > 0)).sum()
            )
            eligible, selection = self.selector.select(test)
            equal_weights = self.optimizer.equal_weights(
                selection, self.config.portfolio_construction.gross_exposure
            )
            if selection.empty:
                covariance = None
                risk_outcome = self._empty_outcome()
                optimized_outcome = self._empty_outcome()
            else:
                assets = selection["asset"].astype(str).tolist()
                covariance = self.risk_model.estimate(
                    panel, decision_date, assets
                )
                raw_risk_outcome = self.optimizer.optimize(
                    selection,
                    covariance.matrix,
                    previous_optimization["risk_controlled"],
                    alpha_scale=0.0,
                    risk_aversion=1.0,
                    turnover_penalty=0.0,
                )
                settings = self.config.portfolio_construction
                raw_optimized_outcome = self.optimizer.optimize(
                    selection,
                    covariance.matrix,
                    previous_optimization["optimized"],
                    alpha_scale=settings.optimizer_alpha_scale,
                    risk_aversion=settings.optimizer_risk_aversion,
                    turnover_penalty=settings.optimizer_turnover_penalty,
                )
                previous_optimization["risk_controlled"] = raw_risk_outcome.weights
                previous_optimization["optimized"] = raw_optimized_outcome.weights
                risk_outcome = replace(
                    raw_risk_outcome,
                    weights=self._market_neutralize(raw_risk_outcome.weights, test),
                )
                optimized_outcome = replace(
                    raw_optimized_outcome,
                    weights=self._market_neutralize(raw_optimized_outcome.weights, test),
                )
                covariance_rows.append(
                    {
                        "fold_id": fold_id,
                        "decision_date": decision_date,
                        "history_start": covariance.history_start,
                        "history_end": covariance.history_end,
                        "history_precedes_decision": (
                            covariance.history_end is None
                            or covariance.history_end < decision_date
                        ),
                        "periods": covariance.periods,
                        "assets": len(assets),
                        "sufficiently_observed_assets": (
                            covariance.sufficiently_observed_assets
                        ),
                        "fallback_assets": covariance.fallback_assets,
                        "ledoit_wolf_shrinkage": covariance.shrinkage,
                        "condition_number": covariance.condition_number,
                    }
                )
            outcomes = {
                "alpha_equal_weight": OptimizationOutcome(
                    equal_weights, "equal_weight", True, None, None, None, None
                ),
                "risk_controlled": risk_outcome,
                "optimized": optimized_outcome,
            }
            realized = test.set_index("asset")["realized_return"].astype(float)
            realized.loc[InstitutionalCostModel.MARKET_HEDGE] = float(
                test["realized_market_return"].iloc[0]
            )
            realized.loc[InstitutionalCostModel.CASH] = 0.0
            row: dict[str, object] = {
                "fold_id": fold_id,
                "decision_date": decision_date,
            }
            for strategy, outcome in outcomes.items():
                weights = outcome.weights
                gross_return = self._portfolio_return(weights, realized)
                turnover, cost, trading_cost, borrow_cost = self.primary_cost.evaluate(
                    weights, previous[strategy]
                )
                exposures = self._exposures(weights, test)
                row.update(
                    {
                        f"{strategy}_gross_return": gross_return,
                        f"{strategy}_net_return": gross_return - cost,
                        f"{strategy}_turnover": turnover,
                        f"{strategy}_cost": cost,
                        f"{strategy}_trading_cost": trading_cost,
                        f"{strategy}_borrow_cost": borrow_cost,
                        f"{strategy}_ic": self._spearman(
                            eligible["alpha"], eligible["target_residual_return"]
                        ),
                        f"{strategy}_status": outcome.status,
                        f"{strategy}_solver_success": outcome.success,
                        f"{strategy}_beta_tolerance_used": (
                            outcome.beta_tolerance_used
                        ),
                        f"{strategy}_turnover_limit_used": (
                            outcome.turnover_limit_used
                        ),
                        f"{strategy}_leaf_limit_used": outcome.leaf_limit_used,
                        f"{strategy}_objective": outcome.objective_value,
                        **{
                            f"{strategy}_{name}": value
                            for name, value in exposures.items()
                        },
                    }
                )
                weight_frames.append(
                    self._weight_frame(weights, test, decision_date, int(fold_id), strategy)
                )
                previous[strategy] = weights
            return_rows.append(row)
            selected_short = selection.loc[selection["side"] == "short"]
            selection_rows.append(
                {
                    "fold_id": fold_id,
                    "decision_date": decision_date,
                    "eligible_before_liquidity": eligible_before,
                    "eligible_after_liquidity": len(eligible),
                    "excluded_by_liquidity": eligible_before - len(eligible),
                    "selected_long": int((selection["side"] == "long").sum()),
                    "selected_short": len(selected_short),
                    "short_minimum_liquidity_zscore": (
                        float(selected_short["log_median_traded_value_63d"].min())
                        if not selected_short.empty
                        else np.nan
                    ),
                    "short_availability_verified": False,
                    "sector_neutrality_applied": False,
                    "sector_limitation": "classificação setorial point-in-time indisponível",
                }
            )

        monthly = pd.DataFrame(return_rows).sort_values("decision_date")
        weights = pd.concat(weight_frames, ignore_index=True)
        sensitivity = self._cost_sensitivity(monthly)
        constraints = self._constraint_summary(monthly)
        return PortfolioConstructionResult(
            weights=weights,
            monthly_returns=monthly,
            cost_sensitivity=sensitivity,
            selection_audit=pd.DataFrame(selection_rows),
            covariance_diagnostics=pd.DataFrame(covariance_rows),
            constraint_summary=constraints,
        )

    @staticmethod
    def _empty_outcome() -> OptimizationOutcome:
        return OptimizationOutcome(
            pd.Series(dtype=float, name="weight"),
            "not_invested_insufficient_selection",
            False,
            None,
            None,
            None,
            None,
        )

    def _cost_sensitivity(self, monthly: pd.DataFrame) -> pd.DataFrame:
        rows: list[dict[str, object]] = []
        for scenario in self.config.portfolio_construction.cost_scenarios:
            for strategy in self.STRATEGIES:
                gross = monthly[f"{strategy}_gross_return"].astype(float)
                turnover = monthly[f"{strategy}_turnover"].astype(float)
                short_gross = monthly[
                    f"{strategy}_equity_short_gross_exposure"
                ].astype(float)
                net = (
                    gross
                    - turnover * scenario.transaction_cost_bps / 10_000.0
                    - short_gross * scenario.annual_short_borrow_bps / 10_000.0 / 12.0
                )
                volatility = float(net.std(ddof=1) * np.sqrt(12.0))
                rows.append(
                    {
                        "scenario": scenario.name,
                        "strategy": strategy,
                        "transaction_cost_bps": scenario.transaction_cost_bps,
                        "annual_short_borrow_bps": scenario.annual_short_borrow_bps,
                        "annualized_return": float(
                            (1.0 + net).prod() ** (12.0 / len(net)) - 1.0
                        ),
                        "annualized_volatility": volatility,
                        "sharpe": (
                            float(net.mean() * 12.0 / volatility)
                            if volatility > 0
                            else np.nan
                        ),
                        "average_monthly_turnover": float(turnover.mean()),
                    }
                )
        return pd.DataFrame(rows)

    def _constraint_summary(self, monthly: pd.DataFrame) -> pd.DataFrame:
        rows: list[dict[str, object]] = []
        settings = self.config.portfolio_construction
        for strategy in self.STRATEGIES:
            rows.append(
                {
                    "strategy": strategy,
                    "months": len(monthly),
                    "solver_success_rate": float(
                        monthly[f"{strategy}_solver_success"].astype(bool).mean()
                    ),
                    "financial_neutral_rate": float(
                        (monthly[f"{strategy}_net_exposure"].abs() <= 1e-6).mean()
                    ),
                    "gross_limit_rate": float(
                        (
                            monthly[f"{strategy}_gross_exposure"]
                            <= settings.gross_exposure + 1e-6
                        ).mean()
                    ),
                    "position_limit_rate": float(
                        (
                            monthly[f"{strategy}_maximum_absolute_position"]
                            <= settings.maximum_position + 1e-6
                        ).mean()
                    ),
                    "leaf_limit_rate": float(
                        (
                            monthly[f"{strategy}_maximum_leaf_gross_exposure"]
                            <= settings.maximum_leaf_gross_exposure + 1e-6
                        ).mean()
                    ),
                    "beta_within_used_tolerance_rate": float(
                        (
                            monthly[f"{strategy}_beta_exposure"].abs()
                            <= 1e-6
                        ).mean()
                    ),
                    "fallback_months": int(
                        monthly[f"{strategy}_status"].astype(str).str.startswith("fallback").sum()
                    ),
                    "sector_neutrality": "not_applied_no_point_in_time_data",
                    "short_availability": "not_verified_yfinance_limitation",
                }
            )
        return pd.DataFrame(rows)

    @staticmethod
    def _portfolio_return(weights: pd.Series, realized: pd.Series) -> float:
        if weights.empty:
            return 0.0
        aligned = realized.reindex(weights.index)
        if aligned.isna().any():
            raise ValueError("Retorno realizado ausente para posição")
        return float(weights @ aligned)

    @staticmethod
    def _spearman(score: pd.Series, target: pd.Series) -> float:
        valid = pd.concat([score, target], axis=1).dropna()
        if len(valid) < 3:
            return np.nan
        result = spearmanr(valid.iloc[:, 0], valid.iloc[:, 1], nan_policy="omit")
        return float(result.statistic) if np.isfinite(result.statistic) else np.nan

    @staticmethod
    def _exposures(weights: pd.Series, test: pd.DataFrame) -> dict[str, float]:
        if weights.empty:
            return {
                "net_exposure": 0.0,
                "gross_exposure": 0.0,
                "short_gross_exposure": 0.0,
                "equity_short_gross_exposure": 0.0,
                "beta_exposure": 0.0,
                "market_hedge": 0.0,
                "maximum_absolute_position": 0.0,
                "maximum_leaf_gross_exposure": 0.0,
                "effective_positions": 0.0,
            }
        indexed = test.set_index("asset")
        equity = weights.drop(
            index=[InstitutionalCostModel.MARKET_HEDGE, InstitutionalCostModel.CASH],
            errors="ignore",
        )
        beta = indexed["beta_252d"].reindex(equity.index).astype(float)
        regions = indexed["region"].reindex(equity.index).astype(str)
        hedge = float(weights.get(InstitutionalCostModel.MARKET_HEDGE, 0.0))
        risk_weights = weights.drop(index=InstitutionalCostModel.CASH, errors="ignore")
        gross = float(risk_weights.abs().sum())
        normalized = risk_weights.abs() / gross
        leaf_gross = equity.abs().groupby(regions).sum()
        return {
            "net_exposure": float(weights.sum()),
            "gross_exposure": gross,
            "short_gross_exposure": float(-risk_weights[risk_weights < 0].sum()),
            "equity_short_gross_exposure": float(-equity[equity < 0].sum()),
            "beta_exposure": float(equity @ beta) + hedge,
            "market_hedge": hedge,
            "maximum_absolute_position": float(equity.abs().max()),
            "maximum_leaf_gross_exposure": (
                float(leaf_gross.max()) if not leaf_gross.empty else 0.0
            ),
            "effective_positions": float(1.0 / np.square(normalized).sum()),
        }

    @staticmethod
    def _weight_frame(
        weights: pd.Series,
        test: pd.DataFrame,
        decision_date: pd.Timestamp,
        fold_id: int,
        strategy: str,
    ) -> pd.DataFrame:
        if weights.empty:
            return pd.DataFrame(
                columns=[
                    "asset",
                    "weight",
                    "decision_date",
                    "fold_id",
                    "strategy",
                    "alpha",
                    "beta_252d",
                    "region",
                ]
            )
        frame = weights.rename_axis("asset").reset_index(name="weight")
        attributes = test.loc[:, ["asset", "alpha", "beta_252d", "region"]]
        frame = frame.merge(attributes, on="asset", how="left", validate="one_to_one")
        hedge_mask = frame["asset"] == InstitutionalCostModel.MARKET_HEDGE
        cash_mask = frame["asset"] == InstitutionalCostModel.CASH
        frame.loc[hedge_mask, ["alpha", "beta_252d", "region"]] = [
            0.0,
            1.0,
            "market_hedge",
        ]
        frame.loc[cash_mask, ["alpha", "beta_252d", "region"]] = [0.0, 0.0, "cash"]
        frame["instrument_type"] = np.where(
            hedge_mask,
            "market_hedge",
            np.where(cash_mask, "cash", "equity"),
        )
        frame["decision_date"] = decision_date
        frame["fold_id"] = fold_id
        frame["strategy"] = strategy
        return frame

    def _market_neutralize(
        self, equity_weights: pd.Series, test: pd.DataFrame
    ) -> pd.Series:
        if equity_weights.empty:
            return equity_weights
        beta = (
            test.set_index("asset")["beta_252d"]
            .reindex(equity_weights.index)
            .astype(float)
        )
        equity_beta = float(equity_weights @ beta)
        gross = float(equity_weights.abs().sum())
        target_gross = self.config.portfolio_construction.gross_exposure
        scale_for_gross = target_gross / (gross + abs(equity_beta))
        scale_for_hedge = (
            self.config.portfolio_construction.maximum_market_hedge
            / abs(equity_beta)
            if abs(equity_beta) > 1e-12
            else 1.0
        )
        scale = min(1.0, scale_for_gross, scale_for_hedge)
        adjusted = equity_weights.astype(float) * scale
        hedge = -equity_beta * scale
        cash = -hedge
        adjusted.loc[InstitutionalCostModel.MARKET_HEDGE] = hedge
        adjusted.loc[InstitutionalCostModel.CASH] = cash
        return adjusted
