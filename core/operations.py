"""Operations views: weeks of stock cover, and when sales happen (weekday x hour)."""

from __future__ import annotations

import numpy as np
import pandas as pd

STOCK_WORDS = ("stock", "inventory", "on_hand", "onhand", "soh")
LOW_WEEKS, HIGH_WEEKS = 2.0, 12.0


def looks_like_stock(col: str | None) -> bool:
    return bool(col) and any(w in str(col).lower() for w in STOCK_WORDS)


def stock_cover(df: pd.DataFrame, date_col: str, group_col: str, sales_col: str, stock_col: str,
                weeks: int = 8) -> pd.DataFrame | None:
    """
    Per group: stock at the latest date, average weekly sales over the last `weeks`
    weeks, and how many weeks the stock lasts at that pace.
    """
    d = df.dropna(subset=[date_col])
    if d.empty or group_col not in d.columns:
        return None
    latest = d[date_col].max()
    stock = d[d[date_col] == latest].groupby(group_col)[stock_col].sum()
    window = d[d[date_col] > latest - pd.Timedelta(weeks=weeks)]
    span_weeks = max(((window[date_col].max() - window[date_col].min()).days + 7) / 7, 1)
    weekly = window.groupby(group_col)[sales_col].sum() / span_weeks
    t = pd.concat([stock.rename("stock"), weekly.rename("weekly_sales")], axis=1).fillna(0.0)
    t["weeks_cover"] = np.where(t["weekly_sales"] > 0, t["stock"] / t["weekly_sales"], np.inf)
    t["status"] = np.select([t["stock"] <= 0, t["weeks_cover"] < LOW_WEEKS, t["weeks_cover"] > HIGH_WEEKS],
                            ["out", "low", "high"], "ok")
    t.index = t.index.astype(str)
    return t.sort_values("weeks_cover")


def has_time_of_day(dates: pd.Series) -> bool:
    d = dates.dropna()
    if d.empty:
        return False
    sample = d.head(5000)
    return bool(((sample.dt.hour != 0) | (sample.dt.minute != 0)).mean() > 0.5)


def busy_hours(df: pd.DataFrame, date_col: str, value_col: str | None) -> pd.DataFrame | None:
    """Weekday (rows, Mon first) x hour (columns): average value (or rows) per day of that weekday."""
    d = df.dropna(subset=[date_col])
    if d.empty:
        return None
    vals = d[value_col] if value_col else pd.Series(1.0, index=d.index)
    grid = vals.groupby([d[date_col].dt.dayofweek, d[date_col].dt.hour]).sum().unstack(fill_value=0.0)
    days_per_weekday = d[date_col].dt.normalize().drop_duplicates().dt.dayofweek.value_counts()
    grid = grid.div(days_per_weekday.reindex(grid.index).replace(0, np.nan), axis=0)
    return grid.reindex(columns=range(int(grid.columns.min()), int(grid.columns.max()) + 1), fill_value=0.0)
