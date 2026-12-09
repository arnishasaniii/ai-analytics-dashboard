"""Real export layouts: recognised, cleaned up and summed correctly."""
from pathlib import Path

import pandas as pd
import pytest

from core.cleaning import clean_data
from core.loading import read_table
from core.templates import match_template, prepare_export

EXPORTS = Path(__file__).parent / "fixtures" / "exports"


def load(name):
    df, _ = clean_data(read_table((EXPORTS / name).read_bytes(), name))
    df = prepare_export(df)
    tpl, cfg = match_template(df.columns)
    return df, tpl, cfg


@pytest.mark.parametrize("name, key, total, rows", [
    ("shopify_orders.csv", "shopify_orders", 156.0, 4),      # line revenue, voided order left out
    ("stripe_payments.csv", "stripe_payments", 88.0, 3),     # failed left out, refunds subtracted
    ("etsy_sold_order_items.csv", "etsy_orders", 77.5, 2),
    ("paypal_activity.csv", "paypal_activity", 80.0, 2),     # withdrawal and pending left out
    ("amazon_all_orders.txt", "amazon_orders", 72.0, 2),     # tab-separated, cancelled left out
])
def test_export_layouts(name, key, total, rows):
    df, tpl, cfg = load(name)
    assert tpl.key == key
    assert len(df) == rows
    assert df[cfg["metric_col"]].sum() == pytest.approx(total)
    assert pd.api.types.is_datetime64_any_dtype(df[cfg["date_col"]])


def test_shopify_fills_order_fields_and_survives_daylight_saving():
    df, _, cfg = load("shopify_orders.csv")       # -0500 and -0400 offsets in one column
    assert df[cfg["segment_col"]].notna().all()
    assert df.loc[df["name"] == "#1004", "created_at"].iloc[0] == pd.Timestamp("2026-04-01 08:59")


def test_prepare_never_breaks_a_file():
    odd = pd.DataFrame({"financial_status": ["paid"], "lineitem_name": ["x"], "lineitem_quantity": ["?"],
                        "total": [1], "created_at": ["2026-01-01"]})
    assert len(prepare_export(odd)) == 1
