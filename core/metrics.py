"""Time-series aggregation and period-over-period comparison."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

GRANULARITIES = {"day": "D", "week": "W-SUN", "month": "M", "quarter": "Q"}
AGGREGATIONS = {"sum": "Sum", "mean": "Average"}


def auto_granularity(dates: pd.Series) -> str:
    """Pick a sensible default from the span and spacing of the dates."""
    d = pd.Series(pd.to_datetime(dates.dropna().unique())).sort_values()
    if len(d) < 2:
        return "day"
    median_gap = d.diff().dt.days.median()
    span = (d.iloc[-1] - d.iloc[0]).days
    if median_gap >= 80:
        return "quarter"
    if median_gap >= 25:
        return "month"
    if median_gap >= 6:
        return "week"
    if span <= 62:
        return "day"
    if span <= 800:          # up to ~2 years of daily data reads best weekly
        return "week"
    return "month"


@dataclass
class PeriodSeries:
    values: pd.Series            # indexed by period start (Timestamp), gaps filled
    granularity: str
    partial_first: bool
    partial_last: bool

    @property
    def complete(self) -> pd.Series:
        v = self.values
        if self.partial_last:
            v = v.iloc[:-1]
        if self.partial_first:
            v = v.iloc[1:]
        return v


def aggregate_periods(df: pd.DataFrame, date_col: str, metric_col: str | None,
                      granularity: str = "week", agg: str = "sum") -> PeriodSeries | None:
    """
    Aggregate the metric (or the row count when metric_col is None) per period.
    A period is 'partial' when the data does not cover its first or last day.
    """
    if not date_col or date_col not in df.columns:
        return None
    data = df.dropna(subset=[date_col])
    if data.empty:
        return None
    freq = GRANULARITIES[granularity]
    periods = data[date_col].dt.to_period(freq)
    if metric_col:
        grouped = data[metric_col].groupby(periods).agg(agg)
    else:
        grouped = periods.value_counts().sort_index()
    full_range = pd.period_range(periods.min(), periods.max(), freq=freq)
    grouped = grouped.reindex(full_range)
    if agg == "sum" or not metric_col:
        grouped = grouped.fillna(0)

    first_day, last_day = data[date_col].min().normalize(), data[date_col].max().normalize()
    partial_first = first_day > full_range[0].start_time.normalize()
    partial_last = last_day < full_range[-1].end_time.normalize()
    # a single period can't be both "first" and "last" partial in a useful way
    if len(full_range) == 1:
        partial_first = False

    values = pd.Series(grouped.values, index=full_range.start_time, name=metric_col or "rows")
    return PeriodSeries(values=values, granularity=granularity,
                        partial_first=bool(partial_first), partial_last=bool(partial_last))


@dataclass
class PeriodComparison:
    current_start: pd.Timestamp
    previous_start: pd.Timestamp
    current: float
    previous: float
    pct_change: float | None
    excluded_partial: pd.Timestamp | None   # start of the partial period left out, if any


def period_over_period(ps: PeriodSeries | None) -> PeriodComparison | None:
    """
    Compare the last two complete periods. Daily data is compared like for like: the last day
    against the same weekday a week earlier (a Monday is not compared with a Sunday).
    """
    if ps is None:
        return None
    complete = ps.values.iloc[:-1] if ps.partial_last else ps.values
    complete = complete.dropna()
    if len(complete) < 2:
        return None
    back = 2
    if ps.granularity == "day":
        week_ago = complete.index[-1] - pd.Timedelta(days=7)
        if week_ago in complete.index:
            back = len(complete) - complete.index.get_loc(week_ago)
    cur, prev = complete.iloc[-1], complete.iloc[-back]
    pct = (cur - prev) / abs(prev) * 100 if prev else None
    return PeriodComparison(
        current_start=complete.index[-1], previous_start=complete.index[-back],
        current=float(cur), previous=float(prev),
        pct_change=None if pct is None or np.isnan(pct) else float(pct),
        excluded_partial=ps.values.index[-1] if ps.partial_last else None,
    )


def period_label(start: pd.Timestamp, granularity: str) -> str:
    if granularity == "day":
        return start.strftime("%d %b %Y")
    if granularity == "week":
        return f"week of {start.strftime('%d %b %Y')}"
    if granularity == "month":
        return start.strftime("%b %Y")
    return f"Q{start.quarter} {start.year}"
