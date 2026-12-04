"""
Ready-made analyses: period comparison, price/volume/mix, 80/20 (Pareto) and
customer retention cohorts. Pure pandas, no UI.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- period comparison

COMPARE_PRESETS = ("last_30", "last_90", "last_28", "day_wow", "last_month_yoy", "ytd_yoy", "custom")


def preset_ranges(preset: str, min_date: pd.Timestamp, max_date: pd.Timestamp):
    """((a_start, a_end), (b_start, b_end)) where a is the earlier period and b the later one."""
    end = pd.Timestamp(max_date).normalize()
    if preset in ("last_30", "last_90"):
        n = 30 if preset == "last_30" else 90
        b = (end - pd.Timedelta(days=n - 1), end)
        a = (b[0] - pd.Timedelta(days=n), b[0] - pd.Timedelta(days=1))
    elif preset == "last_28":
        # four whole weeks each: every weekday appears four times on both sides
        b = (end - pd.Timedelta(days=27), end)
        a = (b[0] - pd.Timedelta(days=28), b[0] - pd.Timedelta(days=1))
    elif preset == "day_wow":
        b = (end, end)
        a = (end - pd.Timedelta(days=7), end - pd.Timedelta(days=7))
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


# ---------------------------------------------------------------- budget vs actual

BUDGET_HINTS = ("budget", "target", "plan", "forecast", "quota", "goal")


def looks_like_budget(col: str | None) -> bool:
    return bool(col) and any(h in str(col).lower() for h in BUDGET_HINTS)


def budget_variance(df, group_col, actual_col, budget_col) -> pd.DataFrame:
    """Per group: budget, actual, variance (actual - budget) and variance %. Positive = over budget."""
    g = df.groupby(group_col)[[budget_col, actual_col]].sum() if group_col else \
        df[[budget_col, actual_col]].sum().to_frame("total").T
    g.columns = ["budget", "actual"]
    g["variance"] = g["actual"] - g["budget"]
    g["variance_pct"] = np.where(g["budget"] != 0, g["variance"] / g["budget"].abs() * 100, np.nan)
    return g.sort_values("variance", ascending=False)


def variance_over_time(df, date_col, actual_col, budget_col) -> pd.DataFrame:
    """Monthly budget, actual and variance %."""
    data = df.dropna(subset=[date_col])
    t = data.groupby(data[date_col].dt.to_period("M"))[[budget_col, actual_col]].sum()
    t.index = t.index.start_time
    t.columns = ["budget", "actual"]
    t["variance_pct"] = np.where(t["budget"] != 0, (t["actual"] - t["budget"]) / t["budget"].abs() * 100, np.nan)
    return t


# ---------------------------------------------------------------- marketing efficiency

MARKETING_ROLES = {
    "spend": ("spend", "cost", "ad_spend", "amount_spent"),
    "revenue": ("revenue", "conversion_value", "conv_value", "sales", "purchase_value"),
    "conversions": ("conversions", "purchases", "orders", "leads", "results"),
    "clicks": ("clicks", "link_clicks"),
    "impressions": ("impressions", "impr"),
}


def detect_marketing_columns(numeric_cols) -> dict:
    """Map marketing roles to numeric columns by name. Needs at least spend and one outcome."""
    found = {}
    for role, hints in MARKETING_ROLES.items():
        for col in numeric_cols:
            name = str(col).lower()
            if role == "spend" and ("unit" in name or "each" in name or "cogs" in name):
                continue                       # a product's cost per unit is not ad spend
            if col not in found.values() and any(h in name for h in hints):
                found[role] = col
                break
    if "spend" not in found or not ({"revenue", "conversions"} & set(found)):
        return {}
    return found


def marketing_efficiency(df, group_col, cols: dict) -> pd.DataFrame:
    used = list(cols.values())
    g = df.groupby(group_col)[used].sum() if group_col else df[used].sum().to_frame("total").T
    g = g.rename(columns={v: k for k, v in cols.items()})
    out = pd.DataFrame(index=g.index)
    out["spend"] = g["spend"]
    if "revenue" in g:
        out["revenue"] = g["revenue"]
        out["roas"] = np.where(g["spend"] > 0, g["revenue"] / g["spend"], np.nan)
    if "conversions" in g:
        out["conversions"] = g["conversions"]
        out["cpa"] = np.where((g["conversions"] > 0) & (g["spend"] > 0), g["spend"] / g["conversions"], np.nan)
    if "clicks" in g:
        out["clicks"] = g["clicks"]
        out["cpc"] = np.where((g["clicks"] > 0) & (g["spend"] > 0), g["spend"] / g["clicks"], np.nan)
        if "impressions" in g:
            out["ctr_pct"] = np.where(g["impressions"] > 0, g["clicks"] / g["impressions"] * 100, np.nan)
        if "conversions" in g:
            out["cvr_pct"] = np.where(g["clicks"] > 0, g["conversions"] / g["clicks"] * 100, np.nan)
    sort_col = "roas" if "roas" in out else "cpa"
    return out.sort_values(sort_col, ascending=sort_col == "cpa", na_position="last")


# ---------------------------------------------------------------- basket analysis

ORDER_HINTS = ("order", "invoice", "receipt", "transaction", "basket", "ticket")


def guess_order_column(df, text_cols) -> str | None:
    for col in text_cols:
        name = str(col).lower()
        if any(h in name for h in ORDER_HINTS):
            n = df[col].nunique()
            if 10 <= n < len(df):             # repeated ids = several lines per order
                return col
    return None


def basket_pairs(df, order_col, item_col, min_orders: int = 5, top: int = 25) -> pd.DataFrame | None:
    """
    Items bought together. For each pair: orders containing both, support (% of
    multi-item orders), confidence A→B and lift (>1 = bought together more than chance).
    """
    from itertools import combinations
    from collections import Counter

    baskets = df[[order_col, item_col]].dropna().drop_duplicates().groupby(order_col)[item_col].apply(
        lambda s: tuple(sorted(map(str, s))))
    n_orders = len(baskets)
    multi = baskets[baskets.map(len) > 1]
    if n_orders < 20 or len(multi) < 10:
        return None
    item_count = Counter(i for b in baskets for i in b)
    pair_count = Counter(p for b in multi for p in combinations(b[:30], 2))
    rows = []
    for (a, b), n in pair_count.items():
        if n < min_orders:
            continue
        support_ab = n / n_orders
        conf = n / item_count[a]
        lift = support_ab / ((item_count[a] / n_orders) * (item_count[b] / n_orders))
        rows.append({"item_a": a, "item_b": b, "orders": n, "support_pct": support_ab * 100,
                     "confidence_pct": conf * 100, "lift": lift})
    if not rows:
        return None
    return pd.DataFrame(rows).sort_values(["lift", "orders"], ascending=False).head(top).reset_index(drop=True)


# ---------------------------------------------------------------- targets

@dataclass
class TargetStatus:
    table: pd.DataFrame         # index=period start, actual, target, achieved_pct
    current_actual: float
    projected: float | None     # run-rate projection for an incomplete current period
    hit_rate: float             # % of complete periods that met the target


def target_progress(series: pd.Series, target: float, partial_last: bool, period_end: pd.Timestamp | None,
                    last_date: pd.Timestamp | None) -> TargetStatus | None:
    """Compare each period with a fixed target; project the current incomplete period at its run rate."""
    if series is None or len(series) == 0 or not target:
        return None
    table = pd.DataFrame({"actual": series.astype(float)})
    table["target"] = float(target)
    table["achieved_pct"] = table["actual"] / table["target"] * 100
    complete = table.iloc[:-1] if partial_last else table
    projected = None
    if partial_last and period_end is not None and last_date is not None:
        start = series.index[-1]
        elapsed = (pd.Timestamp(last_date).normalize() - start).days + 1
        total = (pd.Timestamp(period_end).normalize() - start).days + 1
        if 0 < elapsed < total:
            projected = float(series.iloc[-1]) * total / elapsed
    hit = float((complete["actual"] >= target).mean() * 100) if len(complete) else 0.0
    return TargetStatus(table=table, current_actual=float(series.iloc[-1]), projected=projected, hit_rate=hit)
