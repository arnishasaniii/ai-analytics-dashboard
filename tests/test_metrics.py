import pandas as pd
import pytest

from core.cleaning import clean_data
from core.metrics import aggregate_periods, auto_granularity, period_over_period


def daily(start, days, value=1.0):
    return pd.DataFrame({"date": pd.date_range(start, periods=days, freq="D"), "v": value})


def test_incomplete_last_week_is_excluded(fmcg_raw):
    df, _ = clean_data(fmcg_raw, fmcg_mode=True)
    ps = aggregate_periods(df, "date", "revenue", "week")
    # 2026-01-05 is a Monday; 59 days -> 8 full weeks + 3 days
    assert ps.partial_last and not ps.partial_first
    cmp = period_over_period(ps)
    assert cmp.excluded_partial == pd.Timestamp("2026-03-02")
    assert cmp.current == cmp.previous           # constant daily sales -> flat, not a fake -57% drop
    assert cmp.pct_change == pytest.approx(0)


def test_complete_last_period_is_used():
    ps = aggregate_periods(daily("2026-01-01", 59), "date", "v", "month")   # Jan + Feb, both complete
    assert not ps.partial_last
    cmp = period_over_period(ps)
    assert (cmp.previous, cmp.current) == (31, 28)
    assert cmp.excluded_partial is None


def test_partial_first_period_flagged():
    ps = aggregate_periods(daily("2026-01-15", 46), "date", "v", "month")
    assert ps.partial_first
    assert list(ps.complete.index) == [pd.Timestamp("2026-02-01")]


def test_gaps_are_zero_for_sum_and_nan_for_mean():
    df = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-03-31"]), "v": [5.0, 7.0]})
    assert aggregate_periods(df, "date", "v", "month", "sum").values.tolist() == [5, 0, 7]
    means = aggregate_periods(df, "date", "v", "month", "mean").values
    assert means.isna().sum() == 1


def test_not_enough_periods():
    assert period_over_period(aggregate_periods(daily("2026-01-01", 5), "date", "v", "month")) is None


def test_row_count_when_no_metric():
    ps = aggregate_periods(daily("2026-01-01", 14), "date", None, "day")
    assert ps.values.sum() == 14


@pytest.mark.parametrize("days,freq,expected", [
    (30, "D", "day"), (120, "D", "week"), (700, "D", "week"), (1200, "D", "month"),
    (40, "W", "week"), (24, "MS", "month"), (12, "QS", "quarter"),
])
def test_auto_granularity(days, freq, expected):
    assert auto_granularity(pd.Series(pd.date_range("2024-01-01", periods=days, freq=freq))) == expected
