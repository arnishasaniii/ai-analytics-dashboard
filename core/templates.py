"""
Known export layouts. When a file has a template's required columns (after
the column names are cleaned), the column mapping is pre-filled. The user
still confirms it. Column names follow each tool's standard CSV export.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

from core.cleaning import MISSING_TEXT


@dataclass(frozen=True)
class Template:
    key: str
    name: str
    required: tuple
    config: dict = field(default_factory=dict)
    # Optional clean-up for the layout's quirks, run on the cleaned table before analysis. It sees the
    # table when `trigger` columns (default: `required`) exist, gets a list to record the rows it leaves
    # out (`_leave_out`), and must return a table.
    prepare: Callable | None = None
    trigger: tuple = ()
    note: str = ""


def _num(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce").fillna(0) if col in df.columns else pd.Series(0.0, index=df.index)


def _leave_out(df: pd.DataFrame, mask: pd.Series, reason: str, log: list | None) -> pd.DataFrame:
    """Drop the rows in `mask`, recording them under `reason` so the app can show what was left out."""
    mask = mask.reindex(df.index, fill_value=False).astype(bool)
    if log is not None and mask.any():
        log.append((reason, df[mask]))
    return df[~mask]


def _status_in(df: pd.DataFrame, col: str, values: set) -> pd.Series:
    if col not in df.columns:
        return pd.Series(False, index=df.index)
    return df[col].astype(str).str.strip().str.lower().isin(values)


def _spread(order_amount: pd.Series, weights: pd.Series, orders: pd.Series) -> pd.Series:
    """Spread one amount per order over the order's lines in proportion to `weights`."""
    total = weights.groupby(orders).transform("sum")
    share = (weights / total.replace(0, pd.NA)).astype(float).fillna(0)
    return order_amount.reindex(orders.values).to_numpy() * share


SHOPIFY_ORDER_MONEY = ("subtotal", "shipping", "taxes", "total", "discount_amount", "refunded_amount")


def _prepare_shopify(df: pd.DataFrame, log: list | None = None) -> pd.DataFrame:
    """
    Shopify writes one row per product line, but fills order-level fields (status, country, totals)
    only on an order's first line. Copy the descriptive ones down, and give each line its own revenue:
    price × quantity, minus its share of the order's discounts and of any partial refund, so the lines of
    an order add up to its net sales and revenue by product and by country is right.
    """
    df = df.copy()
    fill = [c for c in ("email", "financial_status", "fulfillment_status", "currency", "billing_country",
                        "shipping_country", "source", "discount_code", "created_at", "paid_at")
            if c in df.columns]
    has_order = "name" in df.columns
    if fill and has_order:
        text = [c for c in fill if not pd.api.types.is_datetime64_any_dtype(df[c])]
        for c in text:      # cleaning has already labelled the blanks "(missing)": make them gaps again
            df[c] = df[c].astype(object).where(df[c].astype(str) != MISSING_TEXT)
        df[fill] = df.groupby("name", sort=False)[fill].ffill()
        for c in text:
            df[c] = df[c].fillna(MISSING_TEXT).astype(str)
    df["line_gross"] = (_num(df, "lineitem_price") * _num(df, "lineitem_quantity")).round(2)
    line_disc = _num(df, "lineitem_discount")
    df["line_discount"] = line_disc
    df["line_refund"] = 0.0
    if has_order:
        orders = df["name"]
        first = ~orders.duplicated()
        # order-level amounts are on the first line only: one value per order, never summed over lines
        per_order = {c: _num(df, c).where(first, 0).groupby(orders).sum()
                     for c in ("discount_amount", "refunded_amount") if c in df.columns}
        if "discount_amount" in per_order:
            extra = (per_order["discount_amount"] - line_disc.groupby(orders).sum()).clip(lower=0)
            df["line_discount"] = line_disc + _spread(extra, df["line_gross"] - line_disc, orders)
        if "refunded_amount" in per_order:
            after_disc = df["line_gross"] - df["line_discount"]
            refund = per_order["refunded_amount"].clip(upper=after_disc.groupby(orders).sum())
            df["line_refund"] = _spread(refund, after_disc, orders)
    df["net_sales"] = (df["line_gross"] - df["line_discount"] - df["line_refund"]).round(2)
    df = _leave_out(df, _status_in(df, "financial_status", {"voided"}), "voided", log)
    return _leave_out(df, _status_in(df, "financial_status", {"refunded"}), "refunded_in_full", log)


def _prepare_stripe(df: pd.DataFrame, log: list | None = None) -> pd.DataFrame:
    """Keep successful payments only, and count what was kept after refunds, in the account currency."""
    df = df.rename(columns={"created_date_utc": "created_utc"})
    paid = df["status"].astype(str).str.strip().str.lower().isin({"paid", "succeeded", "refunded"})
    df = _leave_out(df, ~paid, "failed_payment", log)
    if "captured" in df.columns:
        captured = df["captured"].astype(str).str.strip().str.lower().isin({"true", "1", "yes"})
        df = _leave_out(df, ~captured, "not_captured", log)
    df = df.copy()
    gross, refunded = (("converted_amount", "converted_amount_refunded") if "converted_amount" in df.columns
                       else ("amount", "amount_refunded"))
    df["net_amount"] = (_num(df, gross) - _num(df, refunded)).round(2)
    return df


def _prepare_paypal(df: pd.DataFrame, log: list | None = None) -> pd.DataFrame:
    """Completed incoming payments only: no withdrawals, transfers, fees or currency conversions."""
    moving = df["type"].astype(str).str.contains("withdrawal|transfer|conversion|deposit|hold", case=False)
    df = _leave_out(df, moving, "not_a_sale", log)
    df = _leave_out(df, _num(df, "gross") <= 0, "outgoing_or_zero", log)
    done = df["status"].astype(str).str.strip().str.lower().eq("completed")
    return _leave_out(df, ~done, "not_completed", log).copy()


def _prepare_amazon(df: pd.DataFrame, log: list | None = None) -> pd.DataFrame:
    return _leave_out(df, _status_in(df, "order_status", {"cancelled", "canceled"}), "cancelled", log).copy()


TEMPLATES = [
    Template("shopify_orders", "Shopify orders export",
             required=("financial_status", "lineitem_name", "lineitem_quantity", "total", "created_at"),
             config={"date_col": "created_at", "metric_col": "net_sales", "category_col": "lineitem_name",
                     "segment_col": "billing_country", "entity_col": "email", "order_col": "name",
                     "quantity_col": "lineitem_quantity"},
             prepare=_prepare_shopify,
             note="Net sales per product line: price × quantity minus its share of the order's discounts and "
                  "partial refunds (shipping and tax not included). Voided and fully refunded orders are left "
                  "out; see \"How these numbers add up\" on the overview."),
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


@dataclass
class Exclusion:
    reason: str          # voided, refunded_in_full, cancelled, failed_payment, not_captured, ...
    rows: int
    orders: int | None   # distinct orders, when the layout has an order ID
    amount: float | None # what those rows were worth (the layout's main amount)
    currency: str | None = None   # set when the file has several currencies: one Exclusion per currency


@dataclass
class PrepReport:
    template: str | None = None
    rows_in: int = 0
    rows_out: int = 0
    excluded: list = field(default_factory=list)     # [Exclusion]


_AMOUNT_COLS = ("line_gross", "amount", "gross", "item_price", "net_sales", "total")


def _summarise(tpl: Template, reason: str, removed: pd.DataFrame, cur_col: str | None) -> list:
    """One Exclusion, or one per currency so amounts in different currencies are never added up."""
    order_col = tpl.config.get("order_col")
    amount_col = next((c for c in _AMOUNT_COLS if c in removed.columns), None)

    def one(part: pd.DataFrame, code: str | None) -> Exclusion:
        orders = int(part[order_col].nunique()) if order_col and order_col in part.columns else None
        amount = float(_num(part, amount_col).sum()) if amount_col else None
        return Exclusion(reason, len(part), orders, amount, code)

    if cur_col and cur_col in removed.columns:
        codes = removed[cur_col].astype(str).str.strip().str.upper()
        return [one(removed[codes == c], c) for c in codes.unique()]
    return [one(removed, None)]


def prepare_export_report(df: pd.DataFrame) -> tuple:
    """
    Apply the clean-up of the first recognised layout (if it has one) and report the rows it left out.
    Never fails: on any error the table is returned unchanged, and the column mapping works as before.
    """
    cols = set(df.columns)
    for tpl in TEMPLATES:
        if all(c in cols for c in (tpl.trigger or tpl.required)):
            report = PrepReport(tpl.key, len(df), len(df))
            if tpl.prepare is None:
                return df, report
            log: list = []
            try:
                out = tpl.prepare(df, log)
            except Exception:
                return df, PrepReport(None, len(df), len(df))
            if not len(out):
                return df, PrepReport(None, len(df), len(df))
            report.rows_out = len(out)
            from core.commerce import currencies, currency_column
            cur_col = currency_column(df, tpl.key)
            cur_col = cur_col if len(currencies(df, cur_col)) > 1 else None
            report.excluded = [ex for reason, removed in log for ex in _summarise(tpl, reason, removed, cur_col)]
            return out.reset_index(drop=True), report
    return df, PrepReport(None, len(df), len(df))


def prepare_export(df: pd.DataFrame) -> pd.DataFrame:
    """The cleaned-up table only (see `prepare_export_report`)."""
    return prepare_export_report(df)[0]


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
