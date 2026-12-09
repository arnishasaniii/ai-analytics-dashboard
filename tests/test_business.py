"""Goals, customer groups, discounts, seasonality, holidays, profit, notes, sheets, embeds and device history."""

import io

import numpy as np
import pandas as pd
import pytest

from core import business as b
from core import saved
from core.loading import ALL_SHEETS, read_table


def _orders(n_customers=60, days=400, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    start = pd.Timestamp("2025-01-01")
    for c in range(n_customers):
        first = int(rng.integers(0, days - 30))
        for k in range(int(rng.integers(1, 6))):
            day = min(days - 1, first + k * int(rng.integers(10, 40)))
            rows.append({"date": start + pd.Timedelta(days=day), "customer": f"C{c}", "revenue": float(rng.integers(20, 200))})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ goals

def test_goal_status_pace_and_needed():
    dates = pd.date_range("2026-03-01", "2026-03-10")
    df = pd.DataFrame({"date": dates, "revenue": 100.0})
    gs = b.goal_status(df, "date", "revenue", "month", 3100)
    assert gs.actual == 1000 and gs.start == pd.Timestamp("2026-03-01") and gs.end == pd.Timestamp("2026-03-31")
    assert round(gs.projected) == 3100 and gs.on_pace
    assert gs.needed_per_day == pytest.approx(2100 / 21)
    behind = b.goal_status(df, "date", "revenue", "month", 5000)
    assert not behind.on_pace
    assert b.goal_status(df, "date", "revenue", "quarter", 0) is None
    q = b.goal_status(df, "date", "revenue", "quarter", 9000)
    assert q.start == pd.Timestamp("2026-01-01") and q.actual == 1000


def test_goal_text_missed_when_period_over():
    from ui.views_biz import goal_text
    df = pd.DataFrame({"date": pd.date_range("2026-02-01", "2026-02-28"), "revenue": 10.0})
    text = goal_text(b.goal_status(df, "date", "revenue", "month", 1000))
    assert "short" in text and "720" in text


# ------------------------------------------------------------------ customers

def test_customer_groups_cover_everyone_and_flag_quiet_customers():
    df = _orders()
    cg = b.customer_groups(df, "date", "customer", "revenue")
    assert cg is not None
    assert int(cg.summary["customers"].sum()) == df["customer"].nunique()
    assert set(cg.table["segment"]) <= set(b.SEGMENTS)
    assert 7 <= cg.gap_days <= 120
    # a customer whose last purchase is 2-4 gaps ago is "gone quiet"
    quiet = cg.table[cg.table["segment"] == "at_risk"]
    assert ((quiet["days_since"] > 2 * cg.gap_days) & (quiet["days_since"] <= 4 * cg.gap_days)).all()
    keys = {i.key for i in b.customer_insights(cg, "Revenue")}
    assert keys <= {"customers_quiet", "customers_new"}


def test_customer_groups_need_enough_customers():
    df = _orders(n_customers=5)
    assert b.customer_groups(df, "date", "customer", "revenue") is None


# ------------------------------------------------------------------ discounts and profit

def test_discount_effect_and_verdict():
    rng = np.random.default_rng(3)
    n = 400
    disc = np.where(rng.random(n) < 0.3, 0.2, 0.0)
    qty = np.where(disc > 0, 3, 2)
    price = 10 * (1 - disc)
    df = pd.DataFrame({"discount": disc, "quantity": qty, "revenue": qty * price,
                       "product": rng.choice(["A", "B"], n)})
    assert b.find_discount_column(["quantity", "discount", "revenue"], exclude=("revenue",)) == "discount"
    eff = b.discount_effect(df, "discount", "revenue", "quantity", "product")
    w, wo = eff["summary"].loc["with"], eff["summary"].loc["without"]
    assert w["qty_per_row"] == 3 and wo["qty_per_row"] == 2
    ins = b.discount_insights(eff, "Revenue")
    # a difference between different sales is described, never called a win or a cause
    assert ins and ins[0].kind == "info" and ins[0].headline == "+20%"   # 3 x 8 = 24 vs 2 x 10 = 20
    assert "does not show what the discount itself changed" in ins[0].text


def test_profit_from_unit_cost():
    df = pd.DataFrame({"product": ["A", "A", "B", "B"], "quantity": [2, 1, 4, 4],
                       "revenue": [20.0, 10.0, 40.0, 40.0], "unit_cost": [4.0, 4.0, 9.0, 9.0]})
    col, per_unit = b.find_cost_column(["quantity", "revenue", "unit_cost"], "revenue")
    assert col == "unit_cost" and per_unit
    tab = b.profit_table(df, "revenue", col, per_unit, "quantity", "product")
    assert tab.loc["A", "profit"] == 30 - 12 and tab.loc["B", "profit"] == 80 - 72
    assert tab.loc["A", "margin_pct"] == pytest.approx(60)
    keys = [i.key for i in b.profit_insights(tab, "Revenue")]
    assert keys[0] == "profit_total" and "profit_low" in keys       # B: most revenue, little profit
    assert b.find_cost_column(["revenue", "cost_per_click"], "revenue") is None


def test_unit_cost_is_not_ad_spend():
    from core.advanced import detect_marketing_columns
    assert detect_marketing_columns(["quantity", "unit_cost", "revenue"]) == {}
    assert detect_marketing_columns(["spend", "clicks", "revenue"])["spend"] == "spend"


# ------------------------------------------------------------------ seasonality and holidays

def test_seasonality_ignores_growth_and_finds_the_peak():
    days = pd.date_range("2023-01-01", "2025-12-31")
    growth = np.exp(np.linspace(0, 0.7, len(days)))                     # doubling over three years
    summer = np.where(days.month == 7, 1.6, 1.0)
    df = pd.DataFrame({"date": days, "sales": 100 * growth * summer})
    season = b.seasonality(df, "date", "sales")
    assert season["month"].idxmax() == "Jul" and season["month"]["Jul"] > 140
    assert season["month"].drop("Jul").max() < 110                      # growth is not mistaken for a December peak
    assert set(season["weekday"].index) == set(b.WEEKDAYS)
    assert b.seasonality_insights(season, "Sales")[0].key == "seasonality"


def test_seasonality_needs_a_year():
    df = pd.DataFrame({"date": pd.date_range("2025-01-01", periods=200), "sales": 1.0})
    assert "month" not in b.seasonality(df, "date", "sales")


def test_holidays_for_kosovo():
    hol = b.holidays_between("XK", pd.Timestamp("2026-01-01"), pd.Timestamp("2026-12-31"))
    assert pd.Timestamp("2026-02-17") in hol.index                      # Independence Day
    assert b.holidays_between("??", pd.Timestamp("2026-01-01"), pd.Timestamp("2026-02-01")).empty


# ------------------------------------------------------------------ saved views carry goal and notes

def test_saved_view_keeps_goal_and_notes():
    view = {"v": saved.VERSION, "src": {"kind": "sample", "sample": "ecommerce"}, "cfg": {"metric_col": "revenue"},
            "goal": {"period": "quarter", "amount": 25000},
            "notes": [{"date": "2026-05-01", "text": "Price rise"}, {"date": "bad", "text": "x"},
                      {"date": "2026-06-01", "text": "<b>" + "y" * 200}]}
    out = saved.decode_view(saved.encode_view(view))
    assert out["goal"] == {"period": "quarter", "amount": 25000.0}
    assert [n["date"] for n in out["notes"]] == ["2026-05-01", "2026-06-01"]
    assert len(out["notes"][1]["text"]) <= 80
    assert saved.clean_goal({"period": "week", "amount": 5}) is None
    assert saved.clean_goal({"period": "month", "amount": -1}) is None


# ------------------------------------------------------------------ reports with notes

def test_pdf_and_slides_include_notes_and_goal():
    from reports.pdf import ReportData, build_report, note_lines
    from reports.slides import build_deck
    trend = pd.Series([1.0, 2, 3, 4], index=pd.date_range("2026-01-04", periods=4, freq="W"))
    data = ReportData(title="R", app_name="A", source_label="S", date_span=None, trend=trend, trend_label="Sales",
                      notes=[("2026-01-18", "Campaign")], goal="Jan 2026: 10 / 20 (50%).")
    pdf, warnings = build_report(data)
    assert pdf.startswith(b"%PDF") and not warnings
    deck, warnings = build_deck(data)
    assert deck[:2] == b"PK" and not warnings
    assert note_lines(data.notes) == "18 Jan 2026: Campaign"


# ------------------------------------------------------------------ workbooks

def test_combine_all_sheets():
    buf = io.BytesIO()
    with pd.ExcelWriter(buf) as w:
        pd.DataFrame({"Date": ["2026-01-05"], "Sales": [5]}).to_excel(w, sheet_name="North", index=False)
        pd.DataFrame({"Date": ["2026-01-06"], "Sales": [7], "Notes": ["x"]}).to_excel(w, sheet_name="South", index=False)
        pd.DataFrame().to_excel(w, sheet_name="Empty", index=False)
    df = read_table(buf.getvalue(), "book.xlsx", sheet=ALL_SHEETS)
    assert list(df["Sheet"]) == ["North", "South"] and df["Sales"].astype(int).sum() == 12
    assert "Notes" in df.columns


# ------------------------------------------------------------------ device history

def test_recent_list_script_is_safe(monkeypatch):
    import streamlit as st

    from ui import recent
    calls = []
    monkeypatch.setattr(st, "html", lambda body, **kw: calls.append((body, kw)))
    recent.remember("</script><img src=x onerror=alert(1)>", "https://app/?view=abc")
    body, kw = calls[0]
    assert kw.get("unsafe_allow_javascript") is True
    assert "</script><img" not in body and "<\\/script>" in body
    recent.remember("", "https://app")                                    # nothing to remember
    assert len(calls) == 1


def test_saved_view_keeps_holiday_country():
    base = {"v": saved.VERSION, "src": {"kind": "sample", "sample": "ecommerce"}, "cfg": {}}
    assert saved.decode_view(saved.encode_view({**base, "hol": "XK"}))["hol"] == "XK"
    assert saved.clean_view({**base, "hol": "<script>"})["hol"] is None


def test_holiday_outlook_reports_past_effect():
    idx = pd.date_range("2023-01-02", "2025-12-01", freq="W-MON")
    hist = pd.Series(100.0, index=idx)
    for y in (2023, 2024):
        hist[pd.Timestamp(f"{y}-12-25").to_period("W-SUN").start_time] = 70.0
    coming = b.holiday_outlook(hist, pd.date_range("2025-12-08", periods=4, freq="W-MON"), "DE", "W-SUN")
    xmas = next(h for h in coming if h["name"] == "Christmas Day")
    assert xmas["effect"] == pytest.approx(-30)
    assert b.holiday_outlook(hist, [], "DE", "W-SUN") == []
    assert b.holiday_outlook(hist, pd.date_range("2025-12-08", periods=4, freq="W-MON"), "", "W-SUN") == []
