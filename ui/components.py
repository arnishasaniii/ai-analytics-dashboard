"""
Reusable UI pieces. Anything that comes from the uploaded file is HTML-escaped
before it is placed in custom markup.
"""

from __future__ import annotations

import html
import numbers
import re

import pandas as pd
import streamlit as st

from ui import theme
from ui.i18n import LANGUAGES, insight_text, kpi_label, t

_BOLD = re.compile(r"\*\*(.+?)\*\*")


def _rich(text: str) -> str:
    """Escape text, then turn **bold** into <strong>."""
    return _BOLD.sub(r"<strong>\1</strong>", html.escape(str(text)))


def brand_header(right_caption: str | None = None) -> None:
    """Product mark on the left; language toggle (and optional context line) on the right."""
    left = (f'<div class="ax-brand"><div class="ax-mark"><i><b></b><b></b><b></b><b></b></i></div>'
            f'<div><div class="ax-name">{html.escape(theme.APP_NAME)}</div>'
            f'<div class="ax-tag">{html.escape(t("tagline"))}</div></div></div>')
    cols = st.columns([3, 2], vertical_alignment="center")
    cols[0].html(left)
    with cols[1], st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
        if right_caption:
            st.caption(right_caption, text_alignment="right")
        if len(LANGUAGES) < 2:
            st.session_state["lang"] = "en"
            return
        if "lang" not in st.session_state:
            # the language lives in the URL (?lang=sq), so it survives reloads and shared links
            wanted = st.query_params.get("lang", "en")
            st.session_state["lang"] = wanted if wanted in LANGUAGES else "en"
        st.segmented_control(t("language"), list(LANGUAGES), format_func=LANGUAGES.get, key="lang",
                             label_visibility="collapsed", required=True, on_change=_sync_lang)


def _sync_lang() -> None:
    if st.session_state.get("lang") == "en":
        st.query_params.pop("lang", None)
    else:
        st.query_params["lang"] = st.session_state["lang"]


def step_indicator(current: int) -> None:
    """current: 1 = upload, 2 = confirm columns, 3 = dashboard."""
    labels = [t("step_upload"), t("step_confirm"), t("step_dashboard")]
    parts = []
    for i, label in enumerate(labels, 1):
        state = "done" if i < current else "active" if i == current else ""
        mark = "✓" if i < current else str(i)
        parts.append(f'<div class="ax-step {state}"><span class="n">{mark}</span>{html.escape(label)}</div>')
    st.html(f'<div class="ax-steps">{"".join(parts)}</div>')


def section_header(title: str, subtitle: str | None = None) -> None:
    sub = f"<p>{html.escape(subtitle)}</p>" if subtitle else ""
    st.html(f'<div class="ax-section"><h3>{html.escape(title)}</h3>{sub}</div>')


def empty_state(title: str, body: str, icon: str = "upload_file") -> None:
    st.html(f'<div class="ax-empty"><span class="material-symbols-rounded">{html.escape(icon)}</span>'
            f'<h2>{html.escape(title)}</h2><p>{html.escape(body)}</p></div>')


KPI_HELP = {"orders": "kpi_orders_help", "aov": "kpi_aov_help", "returning": "kpi_returning_help"}


def kpi_card(kpi, labels=None, agg: str = "sum") -> None:
    flat = kpi.delta_pct is not None and abs(kpi.delta_pct) < 0.05
    compare = ((t("vs_same_weekday") if kpi.granularity == "day" else t("vs_previous", period=t(f"gran_{kpi.granularity}")))
               if kpi.delta_pct is not None else None)
    help_text = " ".join(x for x in (t(KPI_HELP[kpi.key]) if kpi.key in KPI_HELP else None, compare) if x) or None
    st.metric(
        kpi_label(kpi, labels, agg) if labels is not None else kpi.label, kpi.display,
        help=help_text,
        delta=f"{kpi.delta_pct:+.1f}%" if kpi.delta_pct is not None else None,
        delta_color="off" if flat else ("normal" if kpi.higher_is_better else "inverse"),
        delta_arrow="off" if flat else "auto",
        border=True,
        chart_data=kpi.spark if len(kpi.spark) >= 3 else None,
        chart_type="area",
    )


def kpi_row(kpis: list, labels=None, agg: str = "sum") -> None:
    """Responsive grid (see .st-key-kpi_grid in theme.CSS): 4 across on desktop, 2 on tablet and phone."""
    with st.container(key="kpi_grid"):
        for kpi in kpis:
            kpi_card(kpi, labels, agg)


def insight_card(item, key: str, labels=None, granularity: str = "week") -> None:
    tag = {"opportunity": t("tag_opportunity"), "risk": t("tag_risk"), "info": t("tag_info")}[item.kind]
    text = insight_text(item, labels, granularity) if labels is not None else item.text
    with st.container(border=True, key=f"insight_{key}"):
        st.html(
            f'<div class="ax-insight-head"><span class="ax-tag-pill ax-tag-{item.kind}">{html.escape(tag)}</span></div>'
            f'<div class="ax-headline">{html.escape(item.headline)}</div>'
            f'<div class="ax-insight-text">{_rich(text)}</div>'
        )
        if item.data is not None and len(item.data):
            with st.expander(t("show_data")):
                st.dataframe(item.data, width="stretch")


def insight_grid(items: list, labels=None, granularity: str = "week") -> None:
    """Risks first, then opportunities, then info; responsive grid via .st-key-insight_grid."""
    order = {"risk": 0, "opportunity": 1, "info": 2}
    items = sorted(items, key=lambda i: order.get(i.kind, 3))
    with st.container(key="insight_grid"):
        for j, item in enumerate(items):
            insight_card(item, f"{j}_{item.key}", labels, granularity)


def _seq(values) -> list:
    return [] if values is None else list(values)


def chart_description(fig) -> str:
    """A short text version of a chart for screen readers: type, series, range and latest value."""
    from core.insights import fmt_num
    parts = []
    for tr in fig.data[:6]:
        kind = {"scatter": "line", "bar": "bar", "heatmap": "heatmap", "pie": "pie"}.get(tr.type, tr.type)
        name = getattr(tr, "name", None) or ""
        if tr.type == "heatmap" or tr.type == "pie":
            parts.append(f"{kind} chart {name}".strip())
            continue
        xs, ys = _seq(tr.x), _seq(tr.y)
        if tr.type == "bar" and getattr(tr, "orientation", None) == "h":
            xs, ys = ys, xs
        ys = [float(v) for v in ys if isinstance(v, numbers.Number) and v == v]
        if not ys:
            continue
        text = f"{kind} chart{' of ' + name if name else ''}: {len(ys)} values from {fmt_num(min(ys))} to {fmt_num(max(ys))}"
        if xs and tr.type == "scatter":
            text += f", latest {fmt_num(ys[-1])} at {str(xs[-1])[:10]}"
        elif xs and tr.type == "bar":
            top = max(range(len(ys)), key=lambda i: ys[i])
            if top < len(xs):
                text += f", highest {xs[top]}"
        parts.append(text)
    title = fig.layout.title.text if fig.layout.title and fig.layout.title.text else ""
    return (f"{title}. " if title else "") + ("; ".join(parts) if parts else "Chart")


def chart(fig, key: str | None = None, on_select=None) -> None:
    """on_select: a callback run when a bar / slice is clicked (needs a key); see app.filter_by_click."""
    try:
        st.html(f'<p class="ax-sr">{html.escape(chart_description(fig))}</p>')
    except Exception:
        pass                           # a description must never break the chart
    if fig.layout.paper_bgcolor is None:
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    if on_select is not None and key:
        st.plotly_chart(fig, width="stretch", config=theme.CHART_CONFIG, key=key, theme=None,
                        on_select=on_select, selection_mode="points")
        return
    st.plotly_chart(fig, width="stretch", config=theme.CHART_CONFIG, key=key, theme=None)  # our template, not Streamlit's


def card(title: str | None = None, subtitle: str | None = None):
    """Context manager: a bordered card with an optional header."""
    box = st.container(border=True)
    if title:
        with box:
            section_header(title, subtitle)
    return box


def answer_card(text_markdown: str) -> None:
    with st.container(border=True):
        st.markdown(text_markdown)


def show_table(data, **kwargs) -> None:
    """Dataframe with readable dates and thousands separators."""
    if isinstance(data, pd.Series):
        data = data.to_frame()
    config = {}
    for col in data.columns:
        if pd.api.types.is_datetime64_any_dtype(data[col]):
            config[col] = st.column_config.DateColumn(format="D MMM YYYY")
        elif pd.api.types.is_float_dtype(data[col]):
            config[col] = st.column_config.NumberColumn(format="localized")
    st.dataframe(data, width="stretch", column_config=config, **kwargs)


# ---------------------------------------------------------------- landing / public pages

def hero() -> None:
    st.html(f'<div class="ax-hero"><span class="ax-free">{html.escape(t("hero_badge"))}</span>'
            f'<h1>{html.escape(t("hero_title"))}</h1><p>{html.escape(t("hero_sub"))}</p></div>')


FEATURES = [("cleaning_services", "feat_clean"), ("lightbulb", "feat_find"),
            ("forum", "feat_ask"), ("ios_share", "feat_export")]


def feature_grid() -> None:
    with st.container(key="feature_grid"):
        for icon, key in FEATURES:
            with st.container(border=True):
                st.markdown(f":material/{icon}:")      # Streamlit's own icon font (not available inside st.html)
                st.html(f'<div class="ax-feature"><h4>{html.escape(t(key + "_t"))}</h4>'
                        f'<p>{html.escape(t(key + "_d"))}</p></div>')


def how_it_works() -> None:
    steps = "".join(f'<div class="ax-step"><span class="n">{i}</span>{html.escape(t(f"how_{i}"))}</div>'
                    for i in (1, 2, 3))
    st.html(f'<div class="ax-steps">{steps}</div>')


def brief_card(sentences: list, share: dict | None = None) -> None:
    """share: {title, span, kpis, findings, link} for the "Copy for Slack / email" text."""
    if not sentences:
        return
    from core.summary_text import FORMATS, summary_text
    with st.container(border=True):
        section_header(t("brief_title"))
        st.html(f'<div class="ax-brief">{" ".join(_rich(s) for s in sentences)}</div>')
        with st.popover(t("copy_summary"), icon=":material/content_copy:"):
            fmt = st.segmented_control(t("copy_format"), FORMATS, format_func=lambda f: t(f"copy_fmt_{f}"),
                                       default="slack", key="copy_fmt", required=True)
            st.caption(t("copy_hint"))
            share = share or {}
            text = summary_text(fmt, share.get("title", t("brief_title")), share.get("span"), share.get("kpis", []),
                                sentences, share.get("findings", []), share.get("link"))
            st.code(text, language=None, wrap_lines=True)


def tour_card() -> None:
    """First-run tips in one slim row, dismissible for this session."""
    if st.session_state.get("tour_done"):
        return
    with st.container(border=True):
        cols = st.columns([5, 1], vertical_alignment="center")
        tips = "".join(f"<span><b>{i}.</b> {html.escape(t(f'tour_{i}'))}</span>" for i in (1, 2, 3, 4))
        cols[0].html(f'<div class="ax-tour"><span><b>{html.escape(t("tour_title"))}</b></span>{tips}</div>')
        if cols[1].button(t("tour_dismiss"), key="tour_dismiss", icon=":material/check:", width="stretch"):
            st.session_state["tour_done"] = True
            st.rerun()


@st.dialog(" ", width="large")
def _legal_dialog(kind: str) -> None:
    st.subheader(t(kind))
    st.markdown(t(f"{kind}_text"))
    if kind == "privacy":
        st.markdown(t("privacy_extra"))


@st.dialog(" ", width="large")
def _about_dialog() -> None:
    st.subheader(theme.APP_NAME)
    st.markdown(t("about_text"))


def footer(feedback_url: str | None, source_url: str | None, guide_url: str | None = None) -> None:
    st.html(f'<div class="ax-footer">{html.escape(theme.APP_NAME)} · {html.escape(t("footer_note"))}</div>')
    with st.container(horizontal=True, key="footer_links"):
        if st.button(t("privacy"), type="tertiary", key="ft_privacy", icon=":material/shield:"):
            _legal_dialog("privacy")
        if st.button(t("terms"), type="tertiary", key="ft_terms", icon=":material/gavel:"):
            _legal_dialog("terms")
        if st.button(t("about"), type="tertiary", key="ft_about", icon=":material/info:"):
            _about_dialog()
        if st.button(t("kb_title"), type="tertiary", key="ft_keys", icon=":material/keyboard:"):
            from ui.commands import shortcuts_dialog
            shortcuts_dialog()
        if guide_url:
            st.link_button(t("guide"), guide_url, type="tertiary", icon=":material/menu_book:")
        if feedback_url:
            st.link_button(t("feedback"), feedback_url, type="tertiary", icon=":material/chat_bubble:")
        if source_url:
            st.link_button(t("source"), source_url, type="tertiary", icon=":material/code:")
