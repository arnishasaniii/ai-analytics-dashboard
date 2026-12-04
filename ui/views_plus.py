"""Views for drivers of change, what-if planning and comparing two files."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.drivers import change_drivers, top_movers
from core.filediff import DiffError, compare_files
from core.insights import fmt_num
from core.whatif import break_even_volume, run_scenario
from ui import charts
from ui import components as ui
from ui.i18n import fmt_date, period_label, t


def signed(v: float) -> str:
    return ("+" if v >= 0 else "−") + fmt_num(abs(v))


# ---------------------------------------------------------------- why did it change?

def drivers_block(df: pd.DataFrame, cfg, labels, comparison, granularity: str) -> None:
    """Expandable explanation of the last period-over-period change, by group."""
    if comparison is None or cfg.agg != "sum" or not cfg.metric_col:
        return
    dims = [(c, lbl) for c, lbl in ((cfg.category_col, labels.category), (cfg.segment_col, labels.segment)) if c]
    if not dims:
        return
    with st.expander(t("why_title", metric=labels.metric.lower()), icon=":material/troubleshoot:"):
        names = {c: lbl for c, lbl in dims}
        dim = dims[0][0]
        if len(dims) > 1:
            dim = st.segmented_control(t("why_by"), list(names), default=dim, format_func=names.get,
                                       key="why_dim", required=True) or dim
        d = change_drivers(df, cfg.date_col, cfg.metric_col, dim, granularity,
                           comparison.current_start, comparison.previous_start)
        if d is None or not d.total_change:
            st.caption(t("why_flat"))
            return
        movers = top_movers(d, 3)
        offsets = [(str(g), float(v)) for g, v in d.table["change"].items()
                   if v and (v > 0) != (d.total_change > 0)][:2]
        text = t("why_sentence", metric=labels.metric,
                 direction=t("went_up" if d.total_change > 0 else "went_down"),
                 change=fmt_num(abs(d.total_change)),
                 previous=period_label(comparison.previous_start, granularity),
                 current=period_label(comparison.current_start, granularity),
                 movers=", ".join(f"**{g}** ({signed(v)})" for g, v in movers))
        if offsets:
            text += " " + t("why_offset", movers=", ".join(f"**{g}** ({signed(v)})" for g, v in offsets))
        st.markdown(text)
        ui.chart(charts.change_bars(d.table, top_n=10), key="why_chart")
        prev, cur, ch, chp, sh = (period_label(comparison.previous_start, granularity),
                                  period_label(comparison.current_start, granularity),
                                  t("col_change"), t("change_pct"), t("why_share"))
        st.dataframe(d.table.head(25).rename(columns={"previous": prev, "current": cur, "change": ch,
                                                      "change_pct": chp, "share_of_change": sh})
                     .rename_axis(names[dim]),
                     width="stretch", height=260,
                     column_config={prev: st.column_config.NumberColumn(format="compact"),
                                    cur: st.column_config.NumberColumn(format="compact"),
                                    ch: st.column_config.NumberColumn(format="compact"),
                                    chp: st.column_config.NumberColumn(format="%+.1f%%"),
                                    sh: st.column_config.NumberColumn(format="%.0f%%")})
        st.caption(t("why_note"))


# ---------------------------------------------------------------- what if

def whatif_tab(df: pd.DataFrame, cfg, labels, span_text: str | None) -> None:
    if not cfg.metric_col or cfg.agg != "sum":
        st.info(t("wi_need_sum"))
        return
    with st.container(border=True):
        ui.section_header(t("wi_title"), t("wi_sub", period=span_text or t("wi_all_data")))
        c1, c2, c3 = st.columns(3)
        price = c1.slider(t("wi_price"), -50, 50, 0, step=1, format="%d%%", key="wi_price", help=t("wi_price_help"))
        volume = c2.slider(t("wi_volume"), -50, 50, 0, step=1, format="%d%%", key="wi_volume",
                           help=t("wi_volume_help"))
        elasticity = c3.number_input(t("wi_elasticity"), min_value=-3.0, max_value=0.0, value=0.0, step=0.1,
                                     key="wi_elasticity", help=t("wi_elasticity_help"))
        be = break_even_volume(price)
        if price and be is not None:
            st.caption(t("wi_break_even_up" if price > 0 else "wi_break_even_down", price=f"{price:+d}",
                         volume=f"{abs(be):.1f}", metric_word=labels.metric.lower()))

    overrides = {}
    if cfg.category_col:
        with st.expander(t("wi_per_group", category=labels.category.lower()), icon=":material/tune:"):
            top = df.groupby(df[cfg.category_col].astype(str))[cfg.metric_col].sum().nlargest(15)
            p_col, v_col = t("wi_price_short"), t("wi_volume_short")
            base = pd.DataFrame({p_col: float(price), v_col: float(volume)}, index=top.index)
            edited = st.data_editor(base.rename_axis(labels.category), key="wi_editor", width="stretch",
                                    column_config={p_col: st.column_config.NumberColumn(format="%+.0f%%",
                                                                                        min_value=-100, max_value=500),
                                                   v_col: st.column_config.NumberColumn(format="%+.0f%%",
                                                                                        min_value=-100, max_value=500)})
            for g, row in edited.iterrows():
                if row[p_col] != price or row[v_col] != volume:
                    overrides[str(g)] = (row[p_col], row[v_col])
            st.caption(t("wi_per_group_note"))

    sc = run_scenario(df, cfg.metric_col, cfg.category_col, cfg.quantity_col, price, volume, elasticity, overrides)
    with st.container(key="kpi_grid"):
        st.metric(t("wi_baseline", metric=labels.metric), fmt_num(sc.baseline), border=True)
        st.metric(t("wi_scenario", metric=labels.metric), fmt_num(sc.scenario),
                  delta=f"{sc.change_pct:+.1f}%" if sc.change_pct is not None else None, border=True)
        st.metric(t("col_change"), signed(sc.change), border=True)
        if sc.units_baseline:
            st.metric(t("wi_units"), fmt_num(sc.units_scenario),
                      delta=(f"{units_pct:+.1f}%" if abs(units_pct := (sc.units_scenario / sc.units_baseline - 1) * 100)
                             >= 0.05 else None), border=True)

    if cfg.category_col and len(sc.table) > 1 and abs(sc.change) > 0:
        left, right = st.columns([3, 2])
        with left, st.container(border=True):
            ui.section_header(t("wi_impact", category=labels.category.lower()))
            ui.chart(charts.change_bars(sc.table.reindex(sc.table["change"].abs().sort_values(ascending=False).index)),
                     key="wi_chart")
        with right, st.container(border=True):
            ui.section_header(t("cmp_detail"))
            b, s, ch = t("wi_base_short"), t("wi_scen_short"), t("col_change")
            st.dataframe(sc.table[["baseline", "scenario", "change"]].rename(
                columns={"baseline": b, "scenario": s, "change": ch}).rename_axis(labels.category),
                width="stretch", height=360,
                column_config={c: st.column_config.NumberColumn(format="compact") for c in (b, s, ch)})
    st.caption(t("wi_disclaimer"))


# ---------------------------------------------------------------- compare two files

def file_compare_panel(df: pd.DataFrame, cfg, labels, read_file) -> None:
    """read_file(bytes, name) -> cleaned DataFrame prepared like the current one."""
    with st.container(border=True):
        ui.section_header(t("fd_title"), t("fd_sub"))
        f = st.file_uploader(t("fd_upload"), type=["csv", "xlsx", "xls"], key="fd_upload")
        if f is None:
            return
        try:
            other = read_file(f.getvalue(), f.name)
        except Exception as e:                       # shown, never raised
            st.error(t("fd_read_error", err=type(e).__name__))
            return
        order = st.segmented_control(t("fd_order"), ["older", "newer"], default="older", key="fd_order",
                                     format_func=lambda o: t(f"fd_{o}"), required=True) or "older"
        old, new = (other, df) if order == "older" else (df, other)
        try:
            d = compare_files(old, new, cfg.metric_col, cfg.category_col, cfg.date_col, cfg.agg)
        except DiffError as e:
            st.error(t(f"fd_err_{e.code}", **e.params))
            return

        with st.container(key="kpi_grid"):
            st.metric(t("fd_rows"), f"{d.rows_new:,}", delta=f"{d.rows_new - d.rows_old:+,}", delta_color="off",
                      border=True)
            if d.total_new is not None:
                st.metric(labels.metric, fmt_num(d.total_new),
                          delta=f"{d.total_change_pct:+.1f}%" if d.total_change_pct is not None else None,
                          border=True)
                st.metric(t("col_change"), signed(d.total_new - d.total_old), border=True)
            if d.by_group is not None:
                counts = d.by_group["status"].value_counts()
                st.metric(t("fd_groups_changed", category=labels.category.lower()),
                          f"{int(counts.get('changed', 0)):,}", border=True,
                          help=t("fd_groups_help", new=int(counts.get("new", 0)), gone=int(counts.get("gone", 0))))
        notes = []
        if d.span_old and d.span_new:
            notes.append(t("fd_spans", old=f"{fmt_date(d.span_old[0])} – {fmt_date(d.span_old[1])}",
                           new=f"{fmt_date(d.span_new[0])} – {fmt_date(d.span_new[1])}"))
        if d.cols_added:
            notes.append(t("fd_cols_added", cols=", ".join(map(str, d.cols_added[:8]))))
        if d.cols_removed:
            notes.append(t("fd_cols_removed", cols=", ".join(map(str, d.cols_removed[:8]))))
        if notes:
            st.caption(" · ".join(notes))
        if d.by_group is not None and len(d.by_group):
            moved = d.by_group[d.by_group["change"] != 0]
            if len(moved):
                ui.section_header(t("cmp_movers", category=labels.category.lower()))
                ui.chart(charts.change_bars(moved), key="fd_chart")
            o, n, ch, chp, stt = t("fd_old"), t("fd_new"), t("col_change"), t("change_pct"), t("fd_status")
            st.dataframe(d.by_group.assign(status=d.by_group["status"].map(lambda s: t(f"fd_st_{s}")))
                         .rename(columns={"old": o, "new": n, "change": ch, "change_pct": chp, "status": stt})
                         .rename_axis(labels.category),
                         width="stretch", height=320,
                         column_config={o: st.column_config.NumberColumn(format="compact"),
                                        n: st.column_config.NumberColumn(format="compact"),
                                        ch: st.column_config.NumberColumn(format="compact"),
                                        chp: st.column_config.NumberColumn(format="%+.1f%%")})


# ---------------------------------------------------------------- subscriptions (MRR, churn)

def subscriptions_tab(df: pd.DataFrame, cols: dict, group_col: str | None, group_label: str) -> None:
    from core.analysis import label_for
    from core.saas import recent_churn, subscription_stats
    stats = subscription_stats(df, cols["start"], cols["end"], cols["amount"])
    if stats is None or stats.table.empty:
        st.info(t("not_enough_dates", gran=t("gran_month")))
        return
    tab, done = stats.table, stats.complete
    last = tab.iloc[-1]
    churn = recent_churn(stats)
    with st.container(key="kpi_grid"):
        prev = tab["mrr"].iloc[-2] if len(tab) > 1 else None
        st.metric(t("subs_mrr"), fmt_num(last["mrr"]), help=t("subs_mrr_help"), border=True,
                  delta=f"{(last['mrr'] / prev - 1) * 100:+.1f}%" if prev else None,
                  chart_data=tab["mrr"].tail(12).tolist(), chart_type="area")
        st.metric(t("subs_arr"), fmt_num(last["mrr"] * 12), help=t("subs_arr_help"), border=True)
        st.metric(t("subs_customers"), f"{int(last['customers']):,}", border=True)
        st.metric(t("subs_churn"), f"{churn:.1f}%" if churn is not None else "—", help=t("subs_churn_help"),
                  border=True)
    if len(done):
        st.caption(t("subs_net_new") + f" ({period_label(done.index[-1], 'month')}): "
                   + signed(done["net_new_mrr"].iloc[-1]) + " · " + t("subs_cols", start=label_for(cols["start"]),
                                                                       end=label_for(cols["end"]),
                                                                       amount=label_for(cols["amount"])))
    left, right = st.columns(2)
    with left, st.container(border=True):
        ui.section_header(t("subs_mrr_title"), t("subs_mrr_sub"))
        ui.chart(charts.trend(tab["mrr"], "MRR", partial_last=stats.partial_last, height=320), key="subs_mrr")
    with right, st.container(border=True):
        ui.section_header(t("subs_moves_title"), t("subs_moves_sub"))
        ui.chart(charts.mrr_movements(tab.tail(18), t("subs_new"), t("subs_churned"), t("subs_net")),
                 key="subs_moves")
    if group_col and group_col in df.columns:
        end = df[cols["end"]]
        active = df[end.isna() | (end > df[cols["start"]].max())]
        by = active.groupby(group_col)[cols["amount"]].sum().sort_values(ascending=False)
        if len(by):
            with st.container(border=True):
                ui.section_header(t("subs_by", group=group_label.lower()))
                ui.chart(charts.category_bars(by, "MRR", top_n=10), key="subs_by")
    with st.expander(t("cmp_detail"), icon=":material/table:"):
        m, n, c, ch = t("subs_new"), t("subs_churned"), t("subs_net"), t("subs_churn_col")
        st.dataframe(tab.iloc[::-1].rename(columns={"mrr": "MRR", "customers": t("subs_customers"), "new_mrr": m,
                                                    "churned_mrr": n, "net_new_mrr": c, "churn_pct": ch})
                     .rename_axis(t("subs_month")),
                     width="stretch", height=320,
                     column_config={"MRR": st.column_config.NumberColumn(format="compact"),
                                    m: st.column_config.NumberColumn(format="compact"),
                                    n: st.column_config.NumberColumn(format="compact"),
                                    c: st.column_config.NumberColumn(format="compact"),
                                    ch: st.column_config.NumberColumn(format="%.1f%%"),
                                    t("subs_month"): st.column_config.DateColumn(format="MMM YYYY")})


# ---------------------------------------------------------------- stock cover

def stock_cover_block(df: pd.DataFrame, cfg, labels) -> None:
    from core.operations import stock_cover
    table = stock_cover(df, cfg.date_col, cfg.category_col, cfg.metric_col, cfg.secondary_col)
    if table is None or table.empty:
        return
    counts = table["status"].value_counts()
    with st.container(border=True):
        ui.section_header(t("stk_title", category=labels.category.lower()),
                          t("stk_sub", sales=labels.metric.lower()))
        st.caption(t("stk_summary", out=int(counts.get("out", 0)), low=int(counts.get("low", 0)),
                     high=int(counts.get("high", 0))))
        s_, w_, c_, st_ = t("stk_stock"), t("stk_weekly"), t("stk_cover"), t("stk_status")
        shown = table.assign(status=table["status"].map(lambda x: t(f"stk_{x}")),
                             weeks_cover=table["weeks_cover"].replace(float("inf"), float("nan")))
        st.dataframe(shown.rename(columns={"stock": s_, "weekly_sales": w_, "weeks_cover": c_, "status": st_})
                     .rename_axis(labels.category),
                     width="stretch", height=min(420, 38 * len(table) + 40),
                     column_config={s_: st.column_config.NumberColumn(format="compact"),
                                    w_: st.column_config.NumberColumn(format="%.1f"),
                                    c_: st.column_config.ProgressColumn(format="%.1f", min_value=0, max_value=16)})


# ---------------------------------------------------------------- busy hours

def health_list(issues: list, labels) -> None:
    from core.analysis import label_for
    for issue in issues:
        p = dict(issue.params)
        if "col" in p:
            p["col"] = label_for(p["col"])
        if "unit" in p:
            p["unit"] = t("health_unit_" + p["unit"])
        icon = ":material/warning:" if issue.severity == "warn" else ":material/info:"
        st.markdown(f"{icon} " + t("health_" + issue.key, **p))
    st.caption(t("health_note"))


def busy_hours_block(df: pd.DataFrame, cfg, labels) -> None:
    from core.operations import busy_hours, has_time_of_day
    if not cfg.date_col or not has_time_of_day(df[cfg.date_col]):
        return
    grid = busy_hours(df, cfg.date_col, cfg.metric_col if cfg.agg == "sum" else None)
    if grid is None or grid.empty:
        return
    days = t("weekdays").split(",")
    grid = grid.rename(index=lambda d: days[int(d)], columns=lambda h: f"{int(h):02d}:00")
    with st.container(border=True):
        ui.section_header(t("busy_title", metric=(labels.metric if cfg.metric_col else t("records"))),
                          t("busy_sub"))
        ui.chart(charts.heatmap(grid), key="busy_hours")
