"""Monthly, point-in-time features and forward labels for the Ridge baseline."""

from __future__ import annotations

import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from beta_than_average.data.snapshots import sha256_file, write_csv_snapshot
from beta_than_average.temporal import validate_point_in_time_panel

_MODEL_FEATURES = (
    "log_median_dollar_volume_20d",
    "volatility_63d",
    "momentum_12_1",
    "residual_momentum_12_1",
)


class FeatureConstructionError(ValueError):
    """Raised when feature inputs or resulting causal invariants are invalid."""


@dataclass(frozen=True)
class MonthlyFeatureConfig:
    liquidity_window: int = 20
    volatility_window: int = 63
    momentum_long_lag: int = 252
    momentum_skip_lag: int = 21
    beta_window: int = 231
    minimum_history: int = 252
    minimum_price: float = 2.0
    minimum_median_dollar_volume: float = 5_000_000.0
    annualization_sessions: int = 252

    def __post_init__(self) -> None:
        positive_integer_fields = (
            "liquidity_window",
            "volatility_window",
            "momentum_long_lag",
            "momentum_skip_lag",
            "beta_window",
            "minimum_history",
            "annualization_sessions",
        )
        invalid = [name for name in positive_integer_fields if getattr(self, name) <= 0]
        if invalid:
            raise ValueError(f"Feature windows must be positive: {', '.join(invalid)}.")
        if self.momentum_long_lag <= self.momentum_skip_lag:
            raise ValueError("momentum_long_lag must exceed momentum_skip_lag.")
        if self.beta_window + self.momentum_skip_lag > self.minimum_history:
            raise ValueError("beta window and skip lag cannot exceed minimum history.")
        if self.minimum_price <= 0 or self.minimum_median_dollar_volume <= 0:
            raise ValueError("Eligibility price and liquidity thresholds must be positive.")


DEFAULT_MONTHLY_FEATURE_CONFIG = MonthlyFeatureConfig()


def load_monthly_feature_config(path: Path) -> MonthlyFeatureConfig:
    with path.open("rb") as file:
        data = tomllib.load(file)
    section = data.get("monthly_features")
    if not isinstance(section, dict):
        raise FeatureConstructionError("Missing [monthly_features] configuration section.")
    try:
        return MonthlyFeatureConfig(**section)
    except TypeError as error:
        raise FeatureConstructionError(f"Invalid monthly feature configuration: {error}") from error


def build_daily_features(
    prices: pd.DataFrame,
    benchmark_prices: pd.DataFrame,
    *,
    config: MonthlyFeatureConfig = DEFAULT_MONTHLY_FEATURE_CONFIG,
) -> pd.DataFrame:
    """Construct causal daily features from unadjusted OHLCV and adjusted close."""

    required = {"symbol", "session_date", "open", "close", "adj_close", "volume"}
    _require_columns(prices, required, "prices")
    _require_columns(benchmark_prices, required, "benchmark_prices")

    benchmark = benchmark_prices.copy()
    benchmark["session_date"] = pd.to_datetime(benchmark["session_date"], errors="raise")
    benchmark = benchmark.sort_values("session_date", kind="stable").reset_index(drop=True)
    if benchmark["symbol"].nunique() != 1:
        raise FeatureConstructionError("benchmark_prices must contain exactly one symbol.")
    _require_unique_keys(benchmark, ["session_date"], "benchmark_prices")

    raw_daily = prices.copy()
    raw_daily["session_date"] = pd.to_datetime(raw_daily["session_date"], errors="raise")
    _require_unique_keys(raw_daily, ["symbol", "session_date"], "prices")
    raw_daily = raw_daily.loc[
        raw_daily["session_date"].isin(benchmark["session_date"])
    ].copy()
    symbols = raw_daily["symbol"].drop_duplicates().sort_values()
    calendar = benchmark["session_date"].drop_duplicates().sort_values()
    grid = pd.MultiIndex.from_product(
        [symbols, calendar], names=["symbol", "session_date"]
    ).to_frame(index=False)
    daily = grid.merge(
        raw_daily,
        on=["symbol", "session_date"],
        how="left",
        validate="one_to_one",
    ).sort_values(["symbol", "session_date"], kind="stable", ignore_index=True)

    daily["adjustment_factor"] = daily["adj_close"] / daily["close"]
    daily["adjusted_open"] = daily["open"] * daily["adjustment_factor"]
    observed = daily["close"].notna() | daily["adj_close"].notna() | daily["open"].notna()
    if (~np.isfinite(daily.loc[observed, ["adjustment_factor", "adjusted_open"]])).any().any():
        raise FeatureConstructionError("Adjusted prices contain non-finite values.")

    grouped = daily.groupby("symbol", sort=False, observed=True)
    daily["history_sessions"] = grouped["close"].transform(lambda values: values.notna().cumsum())
    daily["asset_return_1d"] = grouped["adj_close"].pct_change(fill_method=None)
    daily["dollar_volume"] = daily["close"] * daily["volume"]
    daily["median_dollar_volume_20d"] = grouped["dollar_volume"].transform(
        lambda values: values.rolling(
            config.liquidity_window, min_periods=config.liquidity_window
        ).median()
    )
    daily["log_median_dollar_volume_20d"] = np.log1p(daily["median_dollar_volume_20d"])
    daily["volatility_63d"] = grouped["asset_return_1d"].transform(
        lambda values: values.rolling(
            config.volatility_window, min_periods=config.volatility_window
        ).std()
    ) * np.sqrt(config.annualization_sessions)

    close_skip = grouped["adj_close"].shift(config.momentum_skip_lag)
    close_long = grouped["adj_close"].shift(config.momentum_long_lag)
    daily["momentum_12_1"] = close_skip / close_long - 1.0

    benchmark["market_return_1d"] = benchmark["adj_close"].pct_change(fill_method=None)
    benchmark["market_momentum_12_1"] = (
        benchmark["adj_close"].shift(config.momentum_skip_lag)
        / benchmark["adj_close"].shift(config.momentum_long_lag)
        - 1.0
    )
    daily = daily.merge(
        benchmark[["session_date", "market_return_1d", "market_momentum_12_1"]],
        on="session_date",
        how="left",
        validate="many_to_one",
    )

    daily["asset_market_product"] = daily["asset_return_1d"] * daily["market_return_1d"]
    daily["market_return_squared"] = daily["market_return_1d"] ** 2
    grouped = daily.groupby("symbol", sort=False, observed=True)
    rolling_asset = _rolling_mean(grouped, "asset_return_1d", config.beta_window)
    rolling_market = _rolling_mean(grouped, "market_return_1d", config.beta_window)
    rolling_product = _rolling_mean(grouped, "asset_market_product", config.beta_window)
    rolling_market_squared = _rolling_mean(grouped, "market_return_squared", config.beta_window)
    covariance = rolling_product - rolling_asset * rolling_market
    market_variance = rolling_market_squared - rolling_market**2
    beta = covariance / market_variance.where(market_variance > 0)
    daily["beta_231d_lag21"] = beta.groupby(daily["symbol"], sort=False).shift(
        config.momentum_skip_lag
    )
    daily["residual_momentum_12_1"] = (
        daily["momentum_12_1"] - daily["beta_231d_lag21"] * daily["market_momentum_12_1"]
    )

    return daily.drop(columns=["asset_market_product", "market_return_squared"])


def build_rebalance_schedule(benchmark_prices: pd.DataFrame) -> pd.DataFrame:
    """Map each month-end observation to the next two rebalance executions."""

    _require_columns(benchmark_prices, {"session_date"}, "benchmark_prices")
    sessions = pd.Series(
        pd.to_datetime(benchmark_prices["session_date"], errors="raise").drop_duplicates()
    ).sort_values(ignore_index=True)
    if sessions.empty:
        raise FeatureConstructionError("Benchmark calendar is empty.")

    calendar = pd.DataFrame({"session_date": sessions})
    calendar["month"] = calendar["session_date"].dt.to_period("M")
    observations = calendar.groupby("month", observed=True)["session_date"].max().reset_index()
    session_index = pd.Index(sessions)
    positions = session_index.get_indexer(observations["session_date"])
    if (positions < 0).any():
        raise FeatureConstructionError("Observation dates are absent from benchmark calendar.")

    execution_positions = positions + 1
    observations["execution_date"] = pd.NaT
    valid_execution = execution_positions < len(session_index)
    observations.loc[valid_execution, "execution_date"] = session_index[
        execution_positions[valid_execution]
    ].to_numpy()
    observations["label_end_date"] = observations["execution_date"].shift(-1)
    observations = observations.rename(columns={"session_date": "observation_date"})
    return observations.dropna(subset=["execution_date", "label_end_date"]).reset_index(drop=True)


def build_monthly_model_panel(
    prices: pd.DataFrame,
    benchmark_prices: pd.DataFrame,
    universe: pd.DataFrame,
    *,
    config: MonthlyFeatureConfig = DEFAULT_MONTHLY_FEATURE_CONFIG,
) -> pd.DataFrame:
    """Build features and labels while separating eligibility from label availability."""

    _require_columns(universe, {"symbol", "security", "sector"}, "universe")
    if universe["symbol"].duplicated().any():
        raise FeatureConstructionError("Universe contains duplicate symbols.")

    daily = build_daily_features(prices, benchmark_prices, config=config)
    schedule = build_rebalance_schedule(benchmark_prices)
    schedule = schedule.rename(columns={"observation_date": "decision_date"})

    symbols = universe["symbol"].dropna().astype(str).drop_duplicates().sort_values()
    base = pd.MultiIndex.from_product(
        [symbols, schedule["decision_date"]], names=["symbol", "decision_date"]
    ).to_frame(index=False)
    base = base.merge(schedule, on="decision_date", how="left", validate="many_to_one")

    observation_columns = [
        "symbol",
        "session_date",
        "history_sessions",
        "close",
        "adj_close",
        "median_dollar_volume_20d",
        "beta_231d_lag21",
        *_MODEL_FEATURES,
    ]
    observations = daily[observation_columns].rename(columns={"session_date": "decision_date"})
    panel = base.merge(
        observations,
        on=["symbol", "decision_date"],
        how="left",
        validate="one_to_one",
    )

    open_prices = daily[["symbol", "session_date", "adjusted_open"]]
    panel = _merge_execution_price(
        panel, open_prices, date_column="execution_date", output_column="execution_adjusted_open"
    )
    panel = _merge_execution_price(
        panel, open_prices, date_column="label_end_date", output_column="label_end_adjusted_open"
    )
    panel["forward_total_return_1m"] = (
        panel["label_end_adjusted_open"] / panel["execution_adjusted_open"] - 1.0
    )

    features_available = np.isfinite(panel[list(_MODEL_FEATURES)]).all(axis=1)
    panel["eligible_at_decision"] = (
        panel["history_sessions"].ge(config.minimum_history)
        & panel["close"].ge(config.minimum_price)
        & panel["median_dollar_volume_20d"].ge(config.minimum_median_dollar_volume)
        & features_available
    )
    panel["label_available"] = np.isfinite(panel["forward_total_return_1m"])
    panel["usable_for_training"] = panel["eligible_at_decision"] & panel["label_available"]
    panel["exclusion_reason"] = _decision_exclusion_reason(panel, features_available, config)

    eligible_returns = panel["forward_total_return_1m"].where(panel["usable_for_training"])
    cross_sectional_mean = eligible_returns.groupby(panel["decision_date"]).transform("mean")
    panel["target_return_1m_cs_demeaned"] = eligible_returns - cross_sectional_mean

    panel["as_of_date"] = panel["decision_date"]
    panel["feature_available_at"] = panel["decision_date"]
    panel = panel.merge(
        universe[["symbol", "security", "sector"]],
        on="symbol",
        how="left",
        validate="many_to_one",
    )
    panel = validate_point_in_time_panel(
        panel.rename(columns={"symbol": "asset_id"}),
        feature_available_at=("feature_available_at",),
    ).rename(columns={"asset_id": "symbol"})
    return panel.sort_values(["decision_date", "symbol"], kind="stable").reset_index(drop=True)


def build_monthly_panel_file(
    prices_path: Path,
    benchmark_path: Path,
    universe_path: Path,
    output_path: Path,
    *,
    config: MonthlyFeatureConfig = DEFAULT_MONTHLY_FEATURE_CONFIG,
    config_source_path: Path | None = None,
    overwrite: bool = False,
) -> tuple[Path, Path, dict[str, Any]]:
    """Build and snapshot the model panel with input hashes and coverage diagnostics."""

    prices = pd.read_csv(prices_path)
    benchmark = pd.read_csv(benchmark_path)
    universe = pd.read_csv(universe_path)
    price_dates = pd.to_datetime(prices["session_date"], errors="raise")
    benchmark_dates = pd.to_datetime(benchmark["session_date"], errors="raise")
    outside_calendar = ~price_dates.isin(benchmark_dates)
    panel = build_monthly_model_panel(prices, benchmark, universe, config=config)
    usable = panel.loc[panel["usable_for_training"]]
    manifest = {
        "dataset": "monthly_model_panel_v0",
        "prices_file_sha256": sha256_file(prices_path),
        "benchmark_file_sha256": sha256_file(benchmark_path),
        "universe_file_sha256": sha256_file(universe_path),
        "configuration": asdict(config),
        "calendar_source": "benchmark session dates",
        "asset_rows_outside_calendar_excluded": int(outside_calendar.sum()),
        "asset_dates_outside_calendar_excluded": sorted(
            price_dates.loc[outside_calendar].dt.strftime("%Y-%m-%d").unique().tolist()
        ),
        "row_count": len(panel),
        "symbol_count": panel["symbol"].nunique(),
        "decision_count": panel["decision_date"].nunique(),
        "first_decision": _date_string(panel["decision_date"].min()),
        "last_decision": _date_string(panel["decision_date"].max()),
        "usable_row_count": len(usable),
        "usable_decision_count": usable["decision_date"].nunique(),
        "first_usable_decision": _date_string(usable["decision_date"].min()),
        "last_usable_decision": _date_string(usable["decision_date"].max()),
        "minimum_usable_assets_per_decision": int(
            usable.groupby("decision_date", observed=True).size().min()
        ),
        "median_usable_assets_per_decision": float(
            usable.groupby("decision_date", observed=True).size().median()
        ),
        "maximum_usable_assets_per_decision": int(
            usable.groupby("decision_date", observed=True).size().max()
        ),
        "exclusion_reason_counts": {
            str(key): int(value) for key, value in panel["exclusion_reason"].value_counts().items()
        },
    }
    if config_source_path is not None:
        manifest["configuration_file"] = str(config_source_path)
        manifest["configuration_file_sha256"] = sha256_file(config_source_path)
    output, manifest_path = write_csv_snapshot(
        panel, output_path, manifest, compress=True, overwrite=overwrite
    )
    return output, manifest_path, manifest


def _rolling_mean(grouped: pd.core.groupby.DataFrameGroupBy, column: str, window: int) -> pd.Series:
    return grouped[column].transform(
        lambda values: values.rolling(window, min_periods=window).mean()
    )


def _merge_execution_price(
    panel: pd.DataFrame,
    open_prices: pd.DataFrame,
    *,
    date_column: str,
    output_column: str,
) -> pd.DataFrame:
    prices = open_prices.rename(
        columns={"session_date": date_column, "adjusted_open": output_column}
    )
    return panel.merge(prices, on=["symbol", date_column], how="left", validate="one_to_one")


def _decision_exclusion_reason(
    panel: pd.DataFrame, features_available: pd.Series, config: MonthlyFeatureConfig
) -> pd.Series:
    reasons = np.select(
        [
            panel["history_sessions"].isna(),
            panel["history_sessions"].lt(config.minimum_history),
            panel["close"].lt(config.minimum_price),
            panel["median_dollar_volume_20d"].lt(config.minimum_median_dollar_volume),
            ~features_available,
        ],
        [
            "missing_observation",
            "insufficient_history",
            "price_below_minimum",
            "liquidity_below_minimum",
            "missing_feature",
        ],
        default="eligible",
    )
    return pd.Series(reasons, index=panel.index, dtype="string")


def _require_columns(frame: pd.DataFrame, required: set[str], name: str) -> None:
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise FeatureConstructionError(f"{name} is missing columns: {', '.join(missing)}.")


def _require_unique_keys(frame: pd.DataFrame, keys: list[str], name: str) -> None:
    if frame.duplicated(keys).any():
        raise FeatureConstructionError(f"{name} contains duplicate keys: {', '.join(keys)}.")


def _date_string(value: object) -> str:
    return pd.Timestamp(value).strftime("%Y-%m-%d")
