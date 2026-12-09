"""End-to-end smoke test: landing -> sample -> confirm -> dashboard, no exceptions."""

from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

from core import profiles


@pytest.fixture(autouse=True)
def isolated_profiles(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "PROFILE_DIR", tmp_path)


def _app():
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=60)
    at.secrets["GROQ_API_KEY"] = ""
    return at


def test_landing_shows_samples():
    at = _app().run()
    assert not at.exception
    keys = {b.key for b in at.button}
    assert {"sample_fmcg", "sample_hr"} <= keys


@pytest.mark.parametrize("sample", ["fmcg", "hr", "ecommerce", "marketing", "finance", "inventory", "saas", "restaurant"])
def test_sample_to_dashboard(sample):
    at = _app().run()
    at.button(key=f"sample_{sample}").click().run()
    assert not at.exception
    build = [b for b in at.button if b.label == "Build dashboard"]
    assert build, "confirm step should be shown"
    build[0].click().run()
    assert not at.exception, at.exception
    assert len(at.metric) >= 3                       # KPI cards rendered


def test_saved_profile_skips_confirm_step():
    at = _app().run()
    at.button(key="sample_fmcg").click().run()
    next(b for b in at.button if b.label == "Build dashboard").click().run()      # remembers by default
    assert len(at.metric) >= 3
    fresh = _app().run()                                                          # new session, same layout
    fresh.button(key="sample_fmcg").click().run()
    assert not fresh.exception
    assert not [b for b in fresh.button if b.label == "Build dashboard"]
    assert len(fresh.metric) >= 3


def test_shared_report_page(monkeypatch):
    from core import share
    from tests.test_share import _snap
    monkeypatch.setattr(share, "load_snapshot", lambda gid, token, owner: share.validate_snapshot(_snap()))
    at = _app()
    at.query_params["report"] = "b" * 32
    at.run()
    assert not at.exception
    assert any(m.label == "Revenue" for m in at.metric)


def test_shared_report_missing(monkeypatch):
    from core import share

    def missing(*a):
        raise share.ShareError("not_found")

    monkeypatch.setattr(share, "load_snapshot", missing)
    at = _app()
    at.query_params["report"] = "c" * 32
    at.run()
    assert not at.exception and at.error


@pytest.mark.parametrize("part", ["kpis", "trend", "top"])
def test_embedded_report_part(monkeypatch, part):
    from core import share
    from tests.test_share import _snap
    monkeypatch.setattr(share, "load_snapshot", lambda gid, token, owner: share.validate_snapshot(_snap()))
    at = _app()
    at.query_params["report"] = "b" * 32
    at.query_params["only"] = part
    at.run()
    assert not at.exception
    assert not at.sidebar.children or all(not c for c in at.sidebar.children.values())
    html = " ".join(h.proto.body for h in at.get("html"))
    assert "Made with TesseraAnalysis" in html
    assert (len(at.metric) > 0) == (part == "kpis")


def test_sample_link_opens_demo():
    at = _app()
    at.query_params["sample"] = "ecommerce"
    at.run()
    assert not at.exception
    assert any(b.label == "Build dashboard" for b in at.button)        # straight to the confirm step


def test_business_blocks_render():
    at = _app().run()
    at.button(key="sample_ecommerce").click().run()
    next(b for b in at.button if b.label == "Build dashboard").click().run()
    at.session_state["goal_amount"] = 50000.0
    at.session_state["notes"] = [{"date": "2026-06-01", "text": "Summer campaign"}]
    at.session_state["hol_country"] = "XK"
    at.run()
    assert not at.exception, at.exception
    html = " ".join(h.proto.body for h in at.get("html"))
    assert "Goal for" in html
    tabs = {t.label.split(": ", 1)[-1]: t.label for t in at.tabs}
    expected = {"Customers": "Gone quiet", "Trends & forecast": "Seasonal pattern", "Product": "Best margin",
                "What if": "Orders with a discount"}
    for tab, text in expected.items():
        at.session_state["main_tabs_en"] = tabs[tab]
        at.run()
        assert not at.exception, (tab, at.exception)
        page = " ".join([h.proto.body for h in at.get("html")] + [m.label for m in at.metric])
        assert text in page, tab


def test_forecast_mentions_coming_holidays():
    at = _app().run()
    at.button(key="sample_ecommerce").click().run()
    next(b for b in at.button if b.label == "Build dashboard").click().run()
    at.session_state["granularity"] = "month"
    at.session_state["hol_country"] = "XK"
    at.run()
    at.session_state["main_tabs_en"] = next(t.label for t in at.tabs if t.label.endswith("Trends & forecast"))
    at.run()
    assert not at.exception, at.exception
    notes = [i.value for i in at.info if "Public holidays in the forecast period" in i.value]
    assert notes and "Christmas" in notes[0], [i.value for i in at.info]
