from pathlib import Path
import base64
import json
import zlib

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import alerts, profiles
from core.digest import DigestError, build_email, load_source, prepare
from core.metrics import PeriodComparison
from core.saved import ViewError, clean_view, decode_view, encode_view


def _view(**over):
    v = {"v": 1, "src": {"kind": "sample", "sample": "ecommerce", "name": "", "sig": "ab12cd34ef567890"},
         "fmcg": False,
         "cfg": {"date_col": "order_date", "metric_col": "revenue", "category_col": "product",
                 "segment_col": "country", "secondary_col": None, "agg": "sum", "entity_col": "customer_id",
                 "quantity_col": "quantity", "order_col": "order_id"},
         "ops": [], "gran": "month", "dates": ["2025-03-01", "2026-06-30"], "to_latest": True,
         "cat": None, "seg": ["Kosovo", "Albania"], "top_cat": "5", "top_seg": "all", "target": 0,
         "alerts": [{"kind": "drop_pct", "value": 0.1}], "lang": "en"}
    v.update(over)
    return v


def _cmp(cur, prev):
    pct = (cur - prev) / prev * 100
    return PeriodComparison(pd.Timestamp("2026-02-01"), pd.Timestamp("2026-01-01"), cur, prev, pct, None)


def test_alert_rules():
    rules = alerts.clean_rules([{"kind": "drop_pct", "value": 10}, {"kind": "above", "value": "50"},
                                {"kind": "evil", "value": 1}, {"kind": "below", "value": -3}, "junk",
                                {"kind": "drop_pct", "value": 10}])
    assert rules == [{"kind": "drop_pct", "value": 10.0}, {"kind": "above", "value": 50.0}]
    hits = alerts.check(rules, _cmp(80, 100))
    assert [r["kind"] for r, _ in hits] == ["drop_pct", "above"]
    assert hits[0][1] == pytest.approx(-20)
    assert alerts.check(rules, _cmp(98, 100)) == [(rules[1], 98)]
    assert alerts.check(rules, None) == []


def test_view_round_trip():
    token = encode_view(_view())
    assert len(token) < 1000 and "=" not in token
    back = decode_view(token)
    assert back["cfg"]["metric_col"] == "revenue" and back["seg"] == ["Kosovo", "Albania"]
    assert decode_view(f"https://example.app/?view={token}&lang=sq") == back       # a pasted link works too


@pytest.mark.parametrize("bad", ["", "not a token!", "eJy" + "A" * 50, "x" * 9000])
def test_view_rejects_garbage(bad):
    with pytest.raises(ViewError):
        decode_view(bad)


def test_view_sanitises_tampered_fields():
    raw = _view(src={"kind": "gsheet", "url": "https://evil.example.com/x", "name": "x"})
    with pytest.raises(ViewError):
        clean_view(raw)
    tampered = clean_view(_view(gran="hourly", top_cat="999", lang="xx", target="nan?",
                                ops=[{"op": "join", "file": "abc"}, {"op": "drop", "col": "x", "evil": 1}],
                                alerts=[{"kind": "rm -rf", "value": 1}]))
    assert tampered["gran"] is None and tampered["top_cat"] == "all" and tampered["lang"] == "en"
    assert tampered["ops"] == [{"op": "drop", "col": "x"}] and tampered["alerts"] == [] and tampered["target"] == 0
    token = base64.urlsafe_b64encode(zlib.compress(json.dumps({"v": 2}).encode())).decode().rstrip("=")
    with pytest.raises(ViewError):
        decode_view(token)


def test_digest_for_sample_view():
    st.session_state["lang"] = "en"
    view = clean_view(_view())
    data, name = load_source(view)
    p = prepare(view, data, name)
    assert set(p.data["country"]) == {"Kosovo", "Albania"}
    assert p.data["order_date"].max() > pd.Timestamp("2026-06-30") + pd.Timedelta(days=60)   # "to latest" extends the end
    assert p.filters.categories and len(p.filters.categories) == 5            # top 5 products
    mail = build_email(view, p, "E-commerce orders (sample)", "https://app/?view=x")
    assert "weekly summary" in mail["subject"]
    assert "<script" not in mail["html"] and "https://app/?view=x" in mail["html"]
    assert "Total revenue" in mail["text"]


def test_digest_refuses_uploaded_files():
    with pytest.raises(DigestError):
        load_source(clean_view(_view(src={"kind": "file", "name": "x.csv"})))


def test_digest_reports_changed_columns():
    view = clean_view(_view(cfg={**_view()["cfg"], "metric_col": "no_such_column"}))
    data, name = load_source(view)
    with pytest.raises(DigestError):
        prepare(view, data, name)


# ---- in the app

@pytest.fixture
def isolated_profiles(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "PROFILE_DIR", tmp_path)


def _app():
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=60)
    at.secrets["GROQ_API_KEY"] = ""
    return at


def test_app_opens_saved_view(isolated_profiles):
    at = _app()
    at.query_params["view"] = encode_view(_view(alerts=[{"kind": "above", "value": 0}]))
    at.run()
    assert not at.exception, at.exception
    assert not [b for b in at.button if b.label == "Build dashboard"]       # mapping came from the link
    assert at.session_state["flt_seg"] == ["Kosovo", "Albania"]
    assert at.session_state["granularity"] == "month"
    assert any("above your limit" in w.value for w in at.warning)            # the alert fired
    assert len(at.metric) >= 3


def test_app_bad_view_link_shows_error(isolated_profiles):
    at = _app()
    at.query_params["view"] = "garbage"
    at.run()
    assert not at.exception and at.error


def test_app_file_view_asks_for_file(isolated_profiles):
    at = _app()
    at.query_params["view"] = encode_view(_view(src={"kind": "file", "name": "orders.csv", "sig": None}))
    at.run()
    assert not at.exception
    assert any("orders.csv" in m.value for m in at.markdown)
