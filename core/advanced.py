"""
Ready-made analyses: period comparison, price/volume/mix, 80/20 (Pareto) and
customer retention cohorts. Pure pandas, no UI.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- period comparison

COMPARE_PRESETS = ("last_30", "last_90", "last_month_yoy", "ytd_yoy", "custom")


def preset_ranges(preset: str, min_date: pd.Timestamp, max_date: pd.Timestamp):
    """((a_start, a_end), (b_start, b_end)) where a is the earlier period and b the later one."""
    end = pd.Timestamp(max_date).normalize()
    if preset in ("last_30", "last_90"):
        n = 30 if preset == "last_30" else 90
        b = (end - pd.Timedelta(days=n - 1), end)
        a = (b[0] - pd.Timedelta(days=n), b[0] - pd.Timedelta(days=1))
    elif preset == "last_month_yoy":
        # last complete month (or the current one if the data ends on its last day)
        month_end = end if (end + pd.Timedelta(days=1)).day == 1 else end.replace(day=1) - pd.Timedelta(days=1)
        b = (month_end.replace(day=1), month_end)
        a = (b[0] - pd.DateOffset(years=1), b[1] - pd.DateOffset(years=1))
    elif preset == "ytd_yoy":
        b = (end.replace(month=1, day=1), end)
        a = (b[0] - pd.DateOffset(years=1), end - pd.DateOffset(years=1))
    else:
        raise ValueError(preset)
    return (pd.Timestamp(a[0]), pd.Timestamp(a[1])), (pd.Timestamp(b[0]), pd.Timestamp(b[1]))


def _between(df, date_col, rng):
    start, end = rng
    d = df[date_col]
    return df[(d >= start) & (d < pd.Timestamp(end) + pd.Timedelta(days=1))]


@dataclass
class Comparison:
    a_range: tuple
    b_range: tuple
    a_total: float
    b_total: float
    a_rows: int
    b_rows: int
    by_group: pd.DataFrame | None = None       # index=group, cols a, b, change, change_pct, contribution_pct
    covered: bool = True                       # False when period a has no data (e.g. no prior year)

    @property
    def change(self) -> float:
        return self.b_total - self.a_total

    @property
    def change_pct(self) -> float | None:
        return self.change / abs(self.a_total) * 100 if self.a_total else None


def compare_periods(df, date_col, metric_col, a_range, b_range, group_col=None, agg="sum") -> Comparison:
    da, db = _between(df, date_col, a_range), _between(df, date_col, b_range)
    if metric_col:
        a_total = float(da[metric_col].agg(agg)) if len(da) else 0.0
        b_total = float(db[metric_col].agg(agg)) if len(db) else 0.0
    else:
        a_total, b_total = float(len(da)), float(len(db))
    by = None
    if group_col:
        if metric_col:
            ga, gb = da.groupby(group_col)[metric_col].agg(agg), db.groupby(group_col)[metric_col].agg(agg)
        else:
            ga, gb = da.groupby(group_col).size(), db.groupby(group_col).size()
        by = pd.DataFrame({"a": ga, "b": gb}).fillna(0.0)
        by["change"] = by["b"] - by["a"]
        by["change_pct"] = np.where(by["a"] != 0, by["change"] / by["a"].abs() * 100, np.nan)
        total_change = b_total - a_total
        by["contribution_pct"] = by["change"] / abs(total_change) * 100 if total_change and agg == "sum" else np.nan
        by = by.sort_values("change", key=lambda s: s.abs(), ascending=False)
    return Comparison(a_range, b_range, a_total, b_total, len(da), len(db), by, covered=len(da) > 0)


# ---------------------------------------------------------------- price / volume / mix

@dataclass
class PVM:
    a_revenue: float
    b_revenue: float
    volume: float
    mix: float
    price: float
    new_items: float           # revenue of items sold only in period b
    lost_items: float          # revenue of items sold only in period a (negative effect)
    table: pd.DataFrame = field(default_factory=pd.DataFrame)

    @property
    def bridge(self) -> list:
        """Ordered (label_key, value) steps from period a revenue to period b revenue."""
        return [("pvm_start", self.a_revenue), ("pvm_volume", self.volume), ("pvm_mix", self.mix),
                ("pvm_price", self.price), ("pvm_new", self.new_items), ("pvm_lost", -self.lost_items),
                ("pvm_end", self.b_revenue)]


def price_volume_mix(df, date_col, item_col, revenue_col, qty_col, a_range, b_range) -> PVM | None:
    """
    Revenue change between two periods split into volume, mix and price effects
    (standard decomposition on items sold in both periods), plus new and lost items.
    For common items:  R_b - R_a = volume + mix + price, exactly.
    """
    da, db = _between(df, date_col, a_range), _between(df, date_col, b_range)
    if da.empty or db.empty:
        return None
    ga = da.groupby(item_col)[[revenue_col, qty_col]].sum()
    gb = db.groupby(item_col)[[revenue_col, qty_col]].sum()
    ga, gb = ga[ga[qty_col] > 0], gb[gb[qty_col] > 0]
    common = ga.index.intersection(gb.index)
    if len(common) == 0:
        return None
    qa, qb = ga.loc[common, qty_col], gb.loc[common, qty_col]
    pa, pb = ga.loc[common, revenue_col] / qa, gb.loc[common, revenue_col] / qb
    Qa, Qb = qa.sum(), qb.sum()
    sa, sb = qa / Qa, qb / Qb
    volume = float((Qb - Qa) * (sa * pa).sum())
    mix_i = Qb * (sb - sa) * pa
    price_i = qb * (pb - pa)
    new_items = float(gb.loc[gb.index.difference(ga.index), revenue_col].sum())
    lost_items = float(ga.loc[ga.index.difference(gb.index), revenue_col].sum())
    table = pd.DataFrame({
        "qty_a": qa, "qty_b": qb, "price_a": pa, "price_b": pb,
        "volume": (qb - qa) * pa - mix_i, "mix": mix_i, "price": price_i,
    })
    table["total"] = table["volume"] + table["mix"] + table["price"]
    return PVM(a_revenue=float(ga[revenue_col].sum()), b_revenue=float(gb[revenue_col].sum()),
               volume=volume, mix=float(mix_i.sum()), price=float(price_i.sum()),
               new_items=new_items, lost_items=lost_items,
               table=table.sort_values("total", key=lambda s: s.abs(), ascending=False))


# ---------------------------------------------------------------- 80/20

@dataclass
class Pareto:
    table: pd.DataFrame        # index=group, value, share_pct, cumulative_pct
    n_groups: int
    n_for_80: int

    @property
    def pct_groups_for_80(self) -> float:
        return self.n_for_80 / self.n_groups * 100 if self.n_groups else 0.0


def pareto(values: pd.Series) -> Pareto | None:
    s = values.dropna()
    s = s[s > 0].sort_values(ascending=False)
    if len(s) < 3 or s.sum() <= 0:
        return None
    share = s / s.sum() * 100
    cum = share.cumsum()
    n80 = int((cum < 80).sum()) + 1
    table = pd.DataFrame({"value": s, "share_pct": share, "cumulative_pct": cum})
    return Pareto(table=table, n_groups=len(s), n_for_80=min(n80, len(s)))


# ---------------------------------------------------------------- retention cohorts

@dataclass
class Cohorts:
    sizes: pd.Series            # index=cohort month (Timestamp), customers
    retention: pd.DataFrame     # index=cohort month, columns=months since first (0..n), values=% active
    customers: int
    repeat_rate: float          # % of customers with activity in more than one month


def retention_cohorts(df, entity_col, date_col, max_months: int = 12) -> Cohorts | None:
    """Monthly cohorts by first activity; cell = % of the cohort active N months later."""
    data = df[[entity_col, date_col]].dropna()
    if data.empty or data[entity_col].nunique() < 10:
        return None
    month = data[date_col].dt.to_period("M")
    first = month.groupby(data[entity_col]).transform("min")
    age = (month - first).apply(lambda d: d.n).astype(int)
    active = pd.DataFrame({"cohort": first, "age": age, "entity": data[entity_col]}).drop_duplicates()
    active = active[active["age"] <= max_months]
    counts = active.groupby(["cohort", "age"])["entity"].nunique().unstack(fill_value=0)
    sizes = counts[0]
    retention = counts.div(sizes, axis=0) * 100
    # hide cells in the future (cohort too young to have reached that age)
    last = month.max()
    for cohort in retention.index:
        max_age = (last - cohort).n
        retention.loc[cohort, retention.columns > max_age] = np.nan
    retention.index = retention.index.to_timestamp()
    sizes.index = sizes.index.to_timestamp()
    months_per_entity = month.groupby(data[entity_col]).nunique()
    return Cohorts(sizes=sizes, retention=retention, customers=int(len(months_per_entity)),
                   repeat_rate=float((months_per_entity > 1).mean() * 100))
