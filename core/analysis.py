"""
One place that turns (cleaned data + column choices + filters) into everything
the dashboard and the PDF show. Computed once per rerun (and cached by the app).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from core.anomalies import MIN_POINTS, detect_anomalies
from core.commerce import has_orders, order_series, order_table, returning_flags
from core.insights import (Labels, anomaly_insights, category_growth_table, category_totals, fmt_num,
                           generate_insights)
from core.operations import looks_like_stock
from core.metrics import (GRANULARITIES, PeriodComparison, PeriodSeries, aggregate_periods,
                          period_label, period_over_period)

OTHER_LABEL = "Other"


def label_for(col: str | None) -> str | None:
    return col.replace("_", " ").strip().capitalize() if col else None


@dataclass(frozen=True)
class ColumnConfig:
    date_col: str | None = None
    metric_col: str | None = None
    category_col: str | None = None
    segment_col: str | None = None
    secondary_col: str | None = None
    agg: str = "sum"
    entity_col: str | None = None          # customer / client / user id, for retention cohorts
    quantity_col: str | None = None        # units sold, for price / volume / mix
    order_col: str | None = None           # order / invoice id, for basket analysis

    def labels(self) -> Labels:
        return Labels(metric=label_for(self.metric_col) or "Metric",
                      category=label_for(self.category_col) or "Category",
                      segment=label_for(self.segment_col) or "Segment",
                      secondary=label_for(self.secondary_col) or "Secondary metric")


@dataclass(frozen=True)
class Filters:
    date_range: tuple | None = None                 # (start date, end date)
    categories: tuple | None = None                 # selected values, None = all
    segments: tuple | None = None


def apply_filters(df: pd.DataFrame, cfg: ColumnConfig, flt: Filters) -> pd.DataFrame:
    out = df
    if cfg.date_col and flt.date_range:
        start, end = (pd.Timestamp(d) for d in flt.date_range)
        d = out[cfg.date_col]
        out = out[(d >= start) & (d < end + pd.Timedelta(days=1))]
    if cfg.category_col and flt.categories is not None:
        out = out[out[cfg.category_col].isin(flt.categories)]
    if cfg.segment_col and flt.segments is not None:
        out = out[out[cfg.segment_col].isin(flt.segments)]
    return out


@dataclass
class KPI:
    key: str
    label: str
    value: float | None
    display: str
    delta_pct: float | None = None
    delta_text: str | None = None
    spark: list = field(default_factory=list)
    higher_is_better: bool = True
    granularity: str = "week"


@dataclass
class Analysis:
    cfg: ColumnConfig
    granularity: str
    rows: int
    kpis: list
    period_series: PeriodSeries | None
    comparison: PeriodComparison | None
    insights: list
    category_table: pd.Series | None
    growth_table: pd.DataFrame | None
    date_span: tuple | None
    anomalies: pd.DataFrame | None = None


def _delta(ps: PeriodSeries | None) -> tuple[float | None, list]:
    if ps is None:
        return None, []
    cmp = period_over_period(ps)
    spark = [float(v) for v in ps.complete.tail(12).fillna(0).tolist()]
    return (cmp.pct_change if cmp else None), spark


def _distinct_per_period(df, date_col, col, granularity) -> PeriodSeries | None:
    data = df.dropna(subset=[date_col])
    if data.empty:
        return None
    ps = aggregate_periods(data, date_col, None, granularity)     # gives completeness flags
    counts = data.groupby(data[date_col].dt.to_period(GRANULARITIES[granularity]))[col].nunique()
    counts.index = counts.index.start_time
    ps.values = counts.reindex(ps.values.index, fill_value=0).astype(float)
    return ps


def _latest_per_period(df, date_col, col, granularity) -> PeriodSeries | None:
    """Level at the last date of each period (for snapshot columns such as stock on hand)."""
    data = df.dropna(subset=[date_col])
    if data.empty:
        return None
    ps = aggregate_periods(data, date_col, None, granularity)
    per_date = data.groupby(date_col)[col].sum()
    last = per_date.groupby(per_date.index.to_period(GRANULARITIES[granularity])).last()
    last.index = last.index.start_time
    ps.values = last.reindex(ps.values.index).ffill().astype(float)
    return ps


def _series_delta(series: pd.Series) -> float | None:
    if len(series) < 2 or not series.iloc[-2]:
        return None
    return (series.iloc[-1] / series.iloc[-2] - 1) * 100


def _subscription_kpis(df, cfg: ColumnConfig) -> list | None:
    """
    For a subscription list (start, cancel date, monthly amount) adding up the amounts of every
    subscription ever started means nothing: show MRR, active subscriptions and churn instead.
    """
    from core.domain import subscription_view
    from core.saas import recent_churn
    _, stats = subscription_view(df, cfg)
    if stats is None or stats.table.empty:
        return None
    tab = stats.table
    mrr, active = tab["mrr"], tab["customers"].astype(float)
    out = [KPI("mrr_now", "MRR now", float(mrr.iloc[-1]), fmt_num(float(mrr.iloc[-1])), _series_delta(mrr),
               spark=[float(v) for v in mrr.tail(12)]),
           KPI("subs_active", "Active subscriptions", float(active.iloc[-1]), f"{int(active.iloc[-1]):,}",
               _series_delta(active), spark=[float(v) for v in active.tail(12)])]
    churn = recent_churn(stats)
    if churn is not None:
        series = stats.complete["churn_pct"].dropna()
        out.append(KPI("subs_churn", "Monthly churn", churn, f"{churn:.1f}%", None,
                       spark=[float(v) for v in series.tail(12)], higher_is_better=False))
    return out


def _items_low_kpi(df, cfg: ColumnConfig) -> KPI | None:
    from core.domain import stock_view
    cover = stock_view(df, cfg)
    if cover is None or cover.empty:
        return None
    n = int(cover["status"].isin(["out", "low"]).sum())
    return KPI("items_low", "Items running low", n, f"{n:,} of {len(cover):,}", None, higher_is_better=False)


def build_kpis(df, cfg: ColumnConfig, granularity: str, ps_metric: PeriodSeries | None) -> list:
    lb = cfg.labels()
    has_time = bool(cfg.date_col)
    kpis = []
    subs = _subscription_kpis(df, cfg)
    if subs:
        kpis += subs
    elif cfg.metric_col:
        value = df[cfg.metric_col].sum() if cfg.agg == "sum" else df[cfg.metric_col].mean()
        delta, spark = _delta(ps_metric)
        kpis.append(KPI("metric", f"{'Total' if cfg.agg == 'sum' else 'Average'} {lb.metric.lower()}",
                        value, fmt_num(value), delta, spark=spark))
    if not subs and has_orders(df, cfg):
        # a store export: count orders, not rows, and average per order, not per line
        kpis += _order_kpis(df, cfg, granularity, has_time)
        return _finish_kpis(kpis, granularity)
    if cfg.secondary_col and has_time and looks_like_stock(cfg.secondary_col):
        # stock is a snapshot: adding up weekly counts means nothing, the latest level does
        ps = _latest_per_period(df, cfg.date_col, cfg.secondary_col, granularity)
        value = float(ps.values.iloc[-1]) if ps is not None and len(ps.values) else float("nan")
        delta, spark = _delta(ps)
        kpis.append(KPI("secondary_latest", f"{lb.secondary} (latest)", value, fmt_num(value), delta, spark=spark))
    elif cfg.secondary_col:
        value = df[cfg.secondary_col].sum()
        ps = aggregate_periods(df, cfg.date_col, cfg.secondary_col, granularity) if has_time else None
        delta, spark = _delta(ps)
        kpis.append(KPI("secondary", f"Total {lb.secondary.lower()}", value, fmt_num(value), delta, spark=spark))
    low = _items_low_kpi(df, cfg)
    if low is not None:
        kpis.append(low)
    elif not subs:
        ps_rows = aggregate_periods(df, cfg.date_col, None, granularity) if has_time else None
        delta, spark = _delta(ps_rows)
        kpis.append(KPI("records", "Records", len(df), f"{len(df):,}", delta, spark=spark))
    if cfg.category_col:
        n = df[cfg.category_col].nunique()
        ps = _distinct_per_period(df, cfg.date_col, cfg.category_col, granularity) if has_time else None
        delta, spark = _delta(ps)
        kpis.append(KPI("categories", f"{lb.category} count", n, f"{n:,}", delta, spark=spark))
    if cfg.metric_col and cfg.agg == "sum" and len(kpis) < 4:
        avg = df[cfg.metric_col].mean()
        ps = aggregate_periods(df, cfg.date_col, cfg.metric_col, granularity, "mean") if has_time else None
        delta, spark = _delta(ps)
        kpis.append(KPI("avg_per_record", f"Average {lb.metric.lower()} per record", avg, fmt_num(avg),
                        delta, spark=spark))
    return _finish_kpis(kpis, granularity)


def _order_kpis(df, cfg: ColumnConfig, granularity: str, has_time: bool) -> list:
    orders = order_table(df, cfg)
    n = len(orders)
    if not n:
        return []
    series = order_series(df, cfg, granularity) if has_time else {}
    out = []
    delta, spark = _delta(series.get("orders"))
    out.append(KPI("orders", "Orders", n, f"{n:,}", delta, spark=spark))
    aov = float(orders["net"].sum()) / n
    delta, spark = _delta(series.get("aov"))
    out.append(KPI("aov", "Average order value", aov, fmt_num(aov), delta, spark=spark))
    flags = returning_flags(orders)
    if len(flags) and flags.index.nunique() >= 2:
        rate = float(flags.mean() * 100)
        delta, spark = _delta(series.get("returning"))
        out.append(KPI("returning", "Orders from returning customers", rate, f"{rate:.0f}%", delta, spark=spark))
    elif "units" in orders.columns:
        units = float(orders["units"].sum())
        ps = aggregate_periods(df, cfg.date_col, cfg.quantity_col, granularity) if has_time else None
        delta, spark = _delta(ps)
        out.append(KPI("units", "Units sold", units, fmt_num(units), delta, spark=spark))
    return out


def _finish_kpis(kpis: list, granularity: str) -> list:
    for k in kpis:
        k.granularity = "month" if k.key in ("mrr_now", "subs_active", "subs_churn") else granularity
        if k.spark and max(k.spark) == min(k.spark):
            # a flat line and +0.0% tell the reader nothing
            k.spark = []
            if k.delta_pct is not None and abs(k.delta_pct) < 0.05:
                k.delta_pct = None
        if k.delta_pct is not None:
            k.delta_text = f"{k.delta_pct:+.1f}% vs previous {granularity}"
    return kpis[:4]


def top_n_with_other(series: pd.Series, n: int) -> pd.Series:
    """Keep the n largest values and fold the long tail into 'Other'."""
    s = series.sort_values(ascending=False)
    if len(s) <= n:
        return s
    head = s.iloc[:n]
    other = s.iloc[n:].sum()
    return pd.concat([head, pd.Series({OTHER_LABEL: other})])


def run_analysis(df: pd.DataFrame, cfg: ColumnConfig, granularity: str) -> Analysis:
    ps = aggregate_periods(df, cfg.date_col, cfg.metric_col, granularity, cfg.agg) \
        if (cfg.date_col and cfg.metric_col) else None
    cmp = period_over_period(ps)
    insights = generate_insights(
        df, metric_col=cfg.metric_col, category_col=cfg.category_col, date_col=cfg.date_col,
        segment_col=cfg.segment_col, secondary_col=cfg.secondary_col, comparison=cmp,
        granularity=granularity, agg=cfg.agg, labels=cfg.labels(), period_series=ps,
    )
    from core.domain import extra_insights
    extra = extra_insights(df, cfg, cfg.labels())
    if extra:
        insights = [i for i in insights if i.key != "none"] + extra
    anomalies = None
    if ps is not None and len(ps.complete) >= MIN_POINTS:
        anomalies = detect_anomalies(ps.complete)
        found = anomaly_insights(anomalies, cfg.labels().metric, granularity)
        if found:
            insights = [i for i in insights if i.key != "none"] + found
    cat = category_totals(df, cfg.category_col, cfg.metric_col, cfg.agg) \
        if (cfg.category_col and cfg.metric_col) else None
    growth = category_growth_table(df, cfg.category_col, cfg.metric_col, cfg.date_col, cfg.agg)
    span = None
    if cfg.date_col and df[cfg.date_col].notna().any():
        span = (df[cfg.date_col].min(), df[cfg.date_col].max())
    return Analysis(cfg=cfg, granularity=granularity, rows=len(df),
                    kpis=build_kpis(df, cfg, granularity, ps), period_series=ps, comparison=cmp,
                    insights=insights, category_table=cat, growth_table=growth, date_span=span,
                    anomalies=anomalies)


def comparison_caption(a: Analysis) -> str | None:
    c = a.comparison
    if c is None:
        return None
    text = (f"Changes compare {period_label(c.current_start, a.granularity)} with "
            f"{period_label(c.previous_start, a.granularity)}.")
    if c.excluded_partial is not None:
        text += f" {period_label(c.excluded_partial, a.granularity).capitalize()} is incomplete and not used."
    return text


def ratio_table(df, cfg: ColumnConfig) -> pd.DataFrame | None:
    if not (cfg.category_col and cfg.metric_col and cfg.secondary_col):
        return None
    t = df.groupby(cfg.category_col)[[cfg.metric_col, cfg.secondary_col]].sum()
    t["ratio_pct"] = np.where(t[cfg.secondary_col] > 0, t[cfg.metric_col] / t[cfg.secondary_col] * 100, np.nan)
    return t.sort_values("ratio_pct", ascending=False)
