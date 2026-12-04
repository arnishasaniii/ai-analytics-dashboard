"""
Known export layouts. When a file has a template's required columns (after
the column names are cleaned), the column mapping is pre-filled. The user
still confirms it. Column names follow each tool's standard CSV export.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Template:
    key: str
    name: str
    required: tuple
    config: dict = field(default_factory=dict)


TEMPLATES = [
    Template("shopify_orders", "Shopify orders export",
             required=("financial_status", "lineitem_name", "lineitem_quantity", "total", "created_at"),
             config={"date_col": "created_at", "metric_col": "total", "category_col": "lineitem_name",
                     "segment_col": "billing_country", "entity_col": "email", "order_col": "name"}),
    Template("stripe_payments", "Stripe payments export",
             required=("amount", "amount_refunded", "currency", "status", "created_utc"),
             config={"date_col": "created_utc", "metric_col": "amount", "category_col": "status",
                     "segment_col": "currency", "entity_col": "customer_email",
                     "secondary_col": "amount_refunded"}),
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
