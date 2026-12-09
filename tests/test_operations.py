from pathlib import Path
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
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=60)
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


def test_daily_comparison_uses_same_weekday():
    from core.metrics import aggregate_periods, period_over_period
    days = pd.date_range("2026-03-01", periods=21, freq="D")
    df = pd.DataFrame({"d": days, "v": [100.0 if d.dayofweek < 5 else 10.0 for d in days]})
    c = period_over_period(aggregate_periods(df, "d", "v", "day"))
    assert c.previous_start == c.current_start - pd.Timedelta(days=7) and c.pct_change == 0


def test_health_check_finds_planted_problems():
    from core.health import check
    days = pd.date_range("2026-01-01", periods=120, freq="D")
    rows = [{"date": d, "invoice_id": f"INV{i}-{k}", "qty": -1 if (k == 0 and i % 10 == 0) else 2, "amount": 10.0}
            for i, d in enumerate(days) if not 40 <= i < 44 for k in range(30)]
    df = pd.DataFrame(rows)
    df.loc[5, "invoice_id"] = df.loc[6, "invoice_id"]
    keys = [i.key for i in check(df, ColumnConfig(date_col="date", metric_col="amount", quantity_col="qty"),
                                 ["invoice_id"])]
    assert keys[:2] == ["date_gaps", "duplicate_ids"] and "negatives" in keys
    full = pd.DataFrame({"date": days.repeat(30), "amount": 10.0})
    assert check(full, ColumnConfig(date_col="date", metric_col="amount"), []) == []


def test_domain_findings():
    from core.domain import busy_insights, stock_insights
    from core.operations import stock_cover
    weeks = pd.date_range("2026-01-05", periods=8, freq="W-MON")
    df = pd.DataFrame({"week": list(weeks) * 2, "item": ["a"] * 8 + ["b"] * 8,
                       "sold": [10] * 8 + [1] * 8, "stock": [50] * 7 + [15] + [100] * 8})
    found = stock_insights(stock_cover(df, "week", "item", "sold", "stock"), "Item")
    assert [i.key for i in found] == ["stock_low", "stock_high"] and "**a**" in found[0].text
    ts = pd.to_datetime(["2026-03-06 13:10", "2026-03-06 13:40", "2026-03-03 19:00"])
    b = busy_insights(pd.DataFrame({"t": ts, "v": [50.0, 50.0, 5.0]}), ColumnConfig(date_col="t", metric_col="v"), "Sales")
    assert b and "Friday 13:00" in b[0].text


def test_new_export_templates():
    from core.templates import match_template
    tpl, cfg = match_template(["date", "time", "item", "qty", "net_sales", "transaction_id", "location"])
    assert tpl.key == "square_items" and cfg["metric_col"] == "net_sales" and cfg["order_col"] == "transaction_id"
    tpl, cfg = match_template(["date", "transaction_type", "num", "customer", "product_service", "qty", "amount"])
    assert tpl.key == "quickbooks_sales" and cfg["category_col"] == "product_service"
    tpl, _ = match_template(["date", "order", "status", "customer", "product_s", "items_sold", "net_sales"])
    assert tpl.key == "woocommerce_orders"


def test_summary_text_formats():
    from core.summary_text import summary_text
    args = ("Shop: summary", "01 Jan – 31 Mar", [("Total revenue", "12.3K", 4.2), ("Records", "900", None)],
            ["Revenue rose **4.2%**."], ["**Coffee** leads."], "https://app/?view=x")
    slack = summary_text("slack", *args)
    assert slack.startswith("*Shop: summary*") and "• Total revenue: *12.3K* (▲ +4.2%)" in slack
    assert "*4.2%*" in slack and "**" not in slack and "<https://app/?view=x|Open the dashboard>" in slack
    email = summary_text("email", *args)
    assert "- Total revenue: 12.3K (+4.2%)" in email and "*" not in email and "Open the dashboard: https" in email


def test_fast_csv_reader_keeps_tricky_files_working():
    from core.loading import read_table
    text = ("Sales report Q1\nExported 2026-04-01\n\n"
            "date;product;note;revenue\n2026-01-01;Tea;\"cheap; good\";10,5\n2026-01-02;Coffee;;20\n")
    df = read_table(text.encode("cp1252"), "r.csv")
    assert list(df.columns) == ["date", "product", "note", "revenue"] and len(df) == 2
    assert df.loc[0, "note"] == "cheap; good"


def test_charts_have_text_descriptions():
    from ui import charts
    from ui.components import chart_description
    s = pd.Series([10, 12, 15, 13], index=pd.date_range("2026-01-05", periods=4, freq="W-MON"))
    assert chart_description(charts.trend(s, "Revenue")) == \
        "line chart of Revenue: 4 values from 10 to 15, latest 13 at 2026-01-26"
    bars = charts.category_bars(pd.Series({"Tea": 40, "Coffee": 90, "Juice": 10}), "Revenue", top_n=8)
    assert "highest Coffee" in chart_description(bars)


def test_health_messages_render():
    from streamlit.testing.v1 import AppTest

    def page():
        import streamlit as st
        from core.health import Issue
        from core.insights import Labels
        from ui import views_plus
        st.session_state["lang"] = "en"
        views_plus.health_list([
            Issue("date_gaps", "warn", {"n": 4, "unit": "days", "examples": "10 Feb 2026"}),
            Issue("thin_period", "warn", {"n": 1, "first": "02 Mar 2026", "rows": 3, "typical": 200}),
            Issue("negatives", "info", {"col": "qty", "n": 11}),
            Issue("duplicate_ids", "warn", {"col": "invoice_id", "n": 1, "examples": "INV1"}),
            Issue("future_dates", "info", {"n": 2, "last": "01 Jan 2030"}),
            Issue("zeros", "info", {"col": "amount", "pct": "40"})], Labels())

    at = AppTest.from_function(page).run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "4 days have no rows" in text and "Invoice id looks like a unique ID" in text and "{" not in text
