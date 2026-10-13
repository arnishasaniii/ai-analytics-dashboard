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
    return [theme.OTHER_GREY if str(i) == OTHER_LABEL else theme.ACCENT for i in index]


def trend(series: pd.Series, label: str, *, moving_avg: int | None = None, partial_last: bool = False,
          anomalies: pd.DataFrame | None = None, forecast=None, title: str | None = None,
          height: int = 340) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=series.index, y=series.values, mode="lines", name=label,
                             line=dict(color=theme.ACCENT, width=2), fill="tozeroy",
                             fillcolor="rgba(42,120,214,0.08)"))
    if moving_avg and len(series) >= moving_avg:
        ma = series.rolling(moving_avg, min_periods=1).mean()
        fig.add_trace(go.Scatter(x=ma.index, y=ma.values, mode="lines", name=t("ch_ma", n=moving_avg),
                                 line=dict(color=theme.INK_2, width=1.5, dash="dot")))
    if partial_last and len(series):
        fig.add_trace(go.Scatter(x=[series.index[-1]], y=[series.values[-1]], mode="markers",
                                 name=t("ch_incomplete"), marker=dict(size=10, color=theme.SURFACE,
                                                                       line=dict(color=theme.ACCENT, width=2))))
    if anomalies is not None and len(anomalies):
        fig.add_trace(go.Scatter(x=anomalies.index, y=anomalies["value"], mode="markers", name=t("ch_anomaly"),
                                 marker=dict(size=11, color=theme.BAD, symbol="diamond",
                                             line=dict(color=theme.SURFACE, width=2)),
                                 customdata=anomalies["expected"],
                                 hovertemplate="%{x|%d %b %Y}<br>" + t("ch_actual") + " %{y:,.0f}<br>" + t("ch_expected")
                                 + " ≈ %{customdata:,.0f}<extra></extra>"))
    if forecast is not None:
        idx = forecast.values.index
        if forecast.lower is not None:
            fig.add_trace(go.Scatter(x=list(idx) + list(idx[::-1]),
                                     y=list(forecast.upper.values) + list(forecast.lower.values[::-1]),
                                     mode="lines", fill="toself", fillcolor="rgba(42,120,214,0.12)", line=dict(width=0),
                                     name=t("ch_band"), hoverinfo="skip"))
        bridge_x = [series.index[-1], *idx]
        bridge_y = [series.values[-1], *forecast.values.values]
        fig.add_trace(go.Scatter(x=bridge_x, y=bridge_y, mode="lines", name=t("ch_forecast", method=t("m_" + forecast.method)),
                                 line=dict(color=theme.ACCENT, width=2, dash="dash")))
    fig.update_layout(title=title, hovermode="x unified", showlegend=len(fig.data) > 1)
    return theme.style(fig, height)


def category_bars(values: pd.Series, metric_label: str, top_n: int = 10, title: str | None = None) -> go.Figure:
    """Sorted horizontal bars, long tail folded into 'Other'."""
    s = top_n_with_other(values.dropna(), top_n)
    s = s.iloc[::-1]                               # largest at the top
    fig = go.Figure(go.Bar(
        x=s.values, y=[str(i) for i in s.index], orientation="h", marker_color=_bar_colors(s.index),
        hovertemplate="%{y}<br>" + metric_label + " %{x:,.0f}<extra></extra>",
        text=[_short(v) for v in s.values], textposition="outside", cliponaxis=False,
        textfont=dict(color=theme.INK_2, size=11),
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
                               marker=dict(colors=theme.CATEGORICAL[:len(s)], line=dict(color=theme.SURFACE, width=2)),
                               textinfo="percent", hovertemplate="%{label}<br>%{value:,.0f} · %{percent}<extra></extra>"))
        fig.update_layout(title=title, legend=dict(orientation="v", y=0.5, yanchor="middle", x=1.02))
        return theme.style(fig, 320)
    pct = (top_n_with_other(s, 8) / total * 100).iloc[::-1]
    fig = go.Figure(go.Bar(x=pct.values, y=[str(i) for i in pct.index], orientation="h",
                           marker_color=_bar_colors(pct.index),
                           text=[f"{v:.1f}%" for v in pct.values], textposition="outside", cliponaxis=False,
                           textfont=dict(color=theme.INK_2, size=11),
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
    colors = {name: theme.CATEGORICAL[i] for i, name in enumerate(sorted(map(str, keep)))}
    data = df.assign(_cat=df[cat_col].where(df[cat_col].isin(keep), OTHER_LABEL).astype(str))
    pivot = data.groupby([date_col, "_cat"])[value_col].sum().unstack(fill_value=0)
    fig = go.Figure()
    order = [str(k) for k in keep] + ([OTHER_LABEL] if OTHER_LABEL in pivot.columns else [])
    for name in order:
        if name not in pivot.columns:
            continue
        fig.add_trace(go.Scatter(x=pivot.index, y=pivot[name], mode="lines", name=name,
                                 line=dict(color=colors.get(name, theme.OTHER_GREY), width=2 if name != OTHER_LABEL else 1.5)))
    fig.update_layout(title=title, hovermode="x unified")
    return theme.style(fig, 380)


def heatmap(pivot: pd.DataFrame, title: str | None = None) -> go.Figure:
    fig = go.Figure(go.Heatmap(z=pivot.values, x=[str(c) for c in pivot.columns], y=[str(i) for i in pivot.index],
                               colorscale=[[i / 9, c] for i, c in enumerate(theme.SEQUENTIAL)],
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
        textfont=dict(size=10, color=theme.INK_2),
        marker=dict(size=11, color=theme.ACCENT, line=dict(color=theme.SURFACE, width=2)),
        hovertemplate="%{text}<br>" + x_title + " %{x:,.0f}<br>" + y_title + " %{y:,.0f}<extra></extra>",
    ))
    fig.update_layout(title=title, showlegend=False)
    fig.update_xaxes(title=x_title, tickformat="~s", showgrid=True)
    fig.update_yaxes(title=y_title)
    return theme.style(fig, 380)


def simple_bars(values: pd.Series, value_label: str, title: str | None = None, color: str | None = None) -> go.Figure:
    s = values.sort_values(ascending=True)
    fig = go.Figure(go.Bar(x=s.values, y=[str(i) for i in s.index], orientation="h",
                           marker_color=color or theme.ACCENT,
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
