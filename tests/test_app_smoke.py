"""End-to-end smoke test: landing -> sample -> confirm -> dashboard, no exceptions."""

import pytest
from streamlit.testing.v1 import AppTest


def _app():
    at = AppTest.from_file("app.py", default_timeout=60)
    at.secrets["APP_PASSWORD"] = ""
    at.secrets["GROQ_API_KEY"] = ""
    return at


def test_landing_shows_samples():
    at = _app().run()
    assert not at.exception
    labels = [b.label for b in at.button]
    assert any("FMCG" in label or "fmcg" in label for label in labels)


@pytest.mark.parametrize("sample", ["fmcg", "hr"])
def test_sample_to_dashboard(sample):
    at = _app().run()
    at.button(key=f"sample_{sample}").click().run()
    assert not at.exception
    build = [b for b in at.button if b.label == "Build dashboard"]
    assert build, "confirm step should be shown"
    build[0].click().run()
    assert not at.exception, at.exception
    assert len(at.metric) >= 3                       # KPI cards rendered
