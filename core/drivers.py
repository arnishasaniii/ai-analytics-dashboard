"""
"Why did it change?": split the change between the last two complete periods
into the contribution of each group (category, segment...).

Only for summed metrics: with sums the group changes add up exactly to the
total change, so the contributions are honest. Averages don't decompose that way.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from core.metrics import GRANULARITIES


@dataclass
class Drivers:
    dimension: str
    table: pd.DataFrame          # index = group; previous, current, change, change_pct, share_of_change
    total_change: float
    explained_by_top: float      # share of the total change explained by the top 3 movers in its direction


def change_drivers(df: pd.DataFrame, date_col: str, metric_col: str, group_col: str, granularity: str,
                   current_start: pd.Timestamp, previous_start: pd.Timestamp) -> Drivers | None:
    if not (date_col and metric_col and group_col) or group_col not in df.columns:
        return None
    data = df.dropna(subset=[date_col])
    if data.empty:
        return None
    period = data[date_col].dt.to_period(GRANULARITIES[granularity]).dt.start_time
    cur = data[period == pd.Timestamp(current_start)].groupby(group_col)[metric_col].sum()
    prev = data[period == pd.Timestamp(previous_start)].groupby(group_col)[metric_col].sum()
    if cur.empty and prev.empty:
        return None
    t = pd.concat([prev.rename("previous"), cur.rename("current")], axis=1).fillna(0.0)
    t["change"] = t["current"] - t["previous"]
    total = float(t["change"].sum())
    t["change_pct"] = np.where(t["previous"] != 0, t["change"] / t["previous"].abs() * 100, np.nan)
    t["share_of_change"] = t["change"] / total * 100 if total else np.nan
    t = t.reindex(t["change"].abs().sort_values(ascending=False).index)
    t.index = t.index.astype(str)
    same_direction = t[np.sign(t["change"]) == np.sign(total)] if total else t.iloc[0:0]
    explained = float(same_direction["change"].head(3).sum() / total * 100) if total else 0.0
    return Drivers(dimension=group_col, table=t, total_change=total, explained_by_top=explained)


def top_movers(d: Drivers, n: int = 3) -> list:
    """[(group, change)] of the biggest movers in the direction of the total change."""
    if d is None or not d.total_change:
        return []
    same = d.table[np.sign(d.table["change"]) == np.sign(d.total_change)]
    return [(str(i), float(v)) for i, v in same["change"].head(n).items() if v]
