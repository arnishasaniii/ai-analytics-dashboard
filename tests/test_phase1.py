"""Phase 1 of the product review: trustworthy numbers (see planning/PRODUCT_ROADMAP.md)."""

import io
import zipfile

import numpy as np
import pandas as pd

from reports.excel import build_excel, safe_csv_bytes


# ------------------------------------------------------------------ B-01 formula injection

def test_excel_export_never_turns_text_into_formulas():
    data = pd.DataFrame({"product": ["=1+1", "=HYPERLINK(\"http://x\")", "Mug"], "sales": [1, 2, 3]})
    out = build_excel(app_name="T", title="T", source_label="s", date_span=None, filters=[],
                      kpis=[("Sales", "6", 6, None)], insights=[("info", "Info", "=2+2", "=3+3 text")], data=data)
    with zipfile.ZipFile(io.BytesIO(out)) as z:
        sheets = [n for n in z.namelist() if n.startswith("xl/worksheets/")]
        assert sheets
        for name in sheets:
            assert "<f>" not in z.read(name).decode("utf-8")


def test_csv_download_neutralises_formula_text_but_keeps_numbers():
    df = pd.DataFrame({"name": ["=cmd()", "+SUM(A1)", "@x", "-5", "Mug"], "n": [1, 2, 3, 4, 5]})
    text = safe_csv_bytes(df).decode("utf-8").splitlines()
    assert text[1].startswith("'=cmd()")
    assert text[2].startswith("'+SUM(A1)")
    assert text[3].startswith("'@x")
    assert text[4].startswith("-5,")          # a plain negative number is left alone
    assert text[5].startswith("Mug,")


# ------------------------------------------------------------------ B-03 discount wording

BANNED = ("pay for themselves", "pays for itself", "because", "caused", "drove", "led to")


def _orders_with_order_level_discount():
    # 60 orders, 2 lines each; the order-level discount is filled on the first line only (Shopify layout)
    rows = []
    for i in range(60):
        disc = 5.0 if i % 3 == 0 else 0.0
        rows.append({"order": f"#{i}", "product": "A", "revenue": 30.0, "qty": 1, "discount": disc})
        rows.append({"order": f"#{i}", "product": "B", "revenue": 20.0, "qty": 1, "discount": 0.0})
    return pd.DataFrame(rows)


def test_discount_effect_counts_orders_not_rows():
    from core.business import discount_effect
    eff = discount_effect(_orders_with_order_level_discount(), "discount", "revenue", "qty", "product", "order")
    assert eff["unit"] == "order"
    s = eff["summary"]
    assert s.loc["with", "rows"] == 20 and s.loc["without", "rows"] == 40
    # every order is worth 50, discounted or not: no difference should be reported
    assert s.loc["with", "value_per_row"] == s.loc["without", "value_per_row"] == 50


def test_discount_finding_is_descriptive_not_causal():
    from core.business import discount_effect, discount_insights
    df = _orders_with_order_level_discount()
    df.loc[df["order"].isin([f"#{i}" for i in range(0, 60, 3)]), "revenue"] *= 1.5
    found = discount_insights(discount_effect(df, "discount", "revenue", "qty", None, "order"), "Revenue")
    assert len(found) == 1
    text = found[0].text.lower()
    assert found[0].kind == "info"
    assert "different orders" in text
    assert not any(word in text for word in BANNED)


# ------------------------------------------------------------------ B-04 forecast choice

def _monthly(n, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2023-01-01", periods=n, freq="MS")
    return pd.Series(100 + 15 * np.sin(np.arange(n) * 2 * np.pi / 12) + np.arange(n) + rng.normal(0, 1, n), index=idx)


def test_seasonal_model_chosen_when_it_is_tested_and_better():
    from core.forecast import choose_forecast
    c = choose_forecast(_monthly(36), "month")
    assert c.status == "ok" and c.chosen.key == "holt" and c.chosen.method == "Holt-Winters (seasonal)"
    assert c.scores["holt"] < c.scores[c.benchmark]
    assert c.gain_vs_benchmark > 0.5


def test_label_shown_is_the_model_that_was_tested():
    # 26 months: the full fit is seasonal, but a seasonal model can't be fitted on the back-test history,
    # so it must not be picked on the strength of a different (non-seasonal) model's score
    from core.forecast import choose_forecast
    c = choose_forecast(_monthly(26), "month")
    assert "holt" not in c.scores
    assert c.chosen.key != "holt"


def test_benchmark_shown_when_no_model_beats_it():
    from core.forecast import choose_forecast
    c = choose_forecast(_monthly(20), "month")
    assert c.status == "no_better" and c.chosen.key == c.benchmark
    assert not c.reliable


def test_short_history_is_not_called_a_forecast():
    from core.forecast import choose_forecast
    c = choose_forecast(_monthly(8), "month")
    assert c.status == "short" and c.chosen.key == "naive" and not c.reliable


def test_straight_trend_beats_benchmarks():
    from core.forecast import choose_forecast
    rng = np.random.default_rng(3)
    ts = pd.Series(np.arange(60) * 3 + 100 + rng.normal(0, 2, 60),
                   index=pd.date_range("2025-01-06", periods=60, freq="W-MON"))
    c = choose_forecast(ts, "week")
    assert c.status == "ok" and c.chosen.key in ("linear", "holt") and c.chosen.direction == "upward"


# ------------------------------------------------------------------ B-05..B-08 orders, reconciliation, currency

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

EXPORTS = Path(__file__).parent / "fixtures" / "exports"


def _load(name):
    from core.analysis import ColumnConfig
    from core.cleaning import clean_data
    from core.loading import read_table
    from core.templates import match_template, prepare_export_report
    df, _ = clean_data(read_table((EXPORTS / name).read_bytes(), name))
    df, prep = prepare_export_report(df)
    tpl, cfg = match_template(df.columns)
    return df, prep, tpl, ColumnConfig(**cfg)


def test_shopify_order_discounts_and_partial_refunds_are_spread_over_lines():
    df, prep, tpl, cfg = _load("shopify_discounts_refunds.csv")
    lines = df.set_index(["name", "lineitem_name"])["net_sales"]
    # #2001: 60 + 40 gross, a 20 order-level code split 60:40
    assert lines[("#2001", "Linen Shirt")] == pytest.approx(48)
    assert lines[("#2001", "Wool Scarf")] == pytest.approx(32)
    # #2002: 50 with a 15 partial refund
    assert lines[("#2002", "Canvas Bag")] == pytest.approx(35)
    assert df["net_sales"].sum() == pytest.approx(155)
    assert [(e.reason, e.rows, e.orders, e.amount) for e in prep.excluded] == [("refunded_in_full", 1, 1, 30.0)]


def test_shopify_order_fields_reach_every_line():
    df, _, _, _ = _load("shopify_discounts_refunds.csv")
    second_line = df[(df["name"] == "#2001") & (df["lineitem_name"] == "Wool Scarf")].iloc[0]
    assert second_line["billing_country"] == "FR" and second_line["email"] == "dan@example.com"
    assert pd.api.types.is_datetime64_any_dtype(df["paid_at"])


def test_reconciliation_adds_up_and_matches_store_totals():
    from core.commerce import reconcile
    df, prep, tpl, cfg = _load("shopify_discounts_refunds.csv")
    rec = reconcile(df, cfg, tpl.key, prep.excluded)
    got = {ln.key: ln.amount for ln in rec.lines}
    assert got == pytest.approx({"gross": 190, "discounts": 20, "refunds": 15, "net": 155,
                                 "shipping": 15, "taxes": 8, "collected": 178})
    assert got["gross"] - got["discounts"] - got["refunds"] == pytest.approx(got["net"])
    assert rec.store_total == pytest.approx(193) and rec.difference == pytest.approx(0)
    assert rec.orders == 3 and rec.currency == "EUR"
    # order-level shipping must be counted once per order, not once per line
    assert rec.amount("shipping") == pytest.approx(15)


def test_reconciliation_hides_order_totals_when_only_some_lines_are_kept():
    from core.commerce import reconcile
    df, prep, tpl, cfg = _load("shopify_discounts_refunds.csv")
    rec = reconcile(df[df["lineitem_name"] == "Wool Scarf"], cfg, tpl.key, prep.excluded, whole_orders=False)
    assert rec.amount("shipping") is None and rec.difference is None


def test_order_kpis_count_orders_not_lines():
    from core.analysis import build_kpis
    df, _, _, cfg = _load("shopify_discounts_refunds.csv")
    kpis = {k.key: k for k in build_kpis(df, cfg, "week", None)}
    assert kpis["orders"].value == 3                         # 4 lines, 3 orders
    assert kpis["aov"].value == pytest.approx(155 / 3)
    assert kpis["returning"].value == pytest.approx(100 / 3)  # dan's second order
    assert "records" not in kpis and "avg_per_record" not in kpis


def test_mixed_currencies_are_detected_and_split():
    from core.commerce import currencies, currency_column, only_currency
    df, prep, tpl, cfg = _load("amazon_all_orders.txt")
    col = currency_column(df, tpl.key)
    codes = currencies(df, col)
    assert set(codes) == {"USD", "EUR"}
    parts = [only_currency(df, col, c)[cfg.metric_col].sum() for c in codes]
    assert sum(parts) == pytest.approx(df[cfg.metric_col].sum())
    assert all(len(only_currency(df, col, c)[col].unique()) == 1 for c in codes)


def test_stripe_converted_amounts_are_one_currency():
    from core.commerce import currency_column
    df = pd.DataFrame({"currency": ["usd", "eur"], "converted_amount": [1.0, 2.0]})
    assert currency_column(df, "stripe_payments") is None
    assert currency_column(df, None) == "currency"


def test_left_out_rows_are_counted_per_currency():
    _, prep, _, _ = _load("amazon_all_orders.txt")
    assert [(e.reason, e.rows, e.currency) for e in prep.excluded] == [("cancelled", 1, "USD")]


def test_pdf_report_contains_the_reconciliation():
    import io as _io

    from pypdf import PdfReader

    from reports.pdf import ReportData, build_report
    data = ReportData(title="Report", app_name="T", source_label="shop.csv", date_span=None,
                      kpis=[("Net sales", "155", None, True)],
                      reconciliation=[("Gross sales", "EUR 190.00", "start"), ("Discounts", "− EUR 20.00", "minus"),
                                      ("Net sales", "EUR 155.00", "result")],
                      reconciliation_note="Left out of every figure: orders refunded in full (1 order, EUR 30.00).")
    pdf, warnings = build_report(data)
    text = "".join(page.extract_text() for page in PdfReader(_io.BytesIO(pdf)).pages)
    assert "How the numbers add up" in text and "EUR 190.00" in text and "refunded in full" in text
