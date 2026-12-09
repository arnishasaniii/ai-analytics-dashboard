"""Chart builders. Every figure goes through theme.style() so they share one look."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from core.analysis import OTHER_LABEL, top_n_with_other
from ui import theme
from ui.i18n import t

MAX_SERIES = 7          # categorical slots used before folding into "Other"
PIE_MAX_SLICES = 6


def _bar_colors(index) -> list:
    return [theme.tok("other") if str(i) == OTHER_LABEL else theme.tok("accent") for i in index]


MAX_MARK_LINES = 8


def trend(series: pd.Series, label: str, *, moving_avg: int | None = None, partial_last: bool = False,
          anomalies: pd.DataFrame | None = None, forecast=None, title: str | None = None,
          height: int = 340, marks: pd.Series | None = None, marks_label: str = "",
          mark_lines=None) -> go.Figure:
    """
    marks: date -> short text (public holidays, the user's notes), drawn as markers along the top, with thin
    vertical lines when there are only a few. mark_lines: dates that always get a line (the user's notes).
    """
    fig = go.Figure()
    main = series.iloc[:-1] if partial_last and len(series) > 2 else series
    fig.add_trace(go.Scatter(x=main.index, y=main.values, mode="lines", name=label,
                             line=dict(color=theme.tok("accent"), width=2), fill="tozeroy",
                             fillcolor=theme.tok("fill")))
    if main is not series:
        # the unfinished period is drawn dotted so a partial total doesn't read as a collapse
        fig.add_trace(go.Scatter(x=series.index[-2:], y=series.values[-2:], mode="lines", showlegend=False,
                                 line=dict(color=theme.tok("accent"), width=2, dash="dot"), hoverinfo="skip"))
    if moving_avg and len(series) >= moving_avg:
        ma = series.rolling(moving_avg, min_periods=1).mean()
        fig.add_trace(go.Scatter(x=ma.index, y=ma.values, mode="lines", name=t("ch_ma", n=moving_avg),
                                 line=dict(color=theme.tok("ink2"), width=1.5, dash="dot")))
    if partial_last and len(series):
        fig.add_trace(go.Scatter(x=[series.index[-1]], y=[series.values[-1]], mode="markers",
                                 name=t("ch_incomplete"), marker=dict(size=10, color=theme.tok("surface"),
                                                                       line=dict(color=theme.tok("accent"), width=2))))
    if anomalies is not None and len(anomalies):
        fig.add_trace(go.Scatter(x=anomalies.index, y=anomalies["value"], mode="markers", name=t("ch_anomaly"),
                                 marker=dict(size=11, color=theme.tok("bad"), symbol="diamond",
                                             line=dict(color=theme.tok("surface"), width=2)),
                                 customdata=anomalies["expected"],
                                 hovertemplate="%{x|%d %b %Y}<br>" + t("ch_actual") + " %{y:,.0f}<br>" + t("ch_expected")
                                 + " ≈ %{customdata:,.0f}<extra></extra>"))
    if forecast is not None:
        idx = forecast.values.index
        if forecast.lower is not None:
            fig.add_trace(go.Scatter(x=list(idx) + list(idx[::-1]),
                                     y=list(forecast.upper.values) + list(forecast.lower.values[::-1]),
                                     mode="lines", fill="toself", fillcolor=theme.tok("band"), line=dict(width=0),
                                     name=t("ch_band"), hoverinfo="skip"))
        bridge_x = [series.index[-1], *idx]
        bridge_y = [series.values[-1], *forecast.values.values]
        fig.add_trace(go.Scatter(x=bridge_x, y=bridge_y, mode="lines", name=t("ch_forecast", method=t("m_" + forecast.method)),
                                 line=dict(color=theme.tok("accent"), width=2, dash="dash")))
    if marks is not None and len(marks) and len(series):
        lo, hi = series.index.min(), series.index.max() + pd.Timedelta(days=31)
        marks = marks[(marks.index >= lo) & (marks.index <= hi)]
        always = set(pd.DatetimeIndex(mark_lines)) if mark_lines is not None else set()
        for when in marks.index:
            # many marks (a year of holidays): markers only, so the chart doesn't turn into a wall of lines
            if len(marks) <= MAX_MARK_LINES or when in always:
                fig.add_vline(x=when, line=dict(color=theme.tok("muted"), width=1, dash="dot"))
        if len(marks):
            top = float(pd.Series(series.values).max()) if len(series) else 0
            fig.add_trace(go.Scatter(x=list(marks.index), y=[top] * len(marks), mode="markers", name=marks_label,
                                     marker=dict(symbol="triangle-down", size=9, color=theme.tok("muted")),
                                     text=[str(v) for v in marks.values],
                                     hovertemplate="%{x|%d %b %Y}: %{text}<extra></extra>"))
    fig.update_layout(title=title, hovermode="x unified", showlegend=len(fig.data) > 1)
    return theme.style(fig, height)


def index_bars(index: pd.Series, title: str | None = None) -> go.Figure:
    """Bars around 100 (= average), in the series' own order: above average in accent, below in grey."""
    colors = [theme.tok("accent") if v >= 100 else theme.tok("other") for v in index.values]
    fig = go.Figure(go.Bar(x=[str(i) for i in index.index], y=index.values - 100, base=100, marker_color=colors,
                           hovertemplate="%{x}: %{customdata:+.0f}% vs average<extra></extra>",
                           customdata=index.values - 100))
    fig.add_hline(y=100, line=dict(color=theme.tok("axis"), width=1))
    fig.update_layout(title=title, showlegend=False)
    fig.update_yaxes(ticksuffix="", title=None)
    return theme.style(fig, height=260)


def category_bars(values: pd.Series, metric_label: str, top_n: int = 10, title: str | None = None) -> go.Figure:
    """Sorted horizontal bars, long tail folded into 'Other'."""
    s = top_n_with_other(values.dropna(), top_n)
    s = s.iloc[::-1]                               # largest at the top
    fig = go.Figure(go.Bar(
        x=s.values, y=[str(i) for i in s.index], orientation="h", marker_color=_bar_colors(s.index),
        hovertemplate="%{y}<br>" + metric_label + " %{x:,.0f}<extra></extra>",
        text=[_short(v) for v in s.values], textposition="outside", cliponaxis=False,
        textfont=dict(color=theme.tok("ink2"), size=11),
    ))
    fig.update_layout(title=title, showlegend=False)
    fig.update_yaxes(showgrid=False, showline=False)
    fig.update_xaxes(showgrid=True, tickformat="~s", showline=False, range=[0, _headroom(s.max())])
    return theme.style(fig, height=max(240, 34 * len(s) + 70))


def share(values: pd.Series, title: str | None = None) -> go.Figure:
    """Donut for a few categories, otherwise a sorted bar of shares."""
    s = values.dropna()
    s = s[s > 0].sort_values(ascending=False)
    total = s.sum()
    if len(s) <= PIE_MAX_SLICES:
        fig = go.Figure(go.Pie(labels=[str(i) for i in s.index], values=s.values, hole=0.62, sort=False,
                               marker=dict(colors=theme.categorical()[:len(s)], line=dict(color=theme.tok("surface"), width=2)),
                               textinfo="percent", hovertemplate="%{label}<br>%{value:,.0f} · %{percent}<extra></extra>"))
        fig.update_layout(title=title, legend=dict(orientation="v", y=0.5, yanchor="middle", x=1.02))
        return theme.style(fig, 320)
    pct = (top_n_with_other(s, 8) / total * 100).iloc[::-1]
    fig = go.Figure(go.Bar(x=pct.values, y=[str(i) for i in pct.index], orientation="h",
                           marker_color=_bar_colors(pct.index),
                           text=[f"{v:.1f}%" for v in pct.values], textposition="outside", cliponaxis=False,
                           textfont=dict(color=theme.tok("ink2"), size=11),
                           hovertemplate="%{y}<br>%{x:.1f}% of total<extra></extra>"))
    fig.update_layout(title=title, showlegend=False)
    fig.update_xaxes(ticksuffix="%", tickformat=".0f", showline=False, range=[0, _headroom(pct.max())])
    fig.update_yaxes(showgrid=False, showline=False)
    return theme.style(fig, height=max(240, 34 * len(pct) + 70), hover_format=".1f")


def lines_by_category(df: pd.DataFrame, date_col: str, cat_col: str, value_col: str,
                      title: str | None = None) -> go.Figure:
    """One line per category, top 7 by total plus 'Other' in grey. Colour follows the entity."""
    totals = df.groupby(cat_col)[value_col].sum().sort_values(ascending=False)
    keep = list(totals.index[:MAX_SERIES])
    colors = {name: theme.categorical()[i] for i, name in enumerate(sorted(map(str, keep)))}
    data = df.assign(_cat=df[cat_col].where(df[cat_col].isin(keep), OTHER_LABEL).astype(str))
    pivot = data.groupby([date_col, "_cat"])[value_col].sum().unstack(fill_value=0)
    fig = go.Figure()
    order = [str(k) for k in keep] + ([OTHER_LABEL] if OTHER_LABEL in pivot.columns else [])
    for name in order:
        if name not in pivot.columns:
            continue
        fig.add_trace(go.Scatter(x=pivot.index, y=pivot[name], mode="lines", name=name,
                                 line=dict(color=colors.get(name, theme.tok("other")), width=2 if name != OTHER_LABEL else 1.5)))
    fig.update_layout(title=title, hovermode="x unified")
    return theme.style(fig, 380)


def heatmap(pivot: pd.DataFrame, title: str | None = None) -> go.Figure:
    fig = go.Figure(go.Heatmap(z=pivot.values, x=[str(c) for c in pivot.columns], y=[str(i) for i in pivot.index],
                               colorscale=[[i / 9, c] for i, c in enumerate(theme.sequential())],
                               xgap=2, ygap=2, colorbar=dict(thickness=10, outlinewidth=0, tickformat="~s"),
                               hovertemplate="%{y} · %{x}<br>%{z:,.0f}<extra></extra>"))
    fig.update_layout(title=title)
    fig.update_xaxes(showgrid=False, showline=False)
    fig.update_yaxes(showgrid=False, showline=False, autorange="reversed")
    return theme.style(fig, height=max(280, 30 * len(pivot) + 90))


def scatter_labeled(df: pd.DataFrame, x: str, y: str, label: str, x_title: str, y_title: str,
                    title: str | None = None) -> go.Figure:
    fig = go.Figure(go.Scatter(
        x=df[x], y=df[y], mode="markers+text", text=df[label].astype(str), textposition="top center",
        textfont=dict(size=10, color=theme.tok("ink2")),
        marker=dict(size=11, color=theme.tok("accent"), line=dict(color=theme.tok("surface"), width=2)),
        hovertemplate="%{text}<br>" + x_title + " %{x:,.0f}<br>" + y_title + " %{y:,.0f}<extra></extra>",
    ))
    fig.update_layout(title=title, showlegend=False)
    fig.update_xaxes(title=x_title, tickformat="~s", showgrid=True)
    fig.update_yaxes(title=y_title)
    return theme.style(fig, 380)


def simple_bars(values: pd.Series, value_label: str, title: str | None = None, color: str | None = None) -> go.Figure:
    s = values.sort_values(ascending=True)
    fig = go.Figure(go.Bar(x=s.values, y=[str(i) for i in s.index], orientation="h",
                           marker_color=color or theme.tok("accent"),
                           hovertemplate="%{y}<br>" + value_label + " %{x:,.1f}<extra></extra>"))
    fig.update_layout(title=title, showlegend=False)
    fig.update_yaxes(showgrid=False, showline=False)
    fig.update_xaxes(tickformat="~s", showline=False)
    return theme.style(fig, height=max(220, 34 * len(s) + 70))


def _headroom(max_value: float) -> float:
    """Extra room on the value axis so outside labels aren't clipped."""
    return float(max_value) * 1.18 if max_value and max_value > 0 else 1.0


def _short(v: float) -> str:
    a = abs(v)
    if a >= 1e9:
        return f"{v / 1e9:.1f}B"
    if a >= 1e6:
        return f"{v / 1e6:.1f}M"
    if a >= 1e3:
        return f"{v / 1e3:.1f}K"
    return f"{v:,.0f}"


# ---------------------------------------------------------------- new analyses

def pareto_chart(table: pd.DataFrame, max_bars: int = 30) -> go.Figure:
    """Share of total per item (bars) and cumulative share (line), both in % on one axis."""
    tb = table.head(max_bars)
    names = [str(i) for i in tb.index]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=names, y=tb["share_pct"], name=t("share_of_total_pct"), marker_color=theme.tok("accent"),
                         hovertemplate="%{x}<br>%{y:.1f}%<extra></extra>"))
    fig.add_trace(go.Scatter(x=names, y=tb["cumulative_pct"], name=t("cumulative_share"), mode="lines+markers",
                             line=dict(color=theme.tok("ink2"), width=2), marker=dict(size=6),
                             hovertemplate="%{x}<br>%{y:.1f}%<extra></extra>"))
    fig.add_hline(y=80, line=dict(color=theme.tok("bad"), width=1, dash="dot"))
    fig.update_yaxes(range=[0, 105], ticksuffix="%", tickformat=".0f")
    fig.update_xaxes(tickangle=-35 if len(names) > 8 else 0)
    fig.update_layout(hovermode="x unified")
    return theme.style(fig, 360, hover_format=".1f")


def cohort_heatmap(retention: pd.DataFrame, sizes: pd.Series) -> go.Figure:
    labels = [f"{d:%b %Y} · {int(sizes[d]):,}" for d in retention.index]
    z = retention.values
    text = [[("" if pd.isna(v) else f"{v:.0f}%") for v in row] for row in z]
    fig = go.Figure(go.Heatmap(z=z, x=[str(c) for c in retention.columns], y=labels, text=text,
                               texttemplate="%{text}", textfont=dict(size=10),
                               colorscale=[[i / 9, c] for i, c in enumerate(theme.sequential())],
                               zmin=0, zmax=min(100, float(pd.DataFrame(z).iloc[:, 1:].max().max() or 50) * 1.2),
                               xgap=2, ygap=2, showscale=False,
                               hovertemplate="%{y}<br>" + t("months_after") + " %{x}: %{z:.1f}%<extra></extra>"))
    fig.update_xaxes(title=t("months_after"), showgrid=False, showline=False, side="top")
    fig.update_yaxes(showgrid=False, showline=False, autorange="reversed")
    return theme.style(fig, height=max(300, 26 * len(retention) + 90), hover_format=".1f")


def waterfall(steps: list, label_fn) -> go.Figure:
    """steps: [(key, value)], first and last are totals."""
    labels = [label_fn(k) for k, _ in steps]
    measures = ["absolute"] + ["relative"] * (len(steps) - 2) + ["total"]
    values = [v for _, v in steps]
    fig = go.Figure(go.Waterfall(
        x=labels, y=values, measure=measures, text=[_short(v) for v in values], textposition="outside",
        connector=dict(line=dict(color=theme.tok("axis"), width=1)),
        increasing=dict(marker=dict(color=theme.tok("good"))), decreasing=dict(marker=dict(color=theme.tok("bad"))),
        totals=dict(marker=dict(color=theme.tok("accent"))), cliponaxis=False,
        hovertemplate="%{x}<br>%{y:,.0f}<extra></extra>"))
    fig.update_layout(showlegend=False)
    return theme.style(fig, 360)


def change_bars(by_group: pd.DataFrame, top_n: int = 12, col: str = "change", higher_is_good: bool = True) -> go.Figure:
    """Signed horizontal bars (movers, variances): good direction green, bad red."""
    d = by_group.head(top_n).iloc[::-1]
    good, bad = theme.tok("good"), theme.tok("bad")
    colors = [(good if v >= 0 else bad) if higher_is_good else (bad if v > 0 else good) for v in d[col]]
    fig = go.Figure(go.Bar(x=d[col], y=[str(i) for i in d.index], orientation="h", marker_color=colors,
                           text=[("+" if v >= 0 else "") + _short(v) for v in d[col]], textposition="outside",
                           cliponaxis=False, textfont=dict(color=theme.tok("ink2"), size=11),
                           hovertemplate="%{y}<br>%{x:+,.0f}<extra></extra>"))
    span = float(d[col].abs().max() or 1) * 1.25
    fig.update_xaxes(range=[-span if (d[col] < 0).any() else 0, span if (d[col] > 0).any() else 0],
                     zeroline=True, zerolinecolor=theme.tok("axis"))
    fig.update_yaxes(showgrid=False, showline=False)
    return theme.style(fig, height=max(240, 32 * len(d) + 70))


def explore(df: pd.DataFrame, x: str, y: str | None, agg: str, kind: str, color: str | None,
            x_label: str, y_label: str, top_n: int = 15, time_bucket: str | None = None) -> go.Figure:
    """Free-form chart builder. y=None means 'count of rows'."""
    data = df.copy()
    if time_bucket and pd.api.types.is_datetime64_any_dtype(data[x]):
        from core.metrics import GRANULARITIES
        data[x] = data[x].dt.to_period(GRANULARITIES[time_bucket]).dt.start_time
    if color:
        top = data[color].value_counts().index[:MAX_SERIES]
        data[color] = data[color].where(data[color].isin(top), OTHER_LABEL).astype(str)

    if kind in ("scatter", "box"):
        if y is None:
            raise ValueError("needs a numeric column")
        sample = data.sample(min(len(data), 4000), random_state=0) if len(data) > 4000 else data
        fig = go.Figure()
        groups = sample.groupby(color) if color else [(None, sample)]
        palette = theme.categorical()
        for i, (name, part) in enumerate(groups):
            c = theme.tok("other") if name == OTHER_LABEL else palette[i % len(palette)]
            if kind == "scatter":
                fig.add_trace(go.Scatter(x=part[x], y=part[y], mode="markers", name=str(name) if name else y_label,
                                         marker=dict(size=7, color=c, opacity=0.7)))
            else:
                fig.add_trace(go.Box(x=part[x] if not color else None, y=part[y], name=str(name) if name else y_label,
                                     marker_color=c, boxpoints=False))
        fig.update_xaxes(title=x_label)
        fig.update_yaxes(title=y_label)
        return theme.style(fig, 400)

    keys = [x] + ([color] if color else [])
    grouped = data.groupby(keys, dropna=False)
    agg_values = grouped.size().rename("value") if y is None else grouped[y].agg(agg).rename("value")
    out = agg_values.reset_index()
    is_time = pd.api.types.is_datetime64_any_dtype(out[x])
    if not is_time:
        order = out.groupby(x)["value"].sum().sort_values(ascending=False)
        keep = order.index[:top_n]
        out = out[out[x].isin(keep)]
        out[x] = pd.Categorical(out[x].astype(str), categories=[str(k) for k in keep], ordered=True)
        out = out.sort_values(x)
    fig = go.Figure()
    series = out.groupby(color, sort=False) if color else [(None, out)]
    palette = theme.categorical()
    for i, (name, part) in enumerate(series):
        c = theme.tok("other") if name == OTHER_LABEL else palette[i % len(palette)]
        label = str(name) if name is not None else y_label
        xs = part[x] if is_time else part[x].astype(str)
        if kind == "bar":
            fig.add_trace(go.Bar(x=xs, y=part["value"], name=label, marker_color=c))
        else:
            fig.add_trace(go.Scatter(x=xs, y=part["value"], name=label, mode="lines" if is_time else "lines+markers",
                                     line=dict(color=c, width=2), fill="tozeroy" if kind == "area" and not color else None,
                                     stackgroup="one" if kind == "area" and color else None))
    fig.update_layout(barmode="stack" if color and kind == "bar" else "group",
                      hovermode="x unified", showlegend=bool(color))
    fig.update_xaxes(title=x_label, tickangle=-35 if not is_time and len(out[x].unique()) > 8 else 0)
    fig.update_yaxes(title=y_label)
    return theme.style(fig, 400)


def auto_result_chart(result: pd.DataFrame) -> go.Figure | None:
    """Pick a sensible chart for an AI answer table: time -> line, category -> bars. None if not chartable."""
    if not isinstance(result, pd.DataFrame) or len(result) < 2 or result.shape[1] < 2:
        return None
    num_cols = [c for c in result.columns if pd.api.types.is_numeric_dtype(result[c])]
    dim_cols = [c for c in result.columns if c not in num_cols]
    if not num_cols or not dim_cols:
        return None
    x, yv = dim_cols[0], num_cols[0]
    data = result.dropna(subset=[yv])
    if pd.api.types.is_datetime64_any_dtype(data[x]):
        data = data.sort_values(x)
        fig = go.Figure(go.Scatter(x=data[x], y=data[yv], mode="lines+markers",
                                   line=dict(color=theme.tok("accent"), width=2)))
        fig.update_layout(hovermode="x unified")
        return theme.style(fig, 300)
    if len(data) > 30:
        return None
    s = data.set_index(data[x].astype(str))[yv]
    return category_bars(s, str(yv).replace("_", " "), top_n=30)


def two_lines(frame: pd.DataFrame, a: str, b: str, a_label: str, b_label: str, target: float | None = None,
              target_label: str = "") -> go.Figure:
    """Two series in the same unit on one axis (e.g. budget vs actual)."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=frame.index, y=frame[a], name=a_label, mode="lines",
                             line=dict(color=theme.tok("ink2"), width=2, dash="dot")))
    fig.add_trace(go.Scatter(x=frame.index, y=frame[b], name=b_label, mode="lines",
                             line=dict(color=theme.tok("accent"), width=2)))
    if target:
        fig.add_hline(y=target, line=dict(color=theme.tok("good"), width=1, dash="dash"),
                      annotation_text=target_label, annotation_position="top left")
    fig.update_layout(hovermode="x unified")
    return theme.style(fig, 340)


def target_chart(table: pd.DataFrame, target: float, actual_label: str, target_label: str,
                 projected: float | None = None, projected_label: str = "") -> go.Figure:
    colors = [theme.tok("good") if v >= target else theme.tok("bad") for v in table["actual"]]
    if projected is not None:
        colors[-1] = theme.tok("other")          # the current period isn't finished: not a miss yet
    fig = go.Figure(go.Bar(x=table.index, y=table["actual"], name=actual_label, marker_color=colors,
                           hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f}<extra></extra>"))
    if projected is not None:
        fig.add_trace(go.Scatter(x=[table.index[-1]], y=[projected], mode="markers", name=projected_label,
                                 marker=dict(size=12, symbol="line-ew-open", color=theme.tok("ink2"),
                                             line=dict(width=3))))
    fig.add_hline(y=target, line=dict(color=theme.tok("ink2"), width=1.5, dash="dash"),
                  annotation_text=target_label, annotation_position="top left")
    fig.update_layout(showlegend=projected is not None)
    return theme.style(fig, 320)


def pair_bars(pairs: pd.DataFrame, value_col: str = "lift", top_n: int = 12) -> go.Figure:
    d = pairs.head(top_n).iloc[::-1]
    labels = [f"{a} + {b}" for a, b in zip(d["item_a"], d["item_b"])]
    colors = [theme.tok("accent") if v > 1 else theme.tok("other") for v in d[value_col]]
    fig = go.Figure(go.Bar(x=d[value_col], y=labels, orientation="h", marker_color=colors,
                           text=[f"{v:.2f}×" for v in d[value_col]], textposition="outside", cliponaxis=False,
                           textfont=dict(color=theme.tok("ink2"), size=11),
                           customdata=d["orders"], hovertemplate="%{y}<br>%{x:.2f}× · %{customdata} orders<extra></extra>"))
    fig.add_vline(x=1, line=dict(color=theme.tok("axis"), width=1, dash="dot"))
    fig.update_yaxes(showgrid=False, showline=False)
    fig.update_xaxes(range=[0, float(d[value_col].max()) * 1.2])
    return theme.style(fig, height=max(240, 32 * len(d) + 70), hover_format=".2f")


def mrr_movements(table: pd.DataFrame, new_label: str, churn_label: str, net_label: str) -> go.Figure:
    """New MRR up (green), cancelled MRR down (red), net as a line."""
    fig = go.Figure()
    fig.add_trace(go.Bar(x=table.index, y=table["new_mrr"], name=new_label, marker_color=theme.tok("good"),
                         hovertemplate="%{x|%b %Y}<br>%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Bar(x=table.index, y=-table["churned_mrr"], name=churn_label, marker_color=theme.tok("bad"),
                         hovertemplate="%{x|%b %Y}<br>%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=table.index, y=table["net_new_mrr"], name=net_label, mode="lines+markers",
                             line=dict(color=theme.tok("ink2"), width=2), marker=dict(size=5)))
    fig.update_layout(barmode="relative", hovermode="x unified")
    fig.add_hline(y=0, line=dict(color=theme.tok("axis"), width=1))
    return theme.style(fig, 340)
