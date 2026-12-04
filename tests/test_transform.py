import pandas as pd
import pytest

from core.cleaning import MISSING_TEXT
from core.templates import match_template
from core.transform import TransformError, apply_ops, join_lookup, rename_map


@pytest.fixture
def df():
    return pd.DataFrame({"store": ["A", "B", MISSING_TEXT, "A"], "amount": ["1.234,50", "10", None, "5"],
                         "units": [1.0, None, 3.0, 4.0], "day": ["01/02/2026", "02/02/2026", "x", "03/02/2026"]})


def test_retype_number_handles_european_format(df):
    out = apply_ops(df, [{"op": "retype", "col": "amount", "to": "number"}])
    assert out["amount"].tolist()[:2] == [1234.5, 10.0] and pd.isna(out["amount"].iloc[2])


def test_retype_date_dayfirst(df):
    out = apply_ops(df, [{"op": "retype", "col": "day", "to": "date", "dayfirst": True}])
    assert out["day"].iloc[0] == pd.Timestamp("2026-02-01") and pd.isna(out["day"].iloc[2])


def test_fill_and_drop(df):
    assert apply_ops(df, [{"op": "fill", "col": "units", "how": "zero"}])["units"].tolist() == [1, 0, 3, 4]
    assert apply_ops(df, [{"op": "fill", "col": "units", "how": "median"}])["units"].iloc[1] == 3
    assert len(apply_ops(df, [{"op": "fill", "col": "store", "how": "drop_rows"}])) == 3
    assert apply_ops(df, [{"op": "fill", "col": "store", "how": "value", "value": "Online"}])["store"].iloc[2] == "Online"
    with pytest.raises(TransformError):
        apply_ops(df, [{"op": "fill", "col": "store", "how": "mean"}])


def test_rename_and_drop_and_undo_semantics(df):
    ops = [{"op": "rename", "col": "store", "to": "Shop Name"}, {"op": "drop", "col": "day"}]
    out = apply_ops(df, ops)
    assert "shop_name" in out.columns and "day" not in out.columns
    assert apply_ops(df, ops[:-1]).shape[1] == 4                    # undo = apply one fewer op
    assert rename_map(ops) == {"store": "shop_name"}
    with pytest.raises(TransformError):
        apply_ops(df, [{"op": "rename", "col": "store", "to": "units"}])


def test_join_never_multiplies_rows():
    left = pd.DataFrame({"product": ["Mug", "Lamp", "mug ", "Desk"], "qty": [1, 2, 3, 4]})
    right = pd.DataFrame({"Product": ["mug", "Lamp", "Lamp"], "price": [14.0, 65.0, 70.0]})
    joined, stats = join_lookup(left, right, "product", "Product")
    assert len(joined) == 4
    assert joined["price"].tolist()[:3] == [14.0, 65.0, 14.0] and pd.isna(joined["price"].iloc[3])
    assert stats["matched_pct"] == 75 and stats["right_duplicates"] == 1
    out = apply_ops(left, [{"op": "join", "file": "f1", "left_on": "product", "right_on": "Product"}], {"f1": right})
    assert "price" in out.columns


def test_templates():
    cols = ["name", "email", "financial_status", "created_at", "lineitem_name", "lineitem_quantity", "total",
            "billing_country"]
    tpl, cfg = match_template(cols)
    assert tpl.key == "shopify_orders" and cfg["category_col"] == "lineitem_name" and cfg["order_col"] == "name"
    tpl, cfg = match_template(["campaign_name", "reporting_starts", "impressions", "reach", "amount_spent_eur"])
    assert tpl.key == "meta_ads" and cfg["metric_col"] == "amount_spent_eur"
    assert match_template(["date", "revenue"]) is None
