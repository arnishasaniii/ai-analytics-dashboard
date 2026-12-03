import re
import string

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from core import profiles
from ui import i18n


def _fields(text: str) -> set:
    return {f for _, f, _, _ in string.Formatter().parse(text) if f}


def test_every_english_string_has_albanian_with_same_placeholders():
    en, sq = i18n.STRINGS["en"], i18n.STRINGS["sq"]
    assert set(en) == set(sq), set(en) ^ set(sq)
    for key in en:
        assert _fields(en[key]) == _fields(sq[key]), key


def test_insight_templates_match():
    en, sq = i18n.INSIGHTS["en"], i18n.INSIGHTS["sq"]
    assert set(en) == set(sq)
    for key in en:
        assert _fields(en[key]) == _fields(sq[key]), key


def test_period_labels_localised():
    ts = pd.Timestamp("2026-02-02")
    assert i18n.period_label(ts, "month", "en") == "Feb 2026"
    assert i18n.period_label(ts, "month", "sq") == "Shk 2026"
    assert i18n.period_label(ts, "week", "sq") == "java e 02 Shk 2026"
    assert i18n.period_label(ts, "quarter", "sq") == "T1 2026"


@pytest.fixture(autouse=True)
def isolated_profiles(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "PROFILE_DIR", tmp_path)


def test_dashboard_in_albanian():
    at = AppTest.from_file("app.py", default_timeout=60)
    at.secrets["APP_PASSWORD"] = ""
    at.secrets["GROQ_API_KEY"] = ""
    at.run()
    at.button(key="sample_fmcg").click().run()
    at.button(key="build_dashboard").click().run()
    at.session_state["lang"] = "sq"
    at.run()
    assert not at.exception
    text = " ".join([m.value for m in at.markdown] + [c.value for c in at.caption]
                    + [h.proto.body for h in at.get("html")])
    assert "Gjetjet" in text                                    # section header
    assert re.search(r"prin me|u rrit|ra me|Rrezik|Mundësi", text)   # an Albanian insight / tag
    assert any(m.label.endswith("gjithsej") or m.label == "Regjistrime" for m in at.metric)
