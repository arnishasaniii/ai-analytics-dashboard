"""
Business analyses that need a particular column: goals for a calendar period,
customer groups (new, active, gone quiet, lost), the effect of discounts,
seasonal patterns, and profit when there is a cost column.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from core.insights import INFO, OPPORTUNITY, RISK, Insight, fmt_num


def _pct(x: float, signed: bool = False) -> str:
    """Whole percent without a "-0"."""
    x = 0.0 if abs(x) < 0.5 else x
    return f"{x:+.0f}%" if signed else f"{x:.0f}%"

# ------------------------------------------------------------------ goals

GOAL_PERIODS = ("month", "quarter", "year")


@dataclass
class GoalStatus:
    period: str
    start: pd.Timestamp
    end: pd.Timestamp
    as_of: pd.Timestamp
    goal: float
    actual: float
    expected_now: float        # where a straight line to the goal would be today
    projected: float           # the current daily pace carried to the end of the period
    done_pct: float
    elapsed_pct: float

    @property
    def on_pace(self) -> bool:
        return self.projected >= self.goal

    @property
    def needed_per_day(self) -> float | None:
        left = (self.end - self.as_of).days
        return max(self.goal - self.actual, 0) / left if left > 0 else None


def goal_status(df: pd.DataFrame, date_col: str, metric_col: str, period: str, goal: float) -> GoalStatus | None:
    """Progress towards a total for the calendar month / quarter / year that holds the latest date."""
    if not (date_col and metric_col and goal and goal > 0 and period in GOAL_PERIODS):
        return None
    d = df.dropna(subset=[date_col])
    if d.empty:
        return None
    as_of = d[date_col].max().normalize()
    p = as_of.to_period({"month": "M", "quarter": "Q", "year": "Y"}[period])
    start, end = p.start_time.normalize(), p.end_time.normalize()
    actual = float(d.loc[d[date_col] >= start, metric_col].sum())
    days_total = (end - start).days + 1
    days_done = (as_of - start).days + 1
    elapsed = days_done / days_total
    projected = actual / days_done * days_total if days_done else actual
    return GoalStatus(period, start, end, as_of, float(goal), actual, goal * elapsed, projected,
                      actual / goal * 100, elapsed * 100)


# ------------------------------------------------------------------ customers

SEGMENTS = ("new", "active", "at_risk", "lost")


@dataclass
class CustomerGroups:
    table: pd.DataFrame        # per customer: first, last, purchases, value, days_since, segment
    summary: pd.DataFrame      # per segment: customers, share, value
    gap_days: int              # typical days between purchases for repeat customers
    value_trend: pd.Series     # value per active customer per month


def customer_groups(df: pd.DataFrame, date_col: str, entity_col: str, metric_col: str | None,
                    order_col: str | None = None) -> CustomerGroups | None:
    d = df.dropna(subset=[date_col, entity_col])
    if d.empty or d[entity_col].nunique() < 10:
        return None
    as_of = d[date_col].max().normalize()
    visit = d[order_col] if order_col and order_col in d.columns else d[date_col].dt.normalize()
    value = d[metric_col] if metric_col else pd.Series(1.0, index=d.index)
    g = d.assign(_visit=visit, _value=value).groupby(entity_col)
    t = pd.DataFrame({"first": g[date_col].min(), "last": g[date_col].max(),
                      "purchases": g["_visit"].nunique(), "value": g["_value"].sum()})
    t["days_since"] = (as_of - t["last"].dt.normalize()).dt.days
    repeat = t[t["purchases"] > 1]
    spans = ((repeat["last"] - repeat["first"]).dt.days / (repeat["purchases"] - 1)) if len(repeat) else pd.Series([30])
    gap = int(np.clip(spans.median() if len(spans) else 30, 7, 120))
    new_since = as_of - pd.Timedelta(days=gap)
    t["segment"] = np.select(
        [(t["first"] >= new_since), t["days_since"] <= 2 * gap, t["days_since"] <= 4 * gap],
        ["new", "active", "at_risk"], "lost")
    s = t.groupby("segment").agg(customers=("value", "size"), value=("value", "sum")).reindex(SEGMENTS).fillna(0)
    s["share"] = s["customers"] / s["customers"].sum() * 100
    month = d[date_col].dt.to_period("M")
    per_month = d.assign(_value=value).groupby(month).agg(v=("_value", "sum"), c=(entity_col, "nunique"))
    trend = (per_month["v"] / per_month["c"]).rename("value_per_customer")
    trend.index = trend.index.to_timestamp()
    return CustomerGroups(table=t, summary=s, gap_days=gap, value_trend=trend)


def customer_insights(cg: CustomerGroups | None, metric_label: str) -> list:
    if cg is None:
        return []
    t = cg.table
    quiet = t[(t["segment"] == "at_risk") & (t["value"] >= t["value"].median()) & (t["purchases"] > 1)]
    out = []
    if len(quiet) >= 3:
        out.append(Insight(RISK, "customers_quiet", f"{len(quiet):,}",
                           f"**{len(quiet):,} good customers have gone quiet**: they bought regularly (worth "
                           f"**{fmt_num(quiet['value'].sum())}** in {metric_label.lower()} so far) but not in the last "
                           f"{2 * cg.gap_days} days. A reminder or offer could bring them back.",
                           data=quiet.sort_values("value", ascending=False).head(20)[["purchases", "value", "days_since"]]))
    new = int(cg.summary.loc["new", "customers"])
    if new:
        out.append(Insight(INFO, "customers_new", f"{new:,}",
                           f"**{new:,} new customers** bought for the first time in the last {cg.gap_days} days."))
    return out


# ------------------------------------------------------------------ discounts

DISCOUNT_WORDS = ("discount", "promo", "markdown", "coupon_value", "rebate")


def find_discount_column(numeric_cols: list, exclude=()) -> str | None:
    return next((c for c in numeric_cols if c not in exclude and any(w in str(c).lower() for w in DISCOUNT_WORDS)), None)


def discount_effect(df: pd.DataFrame, discount_col: str, metric_col: str, quantity_col: str | None,
                    group_col: str | None, order_col: str | None = None) -> dict | None:
    """
    Describe discounted vs full-price sales. This is a comparison of *different* sales, not an
    experiment: it can't show what a discount caused, only how the two groups differ.

    With an order ID the unit is the order (an order counts as discounted if any of its lines has a
    discount), which avoids the bias of order-level discount columns that are filled on one line only.
    """
    d = df.dropna(subset=[discount_col, metric_col])
    qty = quantity_col if quantity_col and quantity_col in d.columns else None
    unit = "row"
    if order_col and order_col in d.columns and d[order_col].notna().any():
        d = d.dropna(subset=[order_col])
        agg = {metric_col: "sum", discount_col: "max"}
        if qty:
            agg[qty] = "sum"
        if d[order_col].nunique() < len(d):
            unit = "order"
            first_group = d.groupby(order_col)[group_col].first() if group_col and group_col in d.columns else None
            d = d.groupby(order_col).agg(agg)
            if first_group is not None:
                d[group_col] = first_group
        else:
            unit = "order"
    on, off = d[d[discount_col] > 0], d[d[discount_col] <= 0]
    if len(on) < 20 or len(off) < 20:
        return None
    rows = {}
    for name, part in (("with", on), ("without", off)):
        rows[name] = {"rows": len(part), "share": len(part) / len(d) * 100,
                      "value_per_row": part[metric_col].mean(),
                      "qty_per_row": part[qty].mean() if qty else np.nan,
                      "value_per_unit": part[metric_col].sum() / part[qty].sum() if qty and part[qty].sum() else np.nan,
                      "avg_discount": part[discount_col].mean()}
    summary = pd.DataFrame(rows).T
    by_group = None
    if group_col and group_col in d.columns:
        share = (on.groupby(group_col)[metric_col].sum() / d.groupby(group_col)[metric_col].sum() * 100).fillna(0)
        by_group = share.sort_values(ascending=False).rename("discounted_share")
    return {"summary": summary, "by_group": by_group, "unit": unit, "n": len(d)}


def discount_insights(eff: dict | None, metric_label: str) -> list:
    """An association, worded as one: never 'pays for itself', never 'caused'."""
    if not eff:
        return []
    s = eff["summary"]
    w, wo = s.loc["with"], s.loc["without"]
    if not wo["value_per_row"]:
        return []
    unit = "orders" if eff.get("unit") == "order" else "sales"
    value_diff = (w["value_per_row"] / wo["value_per_row"] - 1) * 100
    higher = "higher" if value_diff >= 0 else "lower"
    text = (f"Discounted {unit} ({_pct(w['share'])} of {unit}) had an average {metric_label.lower()} of "
            f"{fmt_num(w['value_per_row'])}, {_pct(abs(value_diff))} {higher} than full-price {unit} "
            f"({fmt_num(wo['value_per_row'])})")
    if not np.isnan(w["qty_per_row"]) and wo["qty_per_row"]:
        text += f", with {w['qty_per_row']:.2f} vs {wo['qty_per_row']:.2f} units each"
    text += (". This compares different " + unit + ", so it does not show what the discount itself changed: "
             "for that, compare the same products before and during a discount.")
    return [Insight(INFO, "discount_effect", _pct(value_diff, True), text,
                    data=s[["rows", "share", "value_per_row", "qty_per_row"]].rename(index={
                        "with": "With a discount", "without": "Full price"}),
                    params={"unit": unit, "n": int(eff.get("n", 0))})]


# ------------------------------------------------------------------ seasonality and holidays

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def seasonality(df: pd.DataFrame, date_col: str, metric_col: str | None, agg: str = "sum") -> dict:
    """
    {"month": index by month of year, "weekday": index by weekday}; 100 = an average month/day.
    Months need 13+ months of data, weekdays 4+ weeks of daily data. Missing patterns are left out.
    """
    out = {}
    d = df.dropna(subset=[date_col])
    if d.empty:
        return out
    vals = d[metric_col] if metric_col else pd.Series(1.0, index=d.index)
    span = (d[date_col].max() - d[date_col].min()).days
    if span >= 395:
        monthly = vals.groupby(d[date_col].dt.to_period("M")).agg(agg if metric_col else "sum")
        # leave out the first and last months, which are usually incomplete
        monthly = monthly.iloc[1:-1].astype(float)
        if agg == "sum" or not metric_col:
            monthly = monthly / monthly.index.days_in_month        # per day: February is not "low" for being short
        # take out growth or decline first (a straight line through the log values), so a shop that grew
        # all year doesn't look like it has a "December peak"
        pos = monthly[monthly > 0]
        if len(pos) >= 12:
            x = np.arange(len(monthly))
            slope, icpt = np.polyfit(x[monthly.to_numpy() > 0], np.log(pos.to_numpy()), 1)
            monthly = monthly / np.exp(icpt + slope * x)
        by_moy = monthly.groupby(monthly.index.month).mean()
        if len(by_moy) >= 10 and by_moy.mean():
            out["month"] = (by_moy / by_moy.mean() * 100).rename(lambda m: MONTHS[m - 1])
    daily = vals.groupby(d[date_col].dt.normalize()).agg(agg if metric_col else "sum")
    if len(daily) >= 28 and daily.index.to_series().diff().dt.days.median() == 1:
        by_wd = daily.groupby(daily.index.dayofweek).mean()
        if len(by_wd) == 7 and by_wd.mean():
            out["weekday"] = (by_wd / by_wd.mean() * 100).rename(lambda i: WEEKDAYS[i])
    return out


def seasonality_insights(season: dict, metric_label: str) -> list:
    m = season.get("month")
    if m is None:
        return []
    hi, lo = m.idxmax(), m.idxmin()
    if m[hi] - m[lo] < 20:
        return []
    return [Insight(INFO, "seasonality", f"{hi} {_pct(m[hi] - 100, True)}",
                    f"{metric_label} follows a yearly pattern: **{hi}** is typically **{_pct(m[hi] - 100, True)}** "
                    f"against an average month and **{lo}** **{_pct(m[lo] - 100, True)}**, after allowing for overall "
                    f"growth. Plan stock, staff and budgets for it.")]


def holidays_between(country: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """Public holidays (date -> name) for a country code, using the free 'holidays' package."""
    try:
        import holidays as hol
        try:
            cal = hol.country_holidays(country, years=range(start.year, end.year + 1), language="en_US")
        except Exception:
            cal = hol.country_holidays(country, years=range(start.year, end.year + 1))
    except Exception:
        return pd.Series(dtype=object)
    s = pd.Series({pd.Timestamp(k): v for k, v in cal.items()}).sort_index()
    return s[(s.index >= start.normalize()) & (s.index <= end.normalize())]


def holiday_outlook(history: pd.Series, future_index, country: str, freq: str) -> list:
    """
    Public holidays that fall in the forecast periods, each with how the same holiday's period went in the
    past (its value against the two periods either side, in %), when the history covers it.
    history: complete periods (index = period start); freq: a pandas period code such as "W-SUN" or "M".
    """
    if not country or history is None or len(history) < 5 or not len(future_index):
        return []
    fut_start = pd.Timestamp(future_index[0])
    fut_end = pd.Period(future_index[-1], freq).end_time
    hol = holidays_between(country, history.index[0], fut_end)
    if hol.empty:
        return []
    coming = hol[(hol.index >= fut_start) & (hol.index <= fut_end)]
    past = hol[hol.index < fut_start]
    starts = history.index
    out = []
    for when, name in coming.items():
        effects = []
        for p_when in past[past == name].index:
            start = p_when.to_period(freq).start_time
            if start not in starts:
                continue
            i = starts.get_loc(start)
            around = [history.iloc[j] for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < len(history)]
            base = float(np.median(around)) if around else 0.0
            if base:
                effects.append(history.iloc[i] / base * 100 - 100)
        out.append({"name": str(name), "date": when, "effect": float(np.mean(effects)) if effects else None})
    return out


# ------------------------------------------------------------------ profit

COST_WORDS = ("cost", "cogs")


def find_cost_column(numeric_cols: list, metric_col: str | None) -> tuple | None:
    """(column, is_per_unit) for a cost column that can be taken off the metric, else None."""
    for c in numeric_cols:
        name = str(c).lower()
        if c == metric_col or not any(w in name for w in COST_WORDS) or "per_click" in name or "cpc" in name:
            continue
        return c, ("unit" in name or "per_item" in name or name.endswith("_each"))
    return None


def profit_table(df: pd.DataFrame, metric_col: str, cost_col: str, per_unit: bool, quantity_col: str | None,
                 group_col: str | None) -> pd.DataFrame | None:
    if per_unit and not (quantity_col and quantity_col in df.columns):
        return None
    d = df.dropna(subset=[metric_col, cost_col])
    cost = d[cost_col] * d[quantity_col] if per_unit else d[cost_col]
    d = d.assign(_cost=cost)
    keys = d[group_col] if group_col and group_col in d.columns else pd.Series("All", index=d.index)
    t = d.groupby(keys).agg(revenue=(metric_col, "sum"), cost=("_cost", "sum"))
    t["profit"] = t["revenue"] - t["cost"]
    t["margin_pct"] = np.where(t["revenue"] != 0, t["profit"] / t["revenue"] * 100, np.nan)
    t["revenue_share"] = t["revenue"] / t["revenue"].sum() * 100
    t["profit_share"] = t["profit"] / t["profit"].sum() * 100 if t["profit"].sum() else np.nan
    return t.sort_values("profit", ascending=False)


def profit_insights(t: pd.DataFrame | None, metric_label: str) -> list:
    if t is None or len(t) < 2:
        return []
    total_margin = t["profit"].sum() / t["revenue"].sum() * 100 if t["revenue"].sum() else 0
    out = [Insight(INFO, "profit_total", _pct(total_margin),
                   f"After costs, **{fmt_num(t['profit'].sum())}** profit on **{fmt_num(t['revenue'].sum())}** "
                   f"{metric_label.lower()}: an overall margin of **{_pct(total_margin)}**.")]
    gap = (t["revenue_share"] - t["profit_share"]).sort_values(ascending=False)
    worst = gap.index[0]
    if gap.iloc[0] >= 5:
        r = t.loc[worst]
        out.append(Insight(RISK, "profit_low", _pct(r["margin_pct"]),
                           f"**{worst}** brings **{_pct(r['revenue_share'])}** of {metric_label.lower()} but only "
                           f"**{_pct(r['profit_share'])}** of profit (margin {_pct(r['margin_pct'])}). "
                           f"Check its price or cost."))
    return out
