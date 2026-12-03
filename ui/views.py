"""Tab bodies for the newer views (compare, explore, retention). app.py decides when to show them."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.advanced import (COMPARE_PRESETS, compare_periods, pareto, preset_ranges, price_volume_mix,
                           retention_cohorts)
from core.analysis import label_for
from core.insights import fmt_num
from ui import charts
from ui import components as ui
from ui.i18n import fmt_date, t


def _range_text(r) -> str:
    return f"{fmt_date(r[0])} – {fmt_date(r[1])}"


# ---------------------------------------------------------------- 80/20

def pareto_block(values: pd.Series, labels) -> None:
    p = pareto(values)
    if p is None:
        return
    with st.container(border=True):
        ui.section_header(t("pareto_title"), t("pareto_sub", n=p.n_for_80, total=p.n_groups,
                                                pct=f"{p.pct_groups_for_80:.0f}", metric=labels.metric.lower()))
        ui.chart(charts.pareto_chart(p.table))


# ---------------------------------------------------------------- compare

def compare_tab(df: pd.DataFrame, cfg, labels) -> None:
    dmin, dmax = df[cfg.date_col].min(), df[cfg.date_col].max()
    with st.container(border=True):
        ui.section_header(t("cmp_title"))
        preset = st.selectbox(t("cmp_preset"), COMPARE_PRESETS, format_func=lambda p: t(f"cmp_{p}"),
                              key="cmp_preset", index=2)
        if preset == "custom":
            c1, c2 = st.columns(2)
            default_a, default_b = preset_ranges("last_90", dmin, dmax)
            a = c1.date_input(t("cmp_period_a"), value=(default_a[0].date(), default_a[1].date()),
                              min_value=dmin.date(), max_value=dmax.date(), key="cmp_a")
            b = c2.date_input(t("cmp_period_b"), value=(default_b[0].date(), default_b[1].date()),
                              min_value=dmin.date(), max_value=dmax.date(), key="cmp_b")
            if not (isinstance(a, tuple) and len(a) == 2 and isinstance(b, tuple) and len(b) == 2):
                return
            a_range, b_range = tuple(pd.Timestamp(x) for x in a), tuple(pd.Timestamp(x) for x in b)
        else:
            a_range, b_range = preset_ranges(preset, dmin, dmax)
        st.caption(f"{t('cmp_period_a')}: {_range_text(a_range)} · {t('cmp_period_b')}: {_range_text(b_range)}")

    cmp = compare_periods(df, cfg.date_col, cfg.metric_col, a_range, b_range, cfg.category_col, cfg.agg)
    if not cmp.covered:
        st.info(t("cmp_no_prior", a=_range_text(a_range)))
        return

    metric_name = labels.metric if cfg.metric_col else t("records")
    with st.container(key="kpi_grid"):
        st.metric(f"{metric_name} · {t('col_a')}", fmt_num(cmp.a_total), border=True)
        st.metric(f"{metric_name} · {t('col_b')}", fmt_num(cmp.b_total),
                  delta=f"{cmp.change_pct:+.1f}%" if cmp.change_pct is not None else None, border=True)
        st.metric(t("col_change"), ("+" if cmp.change >= 0 else "") + fmt_num(cmp.change), border=True)

    if cmp.by_group is not None and len(cmp.by_group):
        left, right = st.columns([3, 2])
        with left, st.container(border=True):
            ui.section_header(t("cmp_movers", category=labels.category.lower()))
            ui.chart(charts.change_bars(cmp.by_group))
        with right, st.container(border=True):
            ui.section_header(t("cmp_detail"))
            a_col, b_col, ch, chp, con = t("col_a"), t("col_b"), t("col_change"), t("change_pct"), t("col_contrib")
            st.dataframe(cmp.by_group.rename(columns={"a": a_col, "b": b_col, "change": ch,
                                                      "change_pct": chp, "contribution_pct": con}),
                         width="stretch", height=380,
                         column_config={a_col: st.column_config.NumberColumn(format="compact"),
                                        b_col: st.column_config.NumberColumn(format="compact"),
                                        ch: st.column_config.NumberColumn(format="compact"),
                                        chp: st.column_config.NumberColumn(format="%+.1f%%"),
                                        con: st.column_config.NumberColumn(format="%.0f%%")})

    if cfg.metric_col and cfg.agg == "sum" and cfg.category_col:
        with st.container(border=True):
            ui.section_header(t("pvm_title", metric=labels.metric.lower()), t("pvm_sub"))
            if not cfg.quantity_col:
                st.caption(t("pvm_need"))
                return
            res = price_volume_mix(df, cfg.date_col, cfg.category_col, cfg.metric_col, cfg.quantity_col,
                                   a_range, b_range)
            if res is None:
                st.caption(t("cmp_no_prior", a=_range_text(a_range)))
                return
            steps = [(k, v) for k, v in res.bridge if k in ("pvm_start", "pvm_end") or abs(v) > 1e-9]
            ui.chart(charts.waterfall(steps, t))
            st.caption(t("pvm_explain"))


# ---------------------------------------------------------------- explore

KINDS = ["bar", "line", "area", "scatter", "box"]
EXPLORE_AGGS = ["sum", "mean", "median", "max", "min"]


@st.fragment
def explore_tab(df: pd.DataFrame, numeric_cols: list, text_cols: list, date_cols: list) -> None:
    with st.container(border=True):
        ui.section_header(t("exp_title"), t("exp_sub"))
        dims = date_cols + text_cols + numeric_cols
        c1, c2, c3, c4 = st.columns(4)
        x = c1.selectbox(t("exp_x"), dims, format_func=label_for, key="exp_x")
        COUNT = "__count__"
        y = c2.selectbox(t("exp_y"), [COUNT] + numeric_cols,
                         format_func=lambda c: t("exp_count") if c == COUNT else label_for(c), key="exp_y")
        agg = c3.selectbox(t("exp_agg"), EXPLORE_AGGS, format_func=lambda a: t(f"agg_{a}"), key="exp_agg",
                           disabled=y == COUNT)
        kind = c4.selectbox(t("exp_kind"), KINDS, format_func=lambda k: t(f"kind_{k}"), key="exp_kind")
        c5, c6 = st.columns(2)
        NONE = "__none__"
        color = c5.selectbox(t("exp_color"), [NONE] + [c for c in text_cols if c != x],
                             format_func=lambda c: t("none_option") if c == NONE else label_for(c), key="exp_color")
        bucket = None
        if x in date_cols:
            bucket = c6.segmented_control(t("exp_bucket"), ["day", "week", "month", "quarter"], default="month",
                                          format_func=lambda g: t(f"gran_title_{g}"), key="exp_bucket", required=True)
    y_col = None if y == COUNT else y
    if kind in ("scatter", "box") and y_col is None:
        st.info(t("exp_need_numeric"))
        return
    try:
        fig = charts.explore(df, x, y_col, agg, kind, None if color == NONE else color,
                             label_for(x), t("exp_count") if y_col is None else label_for(y_col),
                             time_bucket=bucket)
    except Exception as e:              # odd column combinations should never break the page
        st.warning(f"{type(e).__name__}: {e}")
        return
    with st.container(border=True):
        ui.chart(fig, key="explore_chart")


# ---------------------------------------------------------------- retention

def retention_tab(df: pd.DataFrame, cfg) -> None:
    if not cfg.entity_col:
        st.info(t("ret_need"))
        return
    c = retention_cohorts(df, cfg.entity_col, cfg.date_col)
    if c is None:
        st.info(t("ret_too_few"))
        return
    month1 = c.retention[1].dropna().mean() if 1 in c.retention.columns else None
    with st.container(key="kpi_grid"):
        st.metric(t("ret_customers"), f"{c.customers:,}", border=True)
        st.metric(t("ret_repeat"), f"{c.repeat_rate:.1f}%", border=True)
        if month1 is not None and pd.notna(month1):
            st.metric(t("ret_month1"), f"{month1:.1f}%", border=True)
    with st.container(border=True):
        ui.section_header(t("ret_title"), t("ret_sub"))
        ui.chart(charts.cohort_heatmap(c.retention.tail(18), c.sizes))
