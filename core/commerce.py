"""
Store data at the right grain: orders, not rows.

An order export usually has one row per product line. Counting rows, or averaging per row, then gives
"orders" and "average order value" that are wrong. This module groups lines into orders, works out the
order-level KPIs, and builds the reconciliation that shows how the headline number is made up
(gross sales, discounts, refunds, net sales, shipping, taxes) and which rows were left out.

Definitions follow the platforms' own reports: net sales = gross sales - discounts - returns, with
shipping and taxes shown separately (WooCommerce Analytics uses the same definition).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from core.metrics import GRANULARITIES, PeriodSeries, aggregate_periods

_CURRENCY_COLS = ("currency", "currency_code", "converted_currency", "curr")
_CODE = re.compile(r"^[A-Za-z]{3}$")


# ------------------------------------------------------------------ currency

def currency_column(df: pd.DataFrame, template: str | None = None) -> str | None:
    """The column holding a 3-letter currency code per row, if there is one."""
    if template == "stripe_payments" and "converted_amount" in df.columns:
        return None                     # Stripe already converted everything to the account currency
    for col in _CURRENCY_COLS:
        if col in df.columns:
            values = df[col].dropna().astype(str).str.strip()
            if len(values) and values.map(lambda v: bool(_CODE.match(v))).mean() > 0.9:
                return col
    return None


def currencies(df: pd.DataFrame, col: str | None) -> list:
    """Currency codes, the most common first."""
    if not col or col not in df.columns:
        return []
    return df[col].dropna().astype(str).str.strip().str.upper().value_counts().index.tolist()


def only_currency(df: pd.DataFrame, col: str, code: str) -> pd.DataFrame:
    return df[df[col].astype(str).str.strip().str.upper() == code]


# ------------------------------------------------------------------ orders

def has_orders(df: pd.DataFrame, cfg) -> bool:
    """True when rows can be grouped into orders and the main metric is an amount that adds up."""
    return bool(cfg.order_col and cfg.order_col in df.columns and cfg.metric_col and cfg.agg == "sum"
                and df[cfg.order_col].notna().any())


def order_table(df: pd.DataFrame, cfg) -> pd.DataFrame:
    """One row per order: net (the metric), date (first line), customer, units, lines."""
    d = df.dropna(subset=[cfg.order_col])
    g = d.groupby(cfg.order_col, sort=False)
    out = pd.DataFrame({"net": g[cfg.metric_col].sum(), "lines": g.size()})
    if cfg.date_col and cfg.date_col in d.columns:
        out["date"] = g[cfg.date_col].min()
    if cfg.entity_col and cfg.entity_col in d.columns:
        out["customer"] = g[cfg.entity_col].first()
    if cfg.quantity_col and cfg.quantity_col in d.columns:
        out["units"] = g[cfg.quantity_col].sum()
    return out


def returning_flags(orders: pd.DataFrame) -> pd.Series:
    """True for an order whose customer already had an earlier order in the data."""
    if "customer" not in orders.columns:
        return pd.Series(dtype=bool)
    o = orders.dropna(subset=["customer"])
    if "date" in o.columns:
        o = o.sort_values("date", kind="stable")
    return o.groupby("customer").cumcount() > 0


def _periods_like(template: PeriodSeries, values: pd.Series) -> PeriodSeries:
    return PeriodSeries(values=values.reindex(template.values.index).astype(float), granularity=template.granularity,
                        partial_first=template.partial_first, partial_last=template.partial_last)


def order_series(df: pd.DataFrame, cfg, granularity: str) -> dict:
    """Per-period orders, average order value and returning-customer rate (periods match the metric's)."""
    if not (cfg.date_col and cfg.date_col in df.columns):
        return {}
    base = aggregate_periods(df, cfg.date_col, cfg.metric_col, granularity, "sum")
    if base is None:
        return {}
    orders = order_table(df, cfg).dropna(subset=["date"])
    if orders.empty:
        return {}
    period = orders["date"].dt.to_period(GRANULARITIES[granularity]).dt.start_time
    count = orders.groupby(period).size()
    net = orders.groupby(period)["net"].sum()
    out = {"orders": _periods_like(base, count.reindex(base.values.index, fill_value=0)),
           "aov": _periods_like(base, (net / count.replace(0, np.nan)))}
    flags = returning_flags(orders)
    if len(flags):
        rate = flags.groupby(period.reindex(flags.index)).mean() * 100
        out["returning"] = _periods_like(base, rate)
    return out


# ------------------------------------------------------------------ reconciliation

@dataclass
class Line:
    key: str            # gross, discounts, refunds, net, shipping, taxes, collected, fees, after_fees
    amount: float
    kind: str           # start | minus | result | plus | total | info


@dataclass
class Reconciliation:
    lines: list
    rows: int
    orders: int | None
    currency: str | None = None
    excluded: list = field(default_factory=list)          # core.templates.Exclusion
    store_total: float | None = None                      # what the store's own order totals add up to
    rebuilt_total: float | None = None                    # the same, rebuilt from the lines above

    def amount(self, key: str) -> float | None:
        return next((ln.amount for ln in self.lines if ln.key == key), None)

    @property
    def difference(self) -> float | None:
        if self.store_total is None or self.rebuilt_total is None:
            return None
        return self.store_total - self.rebuilt_total

    @property
    def difference_pct(self) -> float | None:
        d = self.difference
        return None if d is None or not self.store_total else d / self.store_total * 100

    def rate(self, key: str) -> float | None:
        """Discounts or refunds as a % of gross sales."""
        gross, part = self.amount("gross"), self.amount(key)
        return None if not gross or part is None else part / gross * 100


def _num(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce").fillna(0)


def _per_order(df: pd.DataFrame, order_col: str, col: str) -> float:
    """An order-level amount that the export writes on one line of the order: count it once per order."""
    return float(_num(df, col).groupby(df[order_col]).max().sum())


def reconcile(df: pd.DataFrame, cfg, template: str | None = None, excluded: list | None = None,
              whole_orders: bool = True) -> Reconciliation | None:
    """
    How the headline amount is made up. `whole_orders` is False when a product or segment filter keeps
    only some lines of an order; order-level totals (shipping, taxes, store total) are then left out.
    """
    if not (cfg.metric_col and cfg.agg == "sum" and cfg.metric_col in df.columns):
        return None
    order_col = cfg.order_col if cfg.order_col and cfg.order_col in df.columns else None
    n_orders = int(df[order_col].nunique()) if order_col else None
    cur_col = currency_column(df, template)
    codes = currencies(df, cur_col)
    rec = Reconciliation([], len(df), n_orders, codes[0] if len(codes) == 1 else None, list(excluded or []))
    net = float(_num(df, cfg.metric_col).sum())

    if template == "shopify_orders" and {"line_gross", "line_discount", "line_refund"} <= set(df.columns):
        rec.lines += [Line("gross", float(df["line_gross"].sum()), "start"),
                      Line("discounts", float(df["line_discount"].sum()), "minus"),
                      Line("refunds", float(df["line_refund"].sum()), "minus"),
                      Line("net", net, "result")]
        if whole_orders and order_col:
            shipping = _per_order(df, order_col, "shipping") if "shipping" in df.columns else None
            taxes = _per_order(df, order_col, "taxes") if "taxes" in df.columns else None
            if shipping is not None:
                rec.lines.append(Line("shipping", shipping, "plus"))
            if taxes is not None:
                rec.lines.append(Line("taxes", taxes, "plus"))
            if shipping is not None or taxes is not None:
                rec.lines.append(Line("collected", net + (shipping or 0) + (taxes or 0), "total"))
            if "total" in df.columns:
                # Shopify's Total is before refunds: subtotal (after discounts) + shipping + taxes
                rec.store_total = _per_order(df, order_col, "total")
                rec.rebuilt_total = net + rec.amount("refunds") + (shipping or 0) + (taxes or 0)
    elif template == "stripe_payments":
        gross_col, refund_col = (("converted_amount", "converted_amount_refunded") if "converted_amount" in df.columns
                                 else ("amount", "amount_refunded"))
        rec.lines += [Line("gross", float(_num(df, gross_col).sum()), "start"),
                      Line("refunds", float(_num(df, refund_col).sum()), "minus"),
                      Line("net", net, "result")]
        fee_col = next((c for c in ("converted_fee", "fee") if c in df.columns), None)
        if fee_col:
            rec.lines.append(Line("fees", float(_num(df, fee_col).abs().sum()), "info"))
    elif template == "paypal_activity" and "net" in df.columns:
        rec.lines.append(Line("net", net, "result"))
        if "fee" in df.columns:
            rec.lines += [Line("fees", float(_num(df, "fee").abs().sum()), "minus"),
                          Line("after_fees", float(_num(df, "net").sum()), "total")]
    else:
        rec.lines.append(Line("net", net, "result"))
    return rec
