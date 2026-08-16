from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class RebalancePeriod:
    decision_date: pd.Timestamp
    execution_date: pd.Timestamp
    label_end_date: pd.Timestamp


class MonthlyRebalanceCalendar:
    """Decide after month-end close and execute at the next market open."""

    @staticmethod
    def build(market_prices: pd.DataFrame) -> list[RebalancePeriod]:
        market = market_prices.sort_values("date").copy()
        market["date"] = pd.to_datetime(market["date"])
        all_dates = pd.DatetimeIndex(market["date"].drop_duplicates())
        month_ends = market.set_index("date").resample("ME").last().dropna(subset=["close"]).index
        decisions = [all_dates[all_dates <= month_end][-1] for month_end in month_ends]
        executions: list[pd.Timestamp | None] = []
        for decision in decisions:
            later = all_dates[all_dates > decision]
            executions.append(pd.Timestamp(later[0]) if len(later) else None)

        periods: list[RebalancePeriod] = []
        for index in range(len(decisions) - 1):
            execution = executions[index]
            label_end = executions[index + 1]
            if execution is None or label_end is None:
                continue
            periods.append(
                RebalancePeriod(
                    decision_date=pd.Timestamp(decisions[index]),
                    execution_date=execution,
                    label_end_date=label_end,
                )
            )
        return periods
