from datetime import date

import pandas as pd
import pytest

from core import loading
from core.advanced import compare_periods, pareto, preset_ranges, price_volume_mix, retention_cohorts
from core.usage import UsageTracker, visitor_id


# ------------------------------------------------------------------ comparison

def _sales():
    return pd.DataFrame({
        "date": pd.to_datetime(["2025-03-05", "2025-03-20", "2026-03-05", "2026-03-20", "2026-03-25"]),
        "store": ["A", "B", "A", "B", "B"],
        "revenue": [100.0, 50.0, 130.0, 40.0, 30.0],
    })


def test_compare_periods_yoy():
    df = _sales()
    a, b = preset_ranges("last_month_yoy", df["date"].min(), pd.Timestamp("2026-03-31"))
    assert a == (pd.Timestamp("2025-03-01"), pd.Timestamp("2025-03-31"))
    cmp = compare_periods(df, "date", "revenue", a, b, group_col="store")
    assert (cmp.a_total, cmp.b_total) == (150.0, 200.0)
    assert cmp.change_pct == pytest.approx(33.33, abs=0.01)
    assert cmp.by_group.loc["A", "change"] == 30 and cmp.by_group.loc["B", "change"] == 20
    assert cmp.by_group["contribution_pct"].sum() == pytest.approx(100)


def test_last_month_uses_last_complete_month():
    a, b = preset_ranges("last_month_yoy", pd.Timestamp("2025-01-01"), pd.Timestamp("2026-03-14"))
    assert b == (pd.Timestamp("2026-02-01"), pd.Timestamp("2026-02-28"))


def test_compare_without_prior_data_flags_coverage():
    df = _sales()
    cmp = compare_periods(df, "date", "revenue", (pd.Timestamp("2020-01-01"), pd.Timestamp("2020-01-31")),
                          (pd.Timestamp("2026-03-01"), pd.Timestamp("2026-03-31")))
    assert not cmp.covered and cmp.change_pct is None


# ------------------------------------------------------------------ price / volume / mix

def test_pvm_bridge_adds_up_exactly():
    df = pd.DataFrame({
        "date": pd.to_datetime(["2025-01-10"] * 3 + ["2026-01-10"] * 3),
        "item": ["cheap", "premium", "old", "cheap", "premium", "new"],
        "qty": [100, 10, 5, 90, 30, 7],
        "revenue": [100.0, 100.0, 50.0, 99.0, 330.0, 70.0],
    })
    a = (pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31"))
    b = (pd.Timestamp("2026-01-01"), pd.Timestamp("2026-12-31"))
    res = price_volume_mix(df, "date", "item", "revenue", "qty", a, b)
    total = res.a_revenue + res.volume + res.mix + res.price + res.new_items - res.lost_items
    assert total == pytest.approx(res.b_revenue)
    assert res.new_items == 70 and res.lost_items == 50
    assert res.price > 0                 # both prices went up
    assert res.mix > 0                   # shift towards the premium item
    assert res.table["total"].sum() == pytest.approx(res.volume + res.mix + res.price)


# ------------------------------------------------------------------ pareto / cohorts

def test_pareto():
    p = pareto(pd.Series({"a": 70, "b": 15, "c": 10, "d": 5}))
    assert p.n_for_80 == 2 and p.pct_groups_for_80 == 50
    assert pareto(pd.Series({"a": 1})) is None


def test_retention_cohorts():
    rows = []
    for i in range(20):                               # 20 customers start in Jan
        rows.append((f"c{i}", "2026-01-05"))
        if i < 10:
            rows.append((f"c{i}", "2026-02-10"))      # half come back in Feb
        if i < 5:
            rows.append((f"c{i}", "2026-03-10"))
    df = pd.DataFrame(rows, columns=["customer", "date"]).assign(date=lambda d: pd.to_datetime(d["date"]))
    c = retention_cohorts(df, "customer", "date")
    jan = pd.Timestamp("2026-01-01")
    assert c.sizes[jan] == 20
    assert c.retention.loc[jan, 0] == 100 and c.retention.loc[jan, 1] == 50 and c.retention.loc[jan, 2] == 25
    assert c.repeat_rate == 50


# ------------------------------------------------------------------ loading

def test_header_row_detected_below_title_lines():
    text = "Budget export,,\nGenerated 2026-01-01,,\n\nMonth,Department,Actual\n2026-01,Sales,100\n2026-02,IT,200\n"
    df = loading.read_table(text.encode("utf-8"), "export.csv")
    assert list(df.columns) == ["Month", "Department", "Actual"]
    assert df["Actual"].tolist() == [100, 200]


def test_semicolon_csv_and_cp1252():
    text = "Qyteti;Shitjet\nPrishtinë;10\nPejë;20\n"
    df = loading.read_table(text.encode("cp1252"), "f.csv")
    assert df["Qyteti"].tolist() == ["Prishtinë", "Pejë"] and df["Shitjet"].sum() == 30


def test_limits():
    with pytest.raises(loading.LoadError) as e:
        loading.read_table(b"x" * (loading.MAX_FILE_MB * 1_048_576 + 1), "big.csv")
    assert e.value.code == "too_big"


@pytest.mark.parametrize("url,ok", [
    ("https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789/edit#gid=42", True),
    ("https://docs.google.com.evil.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789/edit", False),
    ("http://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789/edit", False),
    ("http://169.254.169.254/latest/meta-data", False),
])
def test_google_sheet_url_whitelist(url, ok):
    if ok:
        assert loading.google_sheet_csv_url(url).endswith("export?format=csv&gid=42")
    else:
        with pytest.raises(loading.LoadError):
            loading.google_sheet_csv_url(url)


def test_all_samples_load():
    for key in loading.SAMPLES:
        data, name = loading.read_sample(key)
        assert len(loading.read_table(data, name)) > 100


# ------------------------------------------------------------------ usage limits

def test_usage_limits_per_visitor_and_global():
    u = UsageTracker(per_visitor=2, global_cap=3)
    today = date(2026, 12, 3)
    assert u.remaining("a", today) == (2, None)
    u.record_question("a", today)
    u.record_question("a", today)
    assert u.remaining("a", today) == (0, "visitor")
    u.record_question("b", today)
    assert u.remaining("c", today) == (0, "global")
    assert u.remaining("a", date(2026, 12, 4)) == (2, None)          # new day resets


def test_visitor_id_is_anonymous_and_stable():
    v1 = visitor_id({"X-Forwarded-For": "1.2.3.4, 10.0.0.1"}, None, "s1", "salt")
    v2 = visitor_id({"X-Forwarded-For": "1.2.3.4"}, None, "s2", "salt")
    assert v1 == v2 and "1.2.3.4" not in v1


def test_visitor_id_ignores_typed_in_addresses():
    # a visitor can put anything in front of the address the hosting proxy adds; it must not matter
    real = visitor_id({"X-Forwarded-For": "8.8.4.4"}, None, "s1", "salt")
    for fake in ("9.9.9.9", "1.1.1.1, 5.5.5.5", "not-an-ip"):
        assert visitor_id({"X-Forwarded-For": f"{fake}, 8.8.4.4"}, None, "s2", "salt") == real
    assert visitor_id({"X-Forwarded-For": "10.0.0.7"}, None, "s3", "salt") == visitor_id({}, None, "s3", "salt")


# ------------------------------------------------------------------ chunk 2 analyses

from core.advanced import (basket_pairs, budget_variance, detect_marketing_columns, guess_order_column,  # noqa: E402
                           looks_like_budget, marketing_efficiency, target_progress, variance_over_time)


def test_budget_variance():
    df = pd.DataFrame({"dept": ["A", "A", "B"], "budget": [100, 100, 50], "actual": [120, 110, 40],
                       "month": pd.to_datetime(["2026-01-01", "2026-02-01", "2026-01-01"])})
    v = budget_variance(df, "dept", "actual", "budget")
    assert v.loc["A", "variance"] == 30 and v.loc["A", "variance_pct"] == 15
    assert v.loc["B", "variance"] == -10
    assert looks_like_budget("budget_eur") and not looks_like_budget("revenue")
    assert variance_over_time(df, "month", "actual", "budget").loc[pd.Timestamp("2026-01-01"), "actual"] == 160


def test_marketing_efficiency():
    df = pd.DataFrame({"channel": ["G", "G", "M"], "spend": [50, 50, 100], "revenue": [300, 100, 150],
                       "clicks": [100, 100, 400], "impressions": [1000, 1000, 8000], "conversions": [4, 4, 3]})
    cols = detect_marketing_columns(["spend", "revenue", "clicks", "impressions", "conversions"])
    assert cols == {"spend": "spend", "revenue": "revenue", "conversions": "conversions",
                    "clicks": "clicks", "impressions": "impressions"}
    m = marketing_efficiency(df, "channel", cols)
    assert m.loc["G", "roas"] == 4 and m.loc["M", "roas"] == 1.5
    assert m.loc["G", "cpa"] == 12.5 and m.loc["G", "ctr_pct"] == 10 and m.loc["G", "cvr_pct"] == 4
    assert list(m.index) == ["G", "M"]
    assert detect_marketing_columns(["revenue", "units"]) == {}


def test_basket_pairs_find_bundles():
    rows = []
    for i in range(60):
        rows += [(f"o{i}", "stove"), (f"o{i}", "bottle")] if i < 30 else [(f"o{i}", "shirt"), (f"o{i}", f"x{i % 7}")]
    df = pd.DataFrame(rows, columns=["order_id", "product"])
    assert guess_order_column(df, ["order_id", "product"]) == "order_id"
    pairs = basket_pairs(df, "order_id", "product")
    top = pairs.iloc[0]
    assert {top.item_a, top.item_b} == {"bottle", "stove"} and top.orders == 30 and top.lift == pytest.approx(2.0)


def test_target_progress_projection():
    idx = pd.date_range("2026-01-01", periods=3, freq="MS")
    s = pd.Series([120.0, 80.0, 50.0], index=idx)          # March is incomplete: 50 after 10 days
    st_ = target_progress(s, 100, partial_last=True, period_end=pd.Timestamp("2026-03-31"),
                          last_date=pd.Timestamp("2026-03-10"))
    assert st_.hit_rate == 50 and st_.projected == pytest.approx(155)
    assert st_.table["achieved_pct"].tolist() == [120, 80, 50]
