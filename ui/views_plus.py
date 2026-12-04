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
