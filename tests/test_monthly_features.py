from pathlib import Path

import numpy as np
import pandas as pd

from beta_than_average.features.monthly import (
    MonthlyFeatureConfig,
    build_daily_features,
    build_monthly_model_panel,
    build_rebalance_schedule,
    load_monthly_feature_config,
)

TEST_CONFIG = MonthlyFeatureConfig(
    liquidity_window=5,
    volatility_window=10,
    momentum_long_lag=40,
    momentum_skip_lag=5,
    beta_window=35,
    minimum_history=40,
    minimum_price=1.0,
    minimum_median_dollar_volume=1.0,
)


def _synthetic_prices(periods: int = 120) -> tuple[pd.DataFrame, pd.DataFrame]:
    dates = pd.bdate_range("2020-01-02", periods=periods)
    market_returns = 0.0005 + 0.005 * np.sin(np.arange(periods) / 7)
    market_close = 100 * np.cumprod(1 + market_returns)
    benchmark = pd.DataFrame(
        {
            "symbol": "SPY",
            "session_date": dates,
            "open": market_close * 0.999,
            "close": market_close,
            "adj_close": market_close,
            "volume": 1_000_000,
        }
    )

    frames = []
    for index, (symbol, beta) in enumerate((("A", 1.2), ("B", 0.8))):
        residual = 0.001 * np.cos(np.arange(periods) / (5 + index))
        returns = beta * market_returns + residual
        close = (50 + 10 * index) * np.cumprod(1 + returns)
        frames.append(
            pd.DataFrame(
                {
                    "symbol": symbol,
                    "session_date": dates,
                    "open": close * 0.998,
                    "close": close,
                    "adj_close": close,
                    "volume": 100_000 + 10_000 * index,
                }
            )
        )
    return pd.concat(frames, ignore_index=True), benchmark


def _universe() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "symbol": ["A", "B"],
            "security": ["Asset A", "Asset B"],
            "sector": ["One", "Two"],
        }
    )


def test_versioned_feature_configuration_matches_defaults() -> None:
    config = load_monthly_feature_config(Path("configs/features_v0.toml"))

    assert config == MonthlyFeatureConfig()


def test_schedule_executes_only_after_observation() -> None:
    _, benchmark = _synthetic_prices()

    schedule = build_rebalance_schedule(benchmark)

    assert (schedule["observation_date"] < schedule["execution_date"]).all()
    assert (schedule["execution_date"] < schedule["label_end_date"]).all()


def test_daily_features_are_invariant_to_future_truncation() -> None:
    prices, benchmark = _synthetic_prices()
    cutoff = benchmark["session_date"].iloc[89]

    full = build_daily_features(prices, benchmark, config=TEST_CONFIG)
    truncated = build_daily_features(
        prices.loc[prices["session_date"] <= cutoff],
        benchmark.loc[benchmark["session_date"] <= cutoff],
        config=TEST_CONFIG,
    )
    columns = [
        "symbol",
        "session_date",
        "log_median_dollar_volume_20d",
        "volatility_63d",
        "momentum_12_1",
        "residual_momentum_12_1",
    ]
    expected = full.loc[full["session_date"] <= cutoff, columns].reset_index(drop=True)

    pd.testing.assert_frame_equal(expected, truncated[columns].reset_index(drop=True))


def test_daily_features_use_only_benchmark_calendar_sessions() -> None:
    prices, benchmark = _synthetic_prices()
    extra = prices.loc[prices["session_date"].eq(prices["session_date"].min())].copy()
    extra["session_date"] = pd.Timestamp("2019-12-31")

    result = build_daily_features(pd.concat([prices, extra]), benchmark, config=TEST_CONFIG)

    assert pd.Timestamp("2019-12-31") not in set(result["session_date"])
    assert result.groupby("symbol").size().eq(len(benchmark)).all()


def test_adjusted_open_removes_split_jump() -> None:
    prices, benchmark = _synthetic_prices(60)
    asset_a = prices["symbol"].eq("A")
    split_position = prices.index[asset_a][30]
    prices.loc[asset_a & (prices.index < split_position), "close"] *= 2
    prices.loc[asset_a & (prices.index < split_position), "open"] *= 2

    result = build_daily_features(prices, benchmark, config=TEST_CONFIG)
    a_prices = result.loc[result["symbol"].eq("A")].reset_index(drop=True)

    expected_before = prices.loc[split_position - 1, "adj_close"] * 0.998
    expected_after = prices.loc[split_position, "adj_close"] * 0.998
    assert np.isclose(a_prices.loc[29, "adjusted_open"], expected_before)
    assert np.isclose(a_prices.loc[30, "adjusted_open"], expected_after)


def test_monthly_target_is_cross_sectionally_demeaned() -> None:
    prices, benchmark = _synthetic_prices()

    panel = build_monthly_model_panel(prices, benchmark, _universe(), config=TEST_CONFIG)
    usable = panel.loc[panel["usable_for_training"]]
    target_means = usable.groupby("decision_date")["target_return_1m_cs_demeaned"].mean()

    assert not usable.empty
    assert np.allclose(target_means, 0.0, atol=1e-12)
    assert (usable["decision_date"] < usable["execution_date"]).all()
    assert (usable["execution_date"] < usable["label_end_date"]).all()


def test_decision_eligibility_does_not_depend_on_future_label() -> None:
    prices, benchmark = _synthetic_prices()
    schedule = build_rebalance_schedule(benchmark)
    decision = schedule.iloc[-1]
    missing_label_date = decision["label_end_date"]
    prices = prices.loc[~(prices["symbol"].eq("B") & prices["session_date"].eq(missing_label_date))]

    panel = build_monthly_model_panel(prices, benchmark, _universe(), config=TEST_CONFIG)
    decision_date = pd.Timestamp(decision["observation_date"], tz="UTC")
    row = panel.loc[panel["symbol"].eq("B") & panel["decision_date"].eq(decision_date)].iloc[0]

    assert bool(row["eligible_at_decision"])
    assert not bool(row["label_available"])
    assert not bool(row["usable_for_training"])


def test_minimum_price_uses_traded_close_without_future_split_adjustments() -> None:
    prices, benchmark = _synthetic_prices()
    prices.loc[prices["symbol"].eq("A"), "adj_close"] = (
        prices.loc[prices["symbol"].eq("A"), "close"] * 0.1
    )
    traded_price = TEST_CONFIG.minimum_price * 0.5
    last_decision = build_rebalance_schedule(benchmark)["observation_date"].iloc[-1]
    prices.loc[prices["symbol"].eq("A") & prices["session_date"].eq(last_decision), "close"] = (
        traded_price
    )

    panel = build_monthly_model_panel(prices, benchmark, _universe(), config=TEST_CONFIG)
    row = panel.loc[
        panel["symbol"].eq("A") & panel["decision_date"].eq(pd.Timestamp(last_decision, tz="UTC"))
    ].iloc[0]

    assert np.isclose(row["close"], traded_price)
    assert not bool(row["eligible_at_decision"])
    assert row["exclusion_reason"] == "price_below_minimum"
