"""Written analyst findings, returned as structured Insight objects."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from core.metrics import PeriodComparison, period_label

OPPORTUNITY, RISK, INFO = "opportunity", "risk", "info"


def by_importance(items: list) -> list:
    """Risks first, then opportunities, then info (stable within each kind)."""
    order = {RISK: 0, OPPORTUNITY: 1, INFO: 2}
    return sorted(items, key=lambda i: order.get(i.kind, 3))
MIN_GROUPS_FOR_OUTLIERS = 5


def fmt_num(x, prefix: str = "", suffix: str = "") -> str:
    if x is None or pd.isna(x):
        return "N/A"
    sign = "-" if x < 0 else ""
    x = abs(x)
    if x >= 1_000_000_000:
        return f"{sign}{prefix}{x / 1_000_000_000:.2f}B{suffix}"
    if x >= 1_000_000:
        return f"{sign}{prefix}{x / 1_000_000:.2f}M{suffix}"
    if x >= 1_000:
        return f"{sign}{prefix}{x / 1_000:.1f}K{suffix}"
    if x != int(x) and x < 100:
        return f"{sign}{prefix}{x:,.2f}{suffix}"
    return f"{sign}{prefix}{x:,.0f}{suffix}"


@dataclass
class Insight:
    kind: str                 # opportunity | risk | info
    key: str                  # stable id, used for translations
    headline: str             # the big number, e.g. "32.4%"
    text: str                 # one-sentence explanation (may contain **bold**)
    data: pd.DataFrame | None = None
    params: dict = field(default_factory=dict)


@dataclass
class Labels:
    metric: str = "Metric"
    category: str = "Category"
    segment: str = "Segment"
    secondary: str = "Secondary metric"


def category_totals(df, category_col, metric_col, agg="sum") -> pd.Series:
    return df.groupby(category_col, dropna=False)[metric_col].agg(agg).sort_values(ascending=False)


def category_growth_table(df, category_col, metric_col, date_col, agg="sum"):
    """Compare the first and second half of the date range (equal number of days each)."""
    if not (category_col and metric_col and date_col):
        return None
    valid = df.dropna(subset=[date_col])
    if valid[date_col].nunique() < 2:
        return None
    start, end = valid[date_col].min(), valid[date_col].max()
    midpoint = start + (end - start) / 2
    first = valid[valid[date_col] <= midpoint].groupby(category_col)[metric_col].agg(agg)
    second = valid[valid[date_col] > midpoint].groupby(category_col)[metric_col].agg(agg)
    table = pd.DataFrame({"earlier_period": first, "later_period": second}).fillna(0)
    table["change_pct"] = np.where(
        table["earlier_period"] != 0,
        (table["later_period"] - table["earlier_period"]) / table["earlier_period"].abs() * 100,
        np.nan,
    )
    table.attrs["split"] = tuple(str(x.date()) for x in (start, midpoint, end))
    return table.sort_values("later_period", ascending=False)


MIN_PERIODS_FOR_NOISE = 6      # complete periods needed before a change can be judged against normal movement
NOISE_MULTIPLE = 1.5           # a change is "normal" when it is within 1.5x the typical period-to-period change
MIN_GROWTH_SHARE = 0.02        # a group needs 2% of the total to be called the fastest grower / decliner


def noise_band(series, granularity: str = "week") -> float | None:
    """
    The typical size of a period-to-period change (median of the absolute % changes over up to the last 12,
    not counting the latest one). Daily data is compared with the same weekday a week earlier, as in the KPIs.
    None when there are too few periods to say.
    """
    if series is None or len(series) < MIN_PERIODS_FOR_NOISE:
        return None
    lag = 7 if granularity == "day" else 1
    v = series.astype(float)
    changes = (v / v.shift(lag) - 1).replace([np.inf, -np.inf], np.nan).dropna() * 100
    recent = changes.iloc[:-1].tail(12)
    if len(recent) < MIN_PERIODS_FOR_NOISE - 1:
        return None
    return float(recent.abs().median())


def generate_insights(df, *, metric_col=None, category_col=None, date_col=None, segment_col=None,
                      secondary_col=None, comparison: PeriodComparison | None = None,
                      granularity="week", agg="sum", labels: Labels | None = None, period_series=None) -> list:
    lb = labels or Labels()
    m, c = lb.metric.lower(), lb.category.lower()
    out = []

    if category_col and metric_col:
        by_cat = category_totals(df, category_col, metric_col, agg)
        total = by_cat.sum()
        if len(by_cat) > 0 and total > 0 and agg == "sum":
            top_name, top_val = by_cat.index[0], by_cat.iloc[0]
            share = top_val / total * 100
            out.append(Insight(
                INFO, "top_category", f"{share:.1f}%",
                f"**{top_name}** leads with {fmt_num(top_val)} in {m}, {share:.1f}% of the total "
                f"across {len(by_cat)} {c} groups.",
                data=by_cat.head(10).rename(lb.metric).to_frame(),
                params={"name": top_name, "value": fmt_num(top_val), "share": f"{share:.1f}", "n": len(by_cat)},
            ))
            if len(by_cat) > 1:
                bottom_name, bottom_val = by_cat.index[-1], by_cat.iloc[-1]
                if bottom_val > 0:
                    ratio = top_val / bottom_val
                    # a small product in a long tail is a fact, not a risk
                    out.append(Insight(
                        INFO, "bottom_category", f"{ratio:.1f}x",
                        f"**{bottom_name}** is the weakest at {fmt_num(bottom_val)}, "
                        f"{ratio:.1f}x below the top performer.",
                        data=by_cat.tail(5).rename(lb.metric).to_frame(),
                        params={"name": bottom_name, "value": fmt_num(bottom_val), "ratio": f"{ratio:.1f}"},
                    ))

    if comparison is not None and comparison.pct_change is not None:
        pct = comparison.pct_change
        cur = period_label(comparison.current_start, granularity)
        prev = period_label(comparison.previous_start, granularity)
        note = ""
        if comparison.excluded_partial is not None:
            note = f" {period_label(comparison.excluded_partial, granularity).capitalize()} is incomplete and excluded."
        complete = period_series.complete if period_series is not None else None
        band = noise_band(complete, granularity)
        n_complete = 0 if complete is None else len(complete)
        if band is None:
            kind = INFO
            note += (f" With only {n_complete} complete periods, it is too early to tell a real change from "
                     f"normal ups and downs.")
        elif abs(pct) <= NOISE_MULTIPLE * band:
            kind = INFO
            note += f" That is within the usual movement from one period to the next (typically ±{band:.1f}%)."
        else:
            kind = OPPORTUNITY if pct >= 0 else RISK
            note += f" That is more than the usual movement (typically ±{band:.1f}%)."
        out.append(Insight(
            kind, "period_change", f"{pct:+.1f}%",
            f"{lb.metric} {'grew' if pct >= 0 else 'declined'} {abs(pct):.1f}% from {prev} to {cur} "
            f"({fmt_num(comparison.previous)} → {fmt_num(comparison.current)}).{note}",
            data=pd.DataFrame({"period": [prev, cur], lb.metric: [comparison.previous, comparison.current]}),
            params={"direction": "up" if pct >= 0 else "down", "pct": f"{abs(pct):.1f}", "current": cur,
                    "previous": prev, "cur_val": fmt_num(comparison.current),
                    "prev_val": fmt_num(comparison.previous),
                    "partial": period_label(comparison.excluded_partial, granularity)
                    if comparison.excluded_partial is not None else "",
                    "noise_band": f"{band:.1f}" if band is not None else None,
                    "noise_within": band is not None and abs(pct) <= NOISE_MULTIPLE * band,
                    "n_complete": n_complete,
                    # raw timestamps so the UI can render localised period labels
                    "current_ts": comparison.current_start, "previous_ts": comparison.previous_start,
                    "partial_ts": comparison.excluded_partial},
        ))

    growth = category_growth_table(df, category_col, metric_col, date_col, agg)
    if growth is not None:
        size = growth["earlier_period"].abs() + growth["later_period"].abs()
        big_enough = (size >= MIN_GROWTH_SHARE * size.sum()) & (growth["earlier_period"] > 0)
        gt = growth[big_enough].dropna(subset=["change_pct"])     # no "+900%" from 2 to 20 sales
        if len(gt) >= 2:
            best, worst = gt["change_pct"].idxmax(), gt["change_pct"].idxmin()
            if gt.loc[best, "change_pct"] > 0:
                out.append(Insight(
                    OPPORTUNITY, "best_grower", f"{gt.loc[best, 'change_pct']:+.1f}%",
                    f"**{best}** grew fastest between the first and second half of the period.",
                    data=gt.sort_values("change_pct", ascending=False).head(10),
                    params={"name": best},
                ))
            if gt.loc[worst, "change_pct"] < 0:
                out.append(Insight(
                    RISK, "worst_decliner", f"{gt.loc[worst, 'change_pct']:+.1f}%",
                    f"**{worst}** declined the most between the first and second half of the period.",
                    data=gt.sort_values("change_pct").head(10),
                    params={"name": worst},
                ))

    if segment_col and metric_col:
        by_seg = df.groupby(segment_col, dropna=False)[metric_col].mean().sort_values(ascending=False)
        if len(by_seg) > 1 and pd.notna(by_seg.iloc[0]):
            out.append(Insight(
                OPPORTUNITY, "top_segment", fmt_num(by_seg.iloc[0]),
                f"**{by_seg.index[0]}** has the highest average {m} per record among "
                f"{lb.segment.lower()} groups.",
                data=by_seg.rename(f"Average {lb.metric}").to_frame(),
                params={"name": by_seg.index[0], "segment": lb.segment.lower()},
            ))

    if secondary_col and category_col and metric_col:
        ratio_df = df.groupby(category_col)[[metric_col, secondary_col]].sum()
        # "unusually high" needs a population to compare against
        if len(ratio_df) >= MIN_GROUPS_FOR_OUTLIERS and (ratio_df[secondary_col] > 0).any():
            ratio_df["ratio"] = ratio_df[metric_col] / ratio_df[secondary_col].replace(0, np.nan)
            high = ratio_df[ratio_df["ratio"] > ratio_df["ratio"].quantile(0.85)]
            if not high.empty:
                names = ", ".join(map(str, high.index.tolist()[:3]))
                out.append(Insight(
                    RISK, "high_ratio", f"{high['ratio'].max():.2f}",
                    f"**{names}** show an unusually high {m}-to-{lb.secondary.lower()} ratio; "
                    f"check whether {lb.secondary.lower()} is keeping pace.",
                    data=ratio_df.sort_values("ratio", ascending=False).head(10),
                    params={"names": names, "secondary": lb.secondary.lower()},
                ))

    if not out:
        out.append(Insight(INFO, "none", "—",
                           "Not enough recognisable columns were confirmed to generate detailed findings."))
    return out


def anomaly_insights(anomalies: pd.DataFrame, metric_label: str, granularity: str, limit: int = 2) -> list:
    """Risk cards for the most extreme anomalies (largest |score| first)."""
    if anomalies is None or anomalies.empty:
        return []
    out = []
    top = anomalies.reindex(anomalies["score"].abs().sort_values(ascending=False).index).head(limit)
    for when, row in top.iterrows():
        pct = (row["value"] - row["expected"]) / abs(row["expected"]) * 100 if row["expected"] else None
        period = period_label(when, granularity)
        verb = "spiked" if row["direction"] == "spike" else "dropped"
        out.append(Insight(
            RISK, f"anomaly_{row['direction']}", f"{pct:+.0f}%" if pct is not None else fmt_num(row["value"]),
            f"{metric_label} {verb} unusually in {period}: {fmt_num(row['value'])} against roughly "
            f"{fmt_num(row['expected'])} expected from the surrounding periods.",
            data=pd.DataFrame({"period": [period], "actual": [row["value"]], "expected": [row["expected"]],
                               "robust z-score": [round(row["score"], 1)]}),
            params={"direction": row["direction"], "period": period, "period_ts": when, "value": fmt_num(row["value"]),
                    "expected": fmt_num(row["expected"]), "metric": metric_label},
        ))
    return out
