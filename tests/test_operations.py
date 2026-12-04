import numpy as np
import pandas as pd
import pytest

from core.analysis import ColumnConfig, build_kpis
from core.operations import busy_hours, has_time_of_day, looks_like_stock, stock_cover
from core.saas import detect_subscription_columns, recent_churn, subscription_stats


def _subs():
    return pd.DataFrame({
        "start_date": pd.to_datetime(["2026-01-05", "2026-01-20", "2026-02-10", "2026-03-01", "2026-03-15"]),
        "cancel_date": pd.to_datetime([None, "2026-03-10", None, None, None]),
        "mrr": [100.0, 50.0, 30.0, 20.0, 10.0]})


def test_detect_subscription_columns():
    assert detect_subscription_columns(["start_date", "cancel_date"], ["mrr"]) == \
        {"start": "start_date", "end": "cancel_date", "amount": "mrr"}
    assert detect_subscription_columns(["order_date"], ["revenue"]) is None


def test_mrr_and_churn():
    s = subscription_stats(_subs(), "start_date", "cancel_date", "mrr")
    t = s.table
    assert list(t["mrr"]) == [150.0, 180.0, 160.0]         # Jan, Feb, Mar (50 cancelled in March)
    assert t.loc["2026-03-01", "churned_mrr"] == 50 and t.loc["2026-03-01", "new_mrr"] == 30
    assert t.loc["2026-03-01", "churn_pct"] == pytest.approx(100 / 3)
    assert s.partial_last                                   # data ends 15 Mar
    assert recent_churn(s) == pytest.approx(0)              # March is incomplete, so not counted


def test_stock_cover():
    weeks = pd.date_range("2026-01-05", periods=8, freq="W-MON")
    df = pd.DataFrame({"week": list(weeks) * 2, "item": ["a"] * 8 + ["b"] * 8,
                       "sold": [10] * 8 + [0] * 8, "stock": [50] * 7 + [15] + [5] * 8})
    t = stock_cover(df, "week", "item", "sold", "stock")
    assert t.loc["a", "weeks_cover"] == pytest.approx(1.5) and t.loc["a", "status"] == "low"
    assert np.isinf(t.loc["b", "weeks_cover"]) and t.loc["b", "status"] == "high"
    assert looks_like_stock("stock_on_hand") and not looks_like_stock("revenue")


def test_latest_stock_kpi_is_not_a_sum():
    weeks = pd.date_range("2026-01-05", periods=6, freq="W-MON")
    df = pd.DataFrame({"week": weeks, "sold": [10.0] * 6, "stock_on_hand": [100.0, 90, 80, 70, 60, 50]})
    cfg = ColumnConfig(date_col="week", metric_col="sold", secondary_col="stock_on_hand")
    k = next(k for k in build_kpis(df, cfg, "week", None) if k.key == "secondary_latest")
    assert k.value == 50


def test_busy_hours():
    ts = pd.to_datetime(["2026-03-02 12:10", "2026-03-02 12:40", "2026-03-09 12:05", "2026-03-03 19:00"])
    df = pd.DataFrame({"date": ts, "sales": [10.0, 20.0, 30.0, 5.0]})
    assert has_time_of_day(df["date"]) and not has_time_of_day(pd.Series(pd.to_datetime(["2026-03-02"])))
    g = busy_hours(df, "date", "sales")
    assert g.loc[0, 12] == pytest.approx(30)                # two Mondays: (10 + 20 + 30) / 2
    assert list(g.columns) == list(range(12, 20))


# ---- cookie-free stats and the command bar

def test_goatcounter_payload_has_no_personal_data():
    from core.analytics import GoatCounter
    assert GoatCounter.from_secrets("", "x") is None and GoatCounter.from_secrets("bad code!", "x") is None
    g = GoatCounter.from_secrets("Tessera", "tok")
    assert g.url == "https://tessera.goatcounter.com/api/v0/count"
    body = g.payload("export_pdf", "abc123")
    assert body == {"no_sessions": False, "hits": [{"path": "export_pdf", "title": "export pdf", "event": True,
                                                   "session": "abc123"}]}
    assert g.payload("<script>", None) is None


def test_usage_tracker_forwards_events():
    from core.usage import UsageTracker
    seen = []
    u = UsageTracker(on_event=lambda n, v: seen.append((n, v)))
    u.event("visit", "v1")
    u.record_question("v1")
    assert seen == [("visit", "v1"), ("question", "v1")]
    UsageTracker(on_event=lambda n, v: 1 / 0).event("visit")      # a failing sender never breaks the app


def test_command_bar_switches_tab(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from core import profiles
    monkeypatch.setattr(profiles, "PROFILE_DIR", tmp_path)
    at = AppTest.from_file("app.py", default_timeout=60)
    at.secrets["APP_PASSWORD"] = ""
    at.secrets["GROQ_API_KEY"] = ""
    at.run()
    next(b for b in at.button if b.key == "sample_ecommerce").click().run()
    build = [b for b in at.button if b.label == "Build dashboard"]
    if build:
        build[0].click().run()
    assert not at.exception
    tabs = at.session_state["_cmd_tabs"]
    at.session_state["_cmd_goto_tab"] = tabs[2]
    at.session_state["_cmd_lang"] = "sq"                       # ignored: the app is English only
    at.run()
    assert not at.exception
    assert at.session_state[f"main_tabs_en"] == tabs[2]
    assert at.query_params.get("lang") in (None, [])
    from ui.commands import _actions
    assert not any(kind == "lang" for _, _, kind, _ in _actions())


def test_subscription_list_shows_mrr_now_not_a_sum():
    cfg = ColumnConfig(date_col="start_date", metric_col="mrr")
    kpis = build_kpis(_subs(), cfg, "month", None)
    k = kpis[0]
    assert k.key == "mrr_now" and k.value == 160.0                # not 210 (the sum of every subscription)
    assert k.delta_pct == pytest.approx((160 / 180 - 1) * 100) and k.granularity == "month"
    other = build_kpis(_subs(), ColumnConfig(date_col="cancel_date", metric_col="mrr"), "month", None)
    assert other[0].key == "metric"                               # only when the timeline is the start date
