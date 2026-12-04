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
                              key="cmp_preset", index=COMPARE_PRESETS.index("last_month_yoy"))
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
                                                      "change_pct": chp, "contribution_pct": con})
                         .rename_axis(labels.category),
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


# ---------------------------------------------------------------- budget vs actual

def budget_tab(df: pd.DataFrame, cfg, labels) -> None:
    from core.advanced import budget_variance, variance_over_time
    actual, budget = cfg.metric_col, cfg.secondary_col
    total = budget_variance(df, None, actual, budget).iloc[0]
    with st.container(key="kpi_grid"):
        st.metric(t("bud_budget"), fmt_num(total["budget"]), border=True)
        st.metric(t("bud_actual"), fmt_num(total["actual"]), border=True)
        st.metric(t("bud_variance"), ("+" if total["variance"] >= 0 else "") + fmt_num(total["variance"]),
                  delta=f"{total['variance_pct']:+.1f}%" if pd.notna(total["variance_pct"]) else None,
                  delta_color="inverse", border=True, help=t("bud_variance_help"))
    if cfg.date_col:
        with st.container(border=True):
            ui.section_header(t("bud_over_time"), t("bud_over_time_sub"))
            ui.chart(charts.two_lines(variance_over_time(df, cfg.date_col, actual, budget), "budget", "actual",
                                      t("bud_budget"), t("bud_actual")))
    if cfg.category_col:
        by = budget_variance(df, cfg.category_col, actual, budget)
        left, right = st.columns([3, 2])
        with left, st.container(border=True):
            ui.section_header(t("bud_by", category=labels.category.lower()), t("bud_by_sub"))
            ui.chart(charts.change_bars(by.sort_values("variance", key=lambda s: s.abs(), ascending=False),
                                        col="variance", higher_is_good=False))
        with right, st.container(border=True):
            ui.section_header(t("cmp_detail"))
            b, a, v, vp = t("bud_budget"), t("bud_actual"), t("bud_variance"), t("bud_variance_pct")
            st.dataframe(by.rename(columns={"budget": b, "actual": a, "variance": v, "variance_pct": vp})
                         .rename_axis(labels.category),
                         width="stretch", height=380,
                         column_config={b: st.column_config.NumberColumn(format="compact"),
                                        a: st.column_config.NumberColumn(format="compact"),
                                        v: st.column_config.NumberColumn(format="compact"),
                                        vp: st.column_config.NumberColumn(format="%+.1f%%")})


# ---------------------------------------------------------------- marketing efficiency

def marketing_group_column(cfg, text_cols) -> str | None:
    for hint in ("channel", "source", "platform", "network", "campaign"):
        for col in text_cols:
            if hint in str(col).lower():
                return col
    return cfg.category_col


def marketing_tab(df: pd.DataFrame, cols: dict, group_col: str | None) -> None:
    from core.advanced import marketing_efficiency
    m = marketing_efficiency(df, group_col, cols)
    paid = df[df[cols["spend"]] > 0]                       # headline ratios: paid activity only
    total = marketing_efficiency(paid if len(paid) else df, None, cols).iloc[0]
    total["spend"] = df[cols["spend"]].sum()
    with st.container(key="kpi_grid"):
        st.metric(t("mkt_spend"), fmt_num(total["spend"]), border=True)
        if "roas" in total:
            st.metric(t("mkt_roas"), f"{total['roas']:.2f}×" if pd.notna(total["roas"]) else "—",
                      border=True, help=t("mkt_roas_help"))
        if "cpa" in total:
            st.metric(t("mkt_cpa"), fmt_num(total["cpa"]) if pd.notna(total["cpa"]) else "—",
                      border=True, help=t("mkt_cpa_help"))
        if "ctr_pct" in total:
            st.metric(t("mkt_ctr"), f"{total['ctr_pct']:.2f}%", border=True)
    if group_col:
        key = "roas" if "roas" in m else "cpa"
        left, right = st.columns([2, 3])
        with left, st.container(border=True):
            ui.section_header(t("mkt_by", metric=t(f"mkt_{key}"), group=label_for(group_col).lower()),
                              t("mkt_roas_help") if key == "roas" else t("mkt_cpa_help"))
            ui.chart(charts.simple_bars(m[key].dropna(), t(f"mkt_{key}")))
        with right, st.container(border=True):
            ui.section_header(t("cmp_detail"))
            names = {"spend": t("mkt_spend"), "revenue": t("mkt_revenue"), "roas": t("mkt_roas"),
                     "conversions": t("mkt_conversions"), "cpa": t("mkt_cpa"), "clicks": t("mkt_clicks"),
                     "cpc": t("mkt_cpc"), "ctr_pct": t("mkt_ctr"), "cvr_pct": t("mkt_cvr")}
            conf = {names[c]: st.column_config.NumberColumn(format="%.2f" if c in ("roas", "cpc", "cpa") else
                                                            "%.2f%%" if c.endswith("_pct") else "compact")
                    for c in m.columns}
            st.dataframe(m.rename(columns=names), width="stretch", column_config=conf)


# ---------------------------------------------------------------- basket analysis

def basket_tab(df: pd.DataFrame, cfg, labels) -> None:
    from core.advanced import basket_pairs
    pairs = basket_pairs(df, cfg.order_col, cfg.category_col)
    if pairs is None:
        st.info(t("bsk_too_few"))
        return
    with st.container(border=True):
        ui.section_header(t("bsk_title", category=labels.category), t("bsk_sub"))
        ui.chart(charts.pair_bars(pairs))
        st.caption(t("bsk_explain"))
    with st.container(border=True):
        ui.section_header(t("cmp_detail"))
        a, b, o, sup, con, lift = (t("bsk_a"), t("bsk_b"), t("bsk_orders"), t("bsk_support"),
                                   t("bsk_confidence"), t("bsk_lift"))
        st.dataframe(pairs.rename(columns={"item_a": a, "item_b": b, "orders": o, "support_pct": sup,
                                           "confidence_pct": con, "lift": lift}),
                     width="stretch", hide_index=True,
                     column_config={sup: st.column_config.NumberColumn(format="%.1f%%"),
                                    con: st.column_config.NumberColumn(format="%.0f%%"),
                                    lift: st.column_config.NumberColumn(format="%.2f×")})


# ---------------------------------------------------------------- targets

def target_block(period_series, target: float, labels, granularity: str, last_date) -> None:
    from core.advanced import target_progress
    from core.metrics import GRANULARITIES
    from ui.i18n import period_label
    if period_series is None or not target:
        return
    values = period_series.values
    period_end = values.index[-1].to_period(GRANULARITIES[granularity]).end_time if len(values) else None
    st_ = target_progress(values.tail(24), target, period_series.partial_last, period_end, last_date)
    if st_ is None:
        return
    current = period_label(values.index[-1], granularity)
    with st.container(border=True):
        ui.section_header(t("tgt_title", metric=labels.metric, gran=t(f"gran_{granularity}")),
                          t("tgt_sub", target=fmt_num(target), hit=f"{st_.hit_rate:.0f}"))
        if st_.projected is not None:
            on_track = st_.projected >= target
            msg = t("tgt_on_track" if on_track else "tgt_off_track", period=current,
                    projected=fmt_num(st_.projected), pct=f"{st_.projected / target * 100:.0f}")
            (st.success if on_track else st.warning)(msg, icon=":material/flag:")
        ui.chart(charts.target_chart(st_.table, target, labels.metric, t("tgt_line"),
                                     st_.projected, t("tgt_projected")))


# ---------------------------------------------------------------- data fixes and joins

def _step_text(op: dict) -> str:
    kind = op["op"]
    if kind == "rename":
        from core.detection import standardize_column_name
        return t("step_rename", col=op["col"], to=standardize_column_name(op["to"]))
    if kind == "retype":
        return t("step_retype", col=op["col"], to=t(f"type_{op['to']}").lower())
    if kind == "fill":
        return t("step_fill", col=op["col"], how=t(f"fill_{op['how']}").lower())
    if kind == "drop":
        return t("step_drop", col=op["col"])
    return t("step_join", label=op.get("label", ""), left_on=op.get("left_on", ""))


def fix_data_panel(df: pd.DataFrame, ops: list, on_add, on_undo, on_reset) -> None:
    """Small form to add one fix at a time; on_add(op) validates and stores it."""
    with st.container(border=True):
        ui.section_header(t("fix_title"), t("fix_sub"))
        kind = st.segmented_control(t("fix_title"), ["rename", "retype", "fill", "drop"], default="retype",
                                    format_func=lambda k: t(f"op_{k}"), key="fix_kind", required=True,
                                    label_visibility="collapsed")
        with st.form("fix_form", border=False):
            c1, c2 = st.columns(2)
            col = c1.selectbox(t("fix_column"), list(df.columns), key="fix_col")
            op = {"op": kind, "col": col}
            if kind == "rename":
                op["to"] = c2.text_input(t("new_name"), key="fix_name", max_chars=60)
            elif kind == "retype":
                op["to"] = c2.selectbox(t("to_type"), ["number", "date", "text"],
                                        format_func=lambda x: t(f"type_{x}"), key="fix_type")
                op["dayfirst"] = st.checkbox(t("dayfirst"), key="fix_dayfirst")
            elif kind == "fill":
                op["how"] = c2.selectbox(t("fill_how"), ["zero", "mean", "median", "value", "drop_rows"],
                                         format_func=lambda x: t(f"fill_{x}"), key="fix_how")
                op["value"] = st.text_input(t("fill_value_input"), key="fix_value", max_chars=60)
            if st.form_submit_button(t("apply"), icon=":material/check:", type="primary"):
                on_add(op)
        if ops:
            st.markdown(f"**{t('applied_steps')}**")
            st.markdown("\n".join(f"{i}. {_step_text(o)}" for i, o in enumerate(ops, 1)))
            with st.container(horizontal=True):
                st.button(t("undo"), icon=":material/undo:", on_click=on_undo, key="fix_undo")
                st.button(t("reset_fixes"), icon=":material/restart_alt:", type="tertiary", on_click=on_reset,
                          key="fix_reset")


def join_panel(df: pd.DataFrame, read_file, on_join) -> None:
    """read_file(bytes, name) -> DataFrame; on_join(bytes, name, left_on, right_on)."""
    from core.transform import join_lookup
    with st.container(border=True):
        ui.section_header(t("join_title"), t("join_sub"))
        f = st.file_uploader(t("join_upload"), type=["csv", "xlsx", "xls"], key="join_upload")
        if f is None:
            return
        try:
            right = read_file(f.getvalue(), f.name)
        except Exception as e:                       # shown, never raised
            st.error(f"{type(e).__name__}: {e}")
            return
        c1, c2 = st.columns(2)
        text_like = [c for c in df.columns if not pd.api.types.is_float_dtype(df[c])]
        left_on = c1.selectbox(t("join_left"), text_like, key="join_left")
        right_on = c2.selectbox(t("join_right"), list(right.columns), key="join_right",
                                index=next((i for i, c in enumerate(right.columns)
                                            if str(c).lower() == str(left_on).lower()), 0))
        _, stats = join_lookup(df.head(5000), right, left_on, right_on)
        st.caption(t("join_preview", pct=f"{stats['matched_pct']:.0f}",
                     cols=", ".join(map(str, stats["new_columns"])) or "—"))
        if stats["right_duplicates"]:
            st.caption(t("join_dups", n=stats["right_duplicates"]))
        if st.button(t("join_button"), type="primary", icon=":material/add_link:", key="join_go"):
            on_join(f.getvalue(), f.name, left_on, right_on)


# ---------------------------------------------------------------- shared report (read-only)

EMBED_PARTS = ("kpis", "trend", "top")


def shared_part(snap: dict, part: str, app_url: str) -> None:
    """One read-only piece of a shared report, for embedding in another page (an iframe)."""
    if part == "kpis":
        with st.container(key="kpi_grid"):
            for k in snap["kpis"]:
                st.metric(k["label"], k["value"], delta=f"{k['delta']:+.1f}%" if k["delta"] is not None else None,
                          border=True)
    elif part == "trend" and snap.get("trend"):
        tr = snap["trend"]
        series = pd.Series(tr["y"], index=pd.to_datetime(tr["x"], errors="coerce")).dropna()
        ui.section_header(f"{tr['label']} · {t('shared_trend')}")
        ui.chart(charts.trend(series, tr["label"], height=300))
    elif part == "top" and snap.get("top"):
        tp = snap["top"]
        ui.section_header(t("shared_top", label=tp["label"]))
        ui.chart(charts.category_bars(pd.Series(tp["y"], index=tp["x"]), tp["label"], top_n=12))
    else:
        st.caption(t("embed_missing"))
    st.caption(" · ".join(x for x in [snap["source"], snap["date_span"]] if x))
    st.html(f'<div class="ax-embed-foot"><a href="{ui.html.escape(app_url, quote=True)}" target="_blank" '
            f'rel="noopener">{ui.html.escape(t("embed_made_with"))}</a></div>')


def shared_report(snap: dict, app_url: str) -> None:
    """Render a validated snapshot. All text goes through escaping components."""
    from core.insights import Insight
    st.badge(t("shared_banner"), icon=":material/visibility:", color="blue")
    ui.section_header(snap["title"], " · ".join(x for x in [snap["source"], snap["date_span"]] if x))
    if snap["filters"]:
        st.caption("; ".join(snap["filters"]))
    with st.container(key="kpi_grid"):
        for k in snap["kpis"]:
            st.metric(k["label"], k["value"], delta=f"{k['delta']:+.1f}%" if k["delta"] is not None else None,
                      border=True)
    items = [Insight(kind=i["kind"], key=f"shared_{n}", headline=i["headline"], text=i["text"])
             for n, i in enumerate(snap["insights"])]
    tags = {i["kind"]: i["tag"] for i in snap["insights"]}
    with st.container(key="insight_grid"):
        for n, item in enumerate(items):
            with st.container(border=True):
                st.html(f'<div class="ax-insight-head"><span class="ax-tag-pill ax-tag-{item.kind}">'
                        f'{ui.html.escape(tags.get(item.kind, ""))}</span></div>'
                        f'<div class="ax-headline">{ui.html.escape(item.headline)}</div>'
                        f'<div class="ax-insight-text">{ui._rich(item.text)}</div>')
    left, right = st.columns([3, 2])
    if snap.get("trend"):
        tr = snap["trend"]
        series = pd.Series(tr["y"], index=pd.to_datetime(tr["x"], errors="coerce")).dropna()
        with left, st.container(border=True):
            ui.section_header(f"{tr['label']} · {t('shared_trend')}")
            ui.chart(charts.trend(series, tr["label"], height=320))
    if snap.get("top"):
        tp = snap["top"]
        with right, st.container(border=True):
            ui.section_header(t("shared_top", label=tp["label"]))
            ui.chart(charts.category_bars(pd.Series(tp["y"], index=tp["x"]), tp["label"], top_n=12))
    st.link_button(t("shared_cta"), app_url, type="primary", icon=":material/arrow_forward:")
