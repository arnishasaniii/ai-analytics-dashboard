"""UI strings. English is the source; other languages fall back to it per key."""

from __future__ import annotations

import streamlit as st

LANGUAGES = {"en": "English"}

STRINGS = {
    "en": {
        "tagline": "Drop in a spreadsheet. Get the analyst's read.",
        "step_upload": "Upload",
        "step_confirm": "Confirm columns",
        "step_dashboard": "Dashboard",
        "vs_previous": "vs previous {period}",
        "gran_day": "day", "gran_week": "week", "gran_month": "month", "gran_quarter": "quarter",
        "tag_opportunity": "Opportunity", "tag_risk": "Risk", "tag_info": "Info",
        "show_data": "Show data",
    },
}


def lang() -> str:
    return st.session_state.get("lang", "en")


def t(key: str, **kwargs) -> str:
    text = STRINGS.get(lang(), {}).get(key) or STRINGS["en"].get(key, key)
    return text.format(**kwargs) if kwargs else text
