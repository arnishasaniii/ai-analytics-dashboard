"""
Extra KPIs and findings for particular kinds of data, so the overview speaks
the language of the business: subscriptions (MRR, churn), stock lists (items
about to run out) and till data with times (busiest hours).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from core.insights import INFO, OPPORTUNITY, RISK, Insight, fmt_num
from core.operations import HIGH_WEEKS, LOW_WEEKS, busy_hours, has_time_of_day, looks_like_stock, stock_cover
from core.saas import detect_subscription_columns, recent_churn, subscription_stats

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
HIGH_CHURN = 5.0          # % of subscriptions lost a month


def subscription_columns(df: pd.DataFrame, cfg) -> dict | None:
    """Subscription columns when the dashboard's metric is the monthly amount and its timeline the start date."""
    if not (cfg.metric_col and cfg.agg == "sum" and cfg.date_col):
        return None
    date_cols = [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])]
    cols = detect_subscription_columns(date_cols, [cfg.metric_col])
    return cols if cols and cols["start"] == cfg.date_col else None


def subscription_view(df: pd.DataFrame, cfg):
    cols = subscription_columns(df, cfg)
    if not cols:
        return None, None
    return cols, subscription_stats(df, cols["start"], cols["end"], cols["amount"])


def subscription_insights(stats, metric_label: str) -> list:
    out = []
    if stats is None:
        return out
    done = stats.complete
    churn = recent_churn(stats)
    if churn is not None:
        lost = done["churned_mrr"].tail(6).mean() if len(done) else 0
        kind = RISK if churn >= HIGH_CHURN else INFO
        out.append(Insight(kind, "subs_churn", f"{churn:.1f}%",
                           f"On average **{churn:.1f}%** of subscriptions were cancelled each month over the last "
                           f"{min(6, len(done))} complete months, about **{fmt_num(lost)}** of MRR a month."
                           + (" That is high: most subscription businesses aim for under 5%." if kind == RISK else "")))
    if len(done) >= 2:
        last = done.iloc[-1]
        month = done.index[-1].strftime("%b %Y")
        net = last["net_new_mrr"]
        out.append(Insight(OPPORTUNITY if net >= 0 else RISK, "subs_net_new", f"{'+' if net >= 0 else ''}{fmt_num(net)}",
                           f"Net new MRR in {month}: **{fmt_num(last['new_mrr'])}** from new subscriptions minus "
                           f"**{fmt_num(last['churned_mrr'])}** cancelled."
                           + (" More was lost than won." if net < 0 else "")))
    return out


def stock_view(df: pd.DataFrame, cfg) -> pd.DataFrame | None:
    if not (cfg.date_col and cfg.category_col and cfg.metric_col and looks_like_stock(cfg.secondary_col)):
        return None
    try:
        return stock_cover(df, cfg.date_col, cfg.category_col, cfg.metric_col, cfg.secondary_col)
    except (KeyError, TypeError, ValueError):
        return None


def stock_insights(cover: pd.DataFrame | None, category_label: str) -> list:
    if cover is None or cover.empty:
        return []
    out = []
    at_risk = cover[cover["status"].isin(["out", "low"])].sort_values("weeks_cover")
    if len(at_risk):
        names = ", ".join(f"**{i}** ({'out' if r.status == 'out' else f'{r.weeks_cover:.1f} wks'})"
                          for i, r in at_risk.head(4).iterrows())
        out.append(Insight(RISK, "stock_low", f"{len(at_risk)}",
                           f"{len(at_risk)} {'item' if len(at_risk) == 1 else 'items'} will run out within {LOW_WEEKS:.0f} weeks "
                           f"at the current pace: {names}. Reorder these first.",
                           data=at_risk[["stock", "weekly_sales", "weeks_cover"]].round(1)))
    over = cover[cover["status"] == "high"]
    over = over[np.isfinite(over["weeks_cover"])].sort_values("weeks_cover", ascending=False)
    if len(over):
        names = ", ".join(f"**{i}** ({r.weeks_cover:.0f} wks)" for i, r in over.head(3).iterrows())
        out.append(Insight(OPPORTUNITY, "stock_high", f"{len(over)}",
                           f"{len(over)} {'item has' if len(over) == 1 else 'items have'} more than {HIGH_WEEKS:.0f} weeks of stock: {names}. Ordering less "
                           f"of these frees up cash.",
                           data=over[["stock", "weekly_sales", "weeks_cover"]].round(1)))
    return out


def busy_insights(df: pd.DataFrame, cfg, metric_label: str) -> list:
    if not cfg.date_col or not has_time_of_day(df[cfg.date_col]):
        return []
    grid = busy_hours(df, cfg.date_col, cfg.metric_col if cfg.agg == "sum" else None)
    if grid is None or grid.empty or grid.to_numpy().max() <= 0:
        return []
    day, hour = np.unravel_index(np.nanargmax(grid.to_numpy()), grid.shape)
    day_name, hour_val = DAYS[int(grid.index[day])], int(grid.columns[hour])
    per_day = grid.sum(axis=1)
    quiet = DAYS[int(per_day.idxmin())]
    busy = DAYS[int(per_day.idxmax())]
    ratio = per_day.max() / per_day.min() if per_day.min() > 0 else None
    return [Insight(INFO, "busy_peak", f"{DAYS[int(grid.index[day])][:3]} {hour_val:02d}:00",
                    f"The busiest hour is **{day_name} {hour_val:02d}:00–{hour_val + 1:02d}:00**. {busy} is the "
                    f"busiest day and {quiet} the quietest"
                    + (f": {busy} brings {ratio:.1f}× the {metric_label.lower()} of {quiet}." if ratio else ".")
                    + " Plan staff and stock around these times.")]


def extra_insights(df: pd.DataFrame, cfg, labels) -> list:
    _, stats = subscription_view(df, cfg)
    return (subscription_insights(stats, labels.metric) + stock_insights(stock_view(df, cfg), labels.category)
            + busy_insights(df, cfg, labels.metric) + business_insights(df, cfg, labels))


def business_insights(df: pd.DataFrame, cfg, labels) -> list:
    """Customers gone quiet, discount effect, seasonality and profit, each only when the data allows."""
    from core import business as b
    out = []
    metric = labels.metric if cfg.metric_col else "Rows"
    try:
        if cfg.date_col and cfg.entity_col and cfg.entity_col in df.columns:
            out += b.customer_insights(b.customer_groups(df, cfg.date_col, cfg.entity_col,
                                                         cfg.metric_col if cfg.agg == "sum" else None,
                                                         cfg.order_col), metric)
        numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        if cfg.metric_col:
            col = b.find_discount_column(numeric, exclude=(cfg.metric_col,))
            if col:
                out += b.discount_insights(b.discount_effect(df, col, cfg.metric_col, cfg.quantity_col,
                                                             cfg.category_col, cfg.order_col), metric)
        if cfg.date_col:
            out += b.seasonality_insights(b.seasonality(df, cfg.date_col, cfg.metric_col, cfg.agg), metric)
        if cfg.metric_col and cfg.agg == "sum":
            found = b.find_cost_column(numeric, cfg.metric_col)
            if found:
                out += b.profit_insights(b.profit_table(df, cfg.metric_col, found[0], found[1], cfg.quantity_col,
                                                        cfg.category_col), metric)
    except Exception:
        pass                                   # an extra finding must never break the analysis
    return out
