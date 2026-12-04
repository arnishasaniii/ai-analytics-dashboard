"""
Compare two versions of the same report (e.g. last month's export and this
month's): row counts, columns added or removed, totals, and what changed per group.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


class DiffError(ValueError):
    def __init__(self, code: str, **params):
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass
class FileDiff:
    rows_old: int
    rows_new: int
    cols_added: list
    cols_removed: list
    total_old: float | None
    total_new: float | None
    by_group: pd.DataFrame | None     # index = group; old, new, change, change_pct, status
    span_old: tuple | None
    span_new: tuple | None

    @property
    def total_change_pct(self) -> float | None:
        if self.total_old in (None, 0) or self.total_new is None:
            return None
        return (self.total_new - self.total_old) / abs(self.total_old) * 100


def _span(df, date_col):
    if date_col and date_col in df.columns and df[date_col].notna().any():
        return df[date_col].min(), df[date_col].max()
    return None


def compare_files(old: pd.DataFrame, new: pd.DataFrame, metric_col: str | None, group_col: str | None,
                  date_col: str | None = None, agg: str = "sum") -> FileDiff:
    """old/new are cleaned tables. metric/group columns must exist in both to compare values."""
    for col in (metric_col, group_col):
        if col and (col not in old.columns or col not in new.columns):
            raise DiffError("missing_col", col=col)
    if metric_col and not (pd.api.types.is_numeric_dtype(old[metric_col])
                           and pd.api.types.is_numeric_dtype(new[metric_col])):
        raise DiffError("not_numeric", col=metric_col)
    total_old = total_new = None
    by_group = None
    if metric_col:
        total_old, total_new = float(old[metric_col].agg(agg)), float(new[metric_col].agg(agg))
        if group_col:
            a = old.groupby(old[group_col].astype(str))[metric_col].agg(agg).rename("old")
            b = new.groupby(new[group_col].astype(str))[metric_col].agg(agg).rename("new")
            t = pd.concat([a, b], axis=1)
            status = np.where(t["old"].isna(), "new", np.where(t["new"].isna(), "gone", "changed"))
            t = t.fillna(0.0)
            t["change"] = t["new"] - t["old"]
            t["change_pct"] = (t["change"] / t["old"].abs() * 100).where(t["old"] != 0)
            status = np.where((status == "changed") & np.isclose(t["change"], 0), "same", status)
            t["status"] = status
            by_group = t.reindex(t["change"].abs().sort_values(ascending=False).index)
    return FileDiff(rows_old=len(old), rows_new=len(new),
                    cols_added=[c for c in new.columns if c not in old.columns],
                    cols_removed=[c for c in old.columns if c not in new.columns],
                    total_old=total_old, total_new=total_new, by_group=by_group,
                    span_old=_span(old, date_col), span_new=_span(new, date_col))
