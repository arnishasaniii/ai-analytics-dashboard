"""
Reusable UI pieces. Anything that comes from the uploaded file is HTML-escaped
before it is placed in custom markup.
"""

from __future__ import annotations

import html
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
    left = (f'<div class="ax-brand"><div class="ax-mark">{html.escape(theme.APP_NAME[0])}</div>'
            f'<div><div class="ax-name">{html.escape(theme.APP_NAME)}</div>'
            f'<div class="ax-tag">{html.escape(t("tagline"))}</div></div></div>')
    cols = st.columns([3, 2], vertical_alignment="center")
    cols[0].html(left)
    with cols[1], st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
        if right_caption:
            st.caption(right_caption, text_alignment="right")
        if "lang" not in st.session_state:
            st.session_state["lang"] = "en"
        st.segmented_control(t("language"), list(LANGUAGES), format_func=LANGUAGES.get, key="lang",
                             label_visibility="collapsed", required=True)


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


def kpi_card(kpi, labels=None, agg: str = "sum") -> None:
    flat = kpi.delta_pct is not None and abs(kpi.delta_pct) < 0.05
    st.metric(
        kpi_label(kpi, labels, agg) if labels is not None else kpi.label, kpi.display,
        help=t("vs_previous", period=t(f"gran_{kpi.granularity}")) if kpi.delta_pct is not None else None,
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


def chart(fig, key: str | None = None) -> None:
    st.plotly_chart(fig, width="stretch", config=theme.CHART_CONFIG, key=key)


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
