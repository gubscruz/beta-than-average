"""Transparent sector- and beta-neutral weights for selected score tails."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linprog, minimize


@dataclass(frozen=True)
class RiskControlResult:
    weights: pd.DataFrame
    diagnostics: dict[str, float | int | bool | str]


def build_sector_beta_neutral_weights(
    cross_section: pd.DataFrame,
    *,
    score_column: str,
    beta_column: str,
    volatility_column: str,
    sector_column: str,
    symbol_column: str,
    tail_fraction: float,
    minimum_names_per_side: int,
    gross_exposure: float,
    maximum_absolute_weight: float,
    equality_tolerance: float,
) -> RiskControlResult:
    """Select within-sector tails and project inverse-vol weights onto linear constraints."""

    required = {
        score_column,
        beta_column,
        volatility_column,
        sector_column,
        symbol_column,
    }
    missing = sorted(required.difference(cross_section.columns))
    if missing:
        raise ValueError(f"Missing risk-control columns: {', '.join(missing)}.")
    if cross_section[list(required)].isna().any().any():
        raise ValueError("Risk-control inputs contain missing values.")
    if not 0 < tail_fraction <= 0.5 or minimum_names_per_side < 2:
        raise ValueError("Invalid risk-control tail rule.")
    selected = _select_sector_tails(
        cross_section,
        score_column=score_column,
        sector_column=sector_column,
        symbol_column=symbol_column,
        tail_fraction=tail_fraction,
        minimum_names_per_side=minimum_names_per_side,
    )
    sectors = tuple(sorted(selected[sector_column].unique()))
    target = _inverse_volatility_target(
        selected,
        volatility_column=volatility_column,
        sector_column=sector_column,
        gross_exposure=gross_exposure,
    )
    signs = np.where(selected["side"].eq("long"), 1.0, -1.0)
    sector_matrix = np.vstack(
        [selected[sector_column].eq(sector).astype(float).to_numpy() for sector in sectors]
    )
    equality_matrix = np.vstack(
        [sector_matrix, signs, selected[beta_column].to_numpy(dtype="float64")]
    )
    equality_target = np.concatenate([np.zeros(len(sectors)), [gross_exposure, 0.0]])
    bounds = [
        (0.0, maximum_absolute_weight) if sign > 0 else (-maximum_absolute_weight, 0.0)
        for sign in signs
    ]
    feasibility = linprog(
        c=np.zeros(len(selected)),
        A_eq=equality_matrix,
        b_eq=equality_target,
        bounds=bounds,
        method="highs",
    )
    if feasibility.success:
        solution = minimize(
            lambda weights: float(np.square(weights - target).sum()),
            feasibility.x,
            jac=lambda weights: 2.0 * (weights - target),
            method="SLSQP",
            bounds=bounds,
            constraints={
                "type": "eq",
                "fun": lambda weights: equality_matrix @ weights - equality_target,
                "jac": lambda _weights: equality_matrix,
            },
            options={"ftol": 1e-12, "maxiter": 500},
        )
        candidate_weights = solution.x
        solver_success = bool(solution.success)
        solver_message = str(solution.message)
    else:
        candidate_weights = np.zeros(len(selected))
        solver_success = False
        solver_message = f"linear feasibility failed: {feasibility.message}"
    residual = equality_matrix @ candidate_weights - equality_target
    feasible = bool(solver_success and np.max(np.abs(residual)) <= equality_tolerance)
    result = cross_section.copy()
    result["weight"] = 0.0
    result["side"] = "not_selected"
    if feasible:
        weight_map = dict(zip(selected[symbol_column], candidate_weights, strict=True))
        side_map = dict(zip(selected[symbol_column], selected["side"], strict=True))
        result["weight"] = result[symbol_column].map(weight_map).fillna(0.0)
        result["side"] = result[symbol_column].map(side_map).fillna("not_selected")
    diagnostics: dict[str, float | int | bool | str] = {
        "feasible": feasible,
        "solver_success": solver_success,
        "solver_message": solver_message,
        "selected_names": len(selected),
        "sector_count": len(sectors),
        "maximum_equality_residual": float(np.max(np.abs(residual))),
        "net_exposure": float(result["weight"].sum()),
        "gross_exposure": float(result["weight"].abs().sum()),
        "beta_exposure": float((result["weight"] * result[beta_column]).sum()),
        "maximum_absolute_weight": float(result["weight"].abs().max()),
        "maximum_absolute_sector_exposure": float(
            result.groupby(sector_column, observed=True)["weight"].sum().abs().max()
        ),
    }
    return RiskControlResult(weights=result, diagnostics=diagnostics)


def _select_sector_tails(
    cross_section: pd.DataFrame,
    *,
    score_column: str,
    sector_column: str,
    symbol_column: str,
    tail_fraction: float,
    minimum_names_per_side: int,
) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for _, sector in cross_section.groupby(sector_column, sort=True, observed=True):
        tail_count = max(minimum_names_per_side, int(np.floor(len(sector) * tail_fraction)))
        if 2 * tail_count > len(sector):
            raise ValueError("A sector is too small for non-overlapping risk-control tails.")
        ordered = sector.sort_values([score_column, symbol_column], kind="stable")
        short = ordered.iloc[:tail_count].copy()
        short["side"] = "short"
        long = ordered.iloc[-tail_count:].copy()
        long["side"] = "long"
        frames.extend([short, long])
    return pd.concat(frames, ignore_index=True)


def _inverse_volatility_target(
    selected: pd.DataFrame,
    *,
    volatility_column: str,
    sector_column: str,
    gross_exposure: float,
) -> np.ndarray:
    sector_count = selected[sector_column].nunique()
    target = pd.Series(0.0, index=selected.index)
    side_sector_exposure = gross_exposure / (2.0 * sector_count)
    for (_, side), group in selected.groupby([sector_column, "side"], observed=True):
        inverse_volatility = 1.0 / group[volatility_column].clip(lower=1e-8)
        sign = 1.0 if side == "long" else -1.0
        target.loc[group.index] = (
            sign * side_sector_exposure * (inverse_volatility / inverse_volatility.sum())
        )
    return target.to_numpy(dtype="float64")
