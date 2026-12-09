"""
Known export layouts. When a file has a template's required columns (after
the column names are cleaned), the column mapping is pre-filled. The user
still confirms it. Column names follow each tool's standard CSV export.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import pandas as pd


@dataclass(frozen=True)
class Template:
    key: str
    name: str
    required: tuple
    config: dict = field(default_factory=dict)
    # Optional clean-up for the layout's quirks, run on the cleaned table before analysis. It sees the
    # table when `trigger` columns (default: `required`) exist, and must return a table.
    prepare: Callable | None = None
    trigger: tuple = ()
    note: str = ""


def _num(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce").fillna(0) if col in df.columns else pd.Series(0.0, index=df.index)


def _status_not_in(df: pd.DataFrame, col: str, dropped: set) -> pd.DataFrame:
    if col not in df.columns:
        return df
    return df[~df[col].astype(str).str.strip().str.lower().isin(dropped)]


def _prepare_shopify(df: pd.DataFrame) -> pd.DataFrame:
    """
    Shopify writes one row per product line, but fills order-level fields (status, country, totals)
    only on an order's first line. Copy the descriptive ones down, and use each line's own revenue,
    so revenue by product and by country is right.
    """
    df = df.copy()
    fill = [c for c in ("email", "financial_status", "fulfillment_status", "currency", "billing_country",
                        "shipping_country", "source", "discount_code", "created_at", "paid_at")
            if c in df.columns]
    if fill and "name" in df.columns:
        df[fill] = df.groupby("name", sort=False)[fill].ffill()
    df["line_revenue"] = (_num(df, "lineitem_price") * _num(df, "lineitem_quantity")
                          - _num(df, "lineitem_discount")).round(2)
    return _status_not_in(df, "financial_status", {"voided", "refunded"})


def _prepare_stripe(df: pd.DataFrame) -> pd.DataFrame:
    """Keep successful payments only, and count what was kept after refunds, in the account currency."""
    df = df.rename(columns={"created_date_utc": "created_utc"})
    paid = df["status"].astype(str).str.strip().str.lower().isin({"paid", "succeeded", "refunded"})
    if "captured" in df.columns:
        paid &= df["captured"].astype(str).str.strip().str.lower().isin({"true", "1", "yes"})
    df = df[paid].copy()
    gross, refunded = (("converted_amount", "converted_amount_refunded") if "converted_amount" in df.columns
                       else ("amount", "amount_refunded"))
    df["net_amount"] = (_num(df, gross) - _num(df, refunded)).round(2)
    return df


def _prepare_paypal(df: pd.DataFrame) -> pd.DataFrame:
    """Completed incoming payments only: no withdrawals, transfers, fees or currency conversions."""
    done = df["status"].astype(str).str.strip().str.lower().eq("completed")
    return df[done & (_num(df, "gross") > 0) & ~df["type"].astype(str).str.contains(
        "withdrawal|transfer|conversion|deposit|hold", case=False)].copy()


def _prepare_amazon(df: pd.DataFrame) -> pd.DataFrame:
    return _status_not_in(df, "order_status", {"cancelled", "canceled"}).copy()


TEMPLATES = [
    Template("shopify_orders", "Shopify orders export",
             required=("financial_status", "lineitem_name", "lineitem_quantity", "total", "created_at"),
             config={"date_col": "created_at", "metric_col": "line_revenue", "category_col": "lineitem_name",
                     "segment_col": "billing_country", "entity_col": "email", "order_col": "name",
                     "quantity_col": "lineitem_quantity"},
             prepare=_prepare_shopify,
             note="Revenue is each product line's price × quantity minus its discount (shipping and tax "
                  "not included); voided and refunded orders are left out."),
    Template("stripe_payments", "Stripe payments export",
             required=("amount", "amount_refunded", "currency", "status", "created_utc"),
             config={"date_col": "created_utc", "metric_col": "net_amount", "category_col": "description",
                     "segment_col": "card_issue_country", "entity_col": "customer_email",
                     "order_col": "id"},
             prepare=_prepare_stripe, trigger=("amount", "amount_refunded", "currency", "status"),
             note="Only successful payments are counted, after refunds; failed payments are left out."),
    Template("etsy_orders", "Etsy sold order items export",
             required=("sale_date", "item_name", "quantity", "item_total", "order_id"),
             config={"date_col": "sale_date", "metric_col": "item_total", "category_col": "item_name",
                     "segment_col": "ship_country", "entity_col": "buyer", "quantity_col": "quantity",
                     "order_col": "order_id"}),
    Template("paypal_activity", "PayPal activity download",
             required=("date", "type", "status", "currency", "gross", "net"),
             config={"date_col": "date", "metric_col": "gross", "category_col": "item_title",
                     "segment_col": "country", "entity_col": "from_email_address", "quantity_col": "quantity",
                     "order_col": "transaction_id"},
             prepare=_prepare_paypal,
             note="Only completed incoming payments are counted; withdrawals, transfers and pending "
                  "payments are left out."),
    Template("amazon_orders", "Amazon Seller Central orders report",
             required=("amazon_order_id", "purchase_date", "product_name", "quantity", "item_price"),
             config={"date_col": "purchase_date", "metric_col": "item_price", "category_col": "product_name",
                     "segment_col": "ship_country", "quantity_col": "quantity", "order_col": "amazon_order_id"},
             prepare=_prepare_amazon, note="Cancelled orders are left out."),
    Template("google_ads", "Google Ads report",
             required=("campaign", "clicks", "impr", "cost", "conversions"),
             config={"date_col": "day", "metric_col": "conv_value", "category_col": "campaign",
                     "segment_col": "ad_group", "secondary_col": "cost"}),
    Template("square_items", "Square item sales export",
             required=("date", "item", "qty", "net_sales", "transaction_id"),
             config={"date_col": "date", "metric_col": "net_sales", "category_col": "item",
                     "segment_col": "location", "quantity_col": "qty", "order_col": "transaction_id",
                     "entity_col": "customer_id"}),
    Template("woocommerce_orders", "WooCommerce orders report",
             required=("date", "order", "status", "net_sales", "items_sold"),
             config={"date_col": "date", "metric_col": "net_sales", "category_col": "product_s",
                     "segment_col": "customer_type", "entity_col": "customer", "quantity_col": "items_sold",
                     "order_col": "order"}),
    Template("lightspeed_sales", "Lightspeed Retail sales export",
             required=("sale_date", "invoice_number", "product", "quantity", "total"),
             config={"date_col": "sale_date", "metric_col": "total", "category_col": "product",
                     "segment_col": "register", "entity_col": "customer_name", "quantity_col": "quantity",
                     "order_col": "invoice_number"}),
    Template("xero_invoices", "Xero sales invoices export",
             required=("contactname", "invoicenumber", "invoicedate", "quantity", "unitamount"),
             config={"date_col": "invoicedate", "metric_col": "lineamount", "category_col": "description",
                     "segment_col": "contactname", "entity_col": "contactname", "quantity_col": "quantity",
                     "order_col": "invoicenumber"}),
    Template("quickbooks_sales", "QuickBooks sales detail report",
             required=("date", "transaction_type", "customer", "product_service", "amount"),
             config={"date_col": "date", "metric_col": "amount", "category_col": "product_service",
                     "segment_col": "transaction_type", "entity_col": "customer", "quantity_col": "qty",
                     "order_col": "num"}),
    Template("meta_ads", "Meta (Facebook/Instagram) Ads export",
             required=("campaign_name", "impressions", "reach"),
             config={"date_col": "reporting_starts", "metric_col": "purchases_conversion_value",
                     "category_col": "campaign_name", "segment_col": "ad_set_name"}),
]


def prepare_export(df: pd.DataFrame) -> pd.DataFrame:
    """Apply the clean-up of the first recognised layout (if it has one). Never fails: on any error the
    table is returned unchanged, and the column mapping still works as before."""
    cols = set(df.columns)
    for tpl in TEMPLATES:
        if all(c in cols for c in (tpl.trigger or tpl.required)):
            if tpl.prepare is None:
                return df
            try:
                out = tpl.prepare(df)
            except Exception:
                return df
            return out.reset_index(drop=True) if len(out) else df
    return df


def match_template(columns) -> tuple | None:
    """(template, config restricted to columns that exist) for the first template whose required columns exist."""
    cols = set(columns)
    for tpl in TEMPLATES:
        if all(c in cols for c in tpl.required):
            cfg = {k: v for k, v in tpl.config.items() if v in cols}
            if "metric_col" not in cfg:
                # e.g. Meta exports name the spend column after the currency: amount_spent_eur
                spend = next((c for c in columns if str(c).startswith("amount_spent")), None)
                if spend:
                    cfg["metric_col"] = spend
            return tpl, cfg
    return None
