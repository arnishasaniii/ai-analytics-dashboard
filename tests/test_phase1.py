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
