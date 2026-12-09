"""Text for the 'How these numbers add up' panel, shared by the dashboard, the PDF and the Excel report."""

from __future__ import annotations

from core.commerce import Reconciliation
from ui.i18n import t

SIGN = {"minus": "−", "plus": "+"}


def money(value: float, currency: str | None = None) -> str:
    text = f"{abs(value):,.2f}"
    if value < 0:
        text = "−" + text
    return f"{currency} {text}" if currency else text


def rows(rec: Reconciliation, metric_label: str) -> list:
    """[(label, amount text, kind)] in reading order."""
    out = []
    for line in rec.lines:
        if line.key == "net" and len(rec.lines) == 1:
            label = t("kpi_metric_sum", metric=metric_label.lower())
            label = label[:1].upper() + label[1:]
        elif line.key == "fees" and line.kind == "info":
            label = t("rc_fees_info")
        else:
            label = t("rc_" + line.key)
        amount = money(line.amount, rec.currency)
        if line.kind in SIGN:
            amount = f"{SIGN[line.kind]} {amount}"
        out.append((label, amount, line.kind))
    return out


def count(n: int, unit: str) -> str:
    """'1 order', '3 orders', '1 row', '12 rows'."""
    return t(f"rc_n_{unit}" + ("_one" if n == 1 else ""), n=f"{n:,}")


def excluded_text(rec: Reconciliation) -> str:
    items = []
    for ex in rec.excluded:
        n, unit = (ex.orders, "orders") if ex.orders is not None else (ex.rows, "rows")
        count_text = count(n, unit)
        worth = f", {money(ex.amount, rec.currency)}" if ex.amount is not None else ""
        items.append(f"{t('ex_' + ex.reason)} ({count_text}{worth})")
    return t("rc_left_out", items="; ".join(items)) if items else ""


def notes(rec: Reconciliation, whole_orders: bool = True) -> list:
    """Sentences under the table: what was left out, the check against the store's totals, rates."""
    out = []
    if rec.excluded:
        out.append(excluded_text(rec))
    diff = rec.difference
    if diff is not None:
        if abs(rec.difference_pct or 0) <= 0.5:
            out.append(t("rc_match", total=money(rec.store_total, rec.currency)))
        else:
            out.append(t("rc_diff", diff=money(diff, rec.currency), pct=f"{rec.difference_pct:+.1f}",
                         total=money(rec.store_total, rec.currency)))
    if not whole_orders:
        out.append(t("rc_partial"))
    d, r = rec.rate("discounts"), rec.rate("refunds")
    if d is not None and r is not None:
        out.append(t("rc_rates", d=f"{d:.1f}", r=f"{r:.1f}"))
    if rec.amount("refunds") is not None and rec.amount("gross") is not None and rec.orders:
        out.append(t("rc_refund_timing"))
    return out
