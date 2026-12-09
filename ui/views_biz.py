"""Dashboard blocks for goals, notes, customer groups, discounts, seasonality and profit."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.analysis import label_for
from core.business import (customer_groups, discount_effect, find_cost_column, find_discount_column,
                           profit_table, seasonality)
from core.insights import fmt_num
from reports.excel import safe_csv_bytes
from ui import charts
from ui import components as ui
from ui.i18n import t

PERIOD_NAMES = {"month": "month", "quarter": "quarter", "year": "year"}


def _period_text(gs) -> str:
    if gs.period == "month":
        return gs.start.strftime("%b %Y")
    if gs.period == "quarter":
        return f"Q{gs.start.quarter} {gs.start.year}"
    return str(gs.start.year)


# ------------------------------------------------------------------ goal

def goal_card(gs, labels) -> None:
    if gs is None:
        return
    with st.container(border=True, key="goal_card"):
        ui.section_header(t("goal_title", period=_period_text(gs)),
                          t("goal_sub", as_of=gs.as_of.strftime("%d %b %Y")))
        st.progress(min(gs.done_pct / 100, 1.0))
        left, right = st.columns([3, 2], vertical_alignment="center")
        left.markdown(t("goal_progress", actual=fmt_num(gs.actual), goal=fmt_num(gs.goal), pct=f"{gs.done_pct:.0f}",
                        elapsed=f"{gs.elapsed_pct:.0f}", period=PERIOD_NAMES[gs.period]))
        if gs.actual >= gs.goal:
            right.badge(t("goal_reached"), icon=":material/emoji_events:", color="green")
        elif gs.as_of >= gs.end:
            right.badge(t("goal_missed", short=fmt_num(gs.goal - gs.actual)), icon=":material/flag:", color="orange")
        elif gs.on_pace:
            right.badge(t("goal_on_pace", projected=fmt_num(gs.projected)), icon=":material/trending_up:", color="green")
        else:
            right.badge(t("goal_behind", projected=fmt_num(gs.projected)), icon=":material/trending_down:",
                        color="orange")
            if gs.needed_per_day:
                st.caption(t("goal_needed", per_day=fmt_num(gs.needed_per_day),
                             days=(gs.end - gs.as_of).days, metric=labels.metric.lower()))


def goal_text(gs) -> str:
    """Plain one-line summary, e.g. "Dec 2026: 62,000 of 100,000 (62%), on pace for about 104,000"."""
    if gs.actual >= gs.goal:
        state_text = t("goal_reached")
    elif gs.as_of >= gs.end:
        state_text = t("goal_missed", short=fmt_num(gs.goal - gs.actual))
    else:
        state_text = t("goal_on_pace" if gs.on_pace else "goal_behind", projected=fmt_num(gs.projected))
    return (f"{_period_text(gs)}: {fmt_num(gs.actual)} / {fmt_num(gs.goal)} ({gs.done_pct:.0f}%). "
            f"{state_text}")


def goal_inputs(state) -> dict | None:
    """Sidebar: total to reach this month / quarter / year. Returns {"period", "amount"} or None."""
    with st.expander(t("goal_section"), icon=":material/flag:"):
        period = st.segmented_control(t("goal_period"), list(PERIOD_NAMES), format_func=lambda p: t(f"goal_p_{p}"),
                                      key="goal_period", required=True,
                                      **({} if "goal_period" in state else {"default": "month"}))
        amount = st.number_input(t("goal_amount"), min_value=0.0, step=None, placeholder="—", key="goal_amount",
                                 help=t("goal_help"), **({} if "goal_amount" in state else {"value": None}))
    return {"period": period or "month", "amount": float(amount)} if amount else None


# ------------------------------------------------------------------ notes

def notes_panel(state, dmin, dmax) -> None:
    notes = state.setdefault("notes", [])
    with st.expander(t("notes_section") + (f" ({len(notes)})" if notes else ""), icon=":material/sticky_note_2:"):
        st.caption(t("notes_help"))
        for i, n in enumerate(list(notes)):
            c1, c2 = st.columns([5, 1], vertical_alignment="center")
            c1.markdown(f"**{pd.Timestamp(n['date']).strftime('%d %b %Y')}** · {n['text']}")
            if c2.button("", key=f"note_rm_{i}", icon=":material/close:", type="tertiary", help=t("notes_remove")):
                notes.pop(i)
                st.rerun()
        with st.form("note_add", clear_on_submit=True, border=False):
            when = st.date_input(t("notes_date"), value=dmax, min_value=dmin, max_value=dmax, key="note_date")
            text = st.text_input(t("notes_text"), max_chars=80, placeholder=t("notes_placeholder"), key="note_text")
            if st.form_submit_button(t("notes_add"), icon=":material/add:") and text.strip() and len(notes) < 20:
                notes.append({"date": str(when), "text": text.strip()})
                st.rerun()


def notes_series(state) -> pd.Series:
    notes = state.get("notes") or []
    return pd.Series({pd.Timestamp(n["date"]): n["text"] for n in notes}, dtype=object).sort_index()


# ------------------------------------------------------------------ customers

def customers_block(df: pd.DataFrame, cfg, labels) -> None:
    cg = customer_groups(df, cfg.date_col, cfg.entity_col, cfg.metric_col if cfg.agg == "sum" else None,
                         cfg.order_col)
    if cg is None:
        return
    s = cg.summary
    with st.container(border=True):
        ui.section_header(t("cust_title"), t("cust_sub", gap=cg.gap_days))
        with st.container(key="kpi_grid_cust"):
            for seg in ("new", "active", "at_risk", "lost"):
                st.metric(t(f"cust_{seg}"), f"{int(s.loc[seg, 'customers']):,}", border=True,
                          help=t(f"cust_{seg}_help", gap=cg.gap_days, gap2=2 * cg.gap_days, gap4=4 * cg.gap_days))
        left, right = st.columns(2)
        with left:
            value = s["value"].rename(index=lambda k: t(f"cust_{k}"))
            st.markdown(f"**{t('cust_value_by', metric=labels.metric.lower() if cfg.metric_col else t('records'))}**")
            ui.chart(charts.simple_bars(value, labels.metric if cfg.metric_col else t("records")), key="cust_value")
        with right:
            st.markdown(f"**{t('cust_per_customer', metric=labels.metric if cfg.metric_col else t('records'))}**")
            trend = cg.value_trend
            if len(trend) > 1:
                ui.chart(charts.trend(trend, t("cust_per_customer_short"), height=260), key="cust_trend")
        quiet = cg.table[cg.table["segment"] == "at_risk"].sort_values("value", ascending=False)
        if len(quiet):
            out = quiet[["first", "last", "purchases", "value", "days_since"]].rename_axis(label_for(cfg.entity_col))
            with st.expander(t("cust_quiet_list", n=len(quiet)), icon=":material/person_alert:"):
                st.dataframe(out.head(200), width="stretch",
                             column_config={"value": st.column_config.NumberColumn(format="compact")})
                st.download_button(t("cust_download"), safe_csv_bytes(out, index=True), "customers_gone_quiet.csv",
                                   "text/csv", icon=":material/download:", on_click="ignore", type="tertiary")


# ------------------------------------------------------------------ discounts

def discount_block(df: pd.DataFrame, cfg, labels, numeric_cols: list) -> None:
    col = find_discount_column(numeric_cols, exclude=(cfg.metric_col,))
    if not (col and cfg.metric_col):
        return
    eff = discount_effect(df, col, cfg.metric_col, cfg.quantity_col, cfg.category_col, cfg.order_col)
    if not eff:
        return
    s = eff["summary"]
    with st.container(border=True):
        per_order = eff.get("unit") == "order"
        ui.section_header(t("disc_title"), t("disc_sub_orders" if per_order else "disc_sub", col=label_for(col)))
        w, wo = s.loc["with"], s.loc["without"]
        with st.container(key="kpi_grid_disc"):
            st.metric(t("disc_share_orders" if per_order else "disc_share"), f"{w['share']:.0f}%", border=True)
            st.metric(t("disc_value_per_order" if per_order else "disc_value_per_sale"), fmt_num(w["value_per_row"]),
                      delta=f"{(w['value_per_row'] / wo['value_per_row'] - 1) * 100:+.1f}%" if wo["value_per_row"] else None,
                      help=t("disc_vs_full"), border=True)
            if w["qty_per_row"] == w["qty_per_row"]:
                st.metric(t("disc_units_per_order" if per_order else "disc_units_per_sale"), f"{w['qty_per_row']:.2f}",
                          delta=f"{(w['qty_per_row'] / wo['qty_per_row'] - 1) * 100:+.1f}%" if wo["qty_per_row"] else None,
                          help=t("disc_vs_full"), border=True)
            st.metric(t("disc_avg"), f"{w['avg_discount'] * 100:.0f}%" if w["avg_discount"] <= 1
                      else fmt_num(w["avg_discount"]), border=True)
        st.caption(t("disc_caveat"))
        if eff["by_group"] is not None and len(eff["by_group"]):
            st.markdown(f"**{t('disc_by_group', category=labels.category.lower())}**")
            ui.chart(charts.simple_bars(eff["by_group"].head(15), "%"), key="disc_groups")


# ------------------------------------------------------------------ seasonality

def seasonality_block(df: pd.DataFrame, cfg, labels) -> None:
    season = seasonality(df, cfg.date_col, cfg.metric_col, cfg.agg)
    if not season:
        return
    with st.container(border=True):
        ui.section_header(t("season_title"), t("season_sub"))
        cols = st.columns(len(season))
        for c, (kind, idx) in zip(cols, season.items()):
            with c:
                st.markdown(f"**{t('season_' + kind)}**")
                ui.chart(charts.index_bars(idx), key=f"season_{kind}")
        st.caption(t("season_note"))


HOLIDAY_COUNTRIES = {"XK": "Kosovo", "AL": "Albania", "MK": "North Macedonia", "RS": "Serbia",
                     "ME": "Montenegro", "DE": "Germany", "AT": "Austria", "CH": "Switzerland", "IT": "Italy",
                     "FR": "France", "GB": "United Kingdom", "US": "United States", "TR": "Türkiye"}


# ------------------------------------------------------------------ profit

def profit_block(df: pd.DataFrame, cfg, labels, numeric_cols: list) -> None:
    if not (cfg.metric_col and cfg.agg == "sum"):
        return
    found = find_cost_column(numeric_cols, cfg.metric_col)
    if not found:
        return
    col, per_unit = found
    tab = profit_table(df, cfg.metric_col, col, per_unit, cfg.quantity_col, cfg.category_col)
    if tab is None or tab.empty:
        return
    total_rev, total_profit = tab["revenue"].sum(), tab["profit"].sum()
    with st.container(border=True):
        ui.section_header(t("profit_title", category=labels.category.lower()),
                          t("profit_sub_unit" if per_unit else "profit_sub", col=label_for(col),
                            qty=label_for(cfg.quantity_col) or ""))
        with st.container(key="kpi_grid_profit"):
            st.metric(t("profit_total"), fmt_num(total_profit), border=True)
            st.metric(t("profit_margin"), f"{total_profit / total_rev * 100:.1f}%" if total_rev else "—", border=True)
            best = tab["margin_pct"].idxmax()
            worst = tab["margin_pct"].idxmin()
            st.metric(t("profit_best"), str(best), f"{tab.loc[best, 'margin_pct']:.0f}%", delta_arrow="off", border=True)
            st.metric(t("profit_worst"), str(worst), f"{tab.loc[worst, 'margin_pct']:.0f}%", delta_arrow="off",
                      delta_color="inverse" if tab.loc[worst, "margin_pct"] >= 0 else "normal", border=True)
        left, right = st.columns(2)
        with left:
            st.markdown(f"**{t('profit_by')}**")
            ui.chart(charts.simple_bars(tab["profit"].head(15), t("profit_total")), key="profit_bars")
        with right:
            st.markdown(f"**{t('profit_share_vs')}**")
            frame = tab[["revenue_share", "profit_share"]].head(15).rename(
                columns={"revenue_share": t("profit_rev_share"), "profit_share": t("profit_profit_share")})
            st.dataframe(frame, width="stretch",
                         column_config={c: st.column_config.NumberColumn(format="%.1f%%") for c in frame.columns})
