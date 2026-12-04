"""End-to-end smoke test: landing -> sample -> confirm -> dashboard, no exceptions."""

import pytest
from streamlit.testing.v1 import AppTest

from core import profiles


@pytest.fixture(autouse=True)
def isolated_profiles(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "PROFILE_DIR", tmp_path)


def _app():
    at = AppTest.from_file("app.py", default_timeout=60)
    at.secrets["APP_PASSWORD"] = ""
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
