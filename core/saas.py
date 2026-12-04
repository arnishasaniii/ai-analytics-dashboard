"""
Subscription metrics from one row per subscription (start date, optional
cancel date, monthly amount): MRR over time, new and churned MRR, churn rate.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

START_WORDS = ("start", "created", "signup", "sign_up", "subscribed", "joined", "activated")
END_WORDS = ("cancel", "churn", "ended", "end_date", "terminated", "unsubscribed")
AMOUNT_WORDS = ("mrr", "monthly", "amount", "price", "plan_amount", "fee")


def detect_subscription_columns(date_cols: list, numeric_cols: list) -> dict | None:
    """{"start", "end", "amount"} when the file looks like a subscription list, else None."""
    def find(cols, words, exclude=()):
        return next((c for w in words for c in cols if w in str(c).lower() and c not in exclude), None)
    end = find(date_cols, END_WORDS)
    start = find(date_cols, START_WORDS, exclude=(end,))
    amount = find(numeric_cols, AMOUNT_WORDS)
    if start and end and amount:
        return {"start": start, "end": end, "amount": amount}
    return None


@dataclass
class SubscriptionStats:
    table: pd.DataFrame          # index = month start; mrr, customers, new_mrr, churned_mrr, net_new_mrr, churn_pct
    partial_last: bool

    @property
    def complete(self) -> pd.DataFrame:
        return self.table.iloc[:-1] if self.partial_last else self.table


def subscription_stats(df: pd.DataFrame, start_col: str, end_col: str, amount_col: str) -> SubscriptionStats | None:
    d = df.dropna(subset=[start_col, amount_col])
    if len(d) < 5:
        return None
    start, end, amount = d[start_col], d[end_col], d[amount_col].astype(float)
    last = max(start.max(), end.max() if end.notna().any() else start.max())
    months = pd.date_range(start.min().to_period("M").start_time, last.to_period("M").start_time, freq="MS")
    rows = []
    for m in months:
        m_end = m + pd.offsets.MonthEnd(0) + pd.Timedelta(hours=23, minutes=59)
        active_start = (start < m) & (end.isna() | (end >= m))
        active_end = (start <= m_end) & (end.isna() | (end > m_end))
        new = (start >= m) & (start <= m_end)
        churned = (end >= m) & (end <= m_end) & (start < m)          # cancelled after at least a partial month
        n_start = int(active_start.sum())
        rows.append({"month": m, "mrr": float(amount[active_end].sum()), "customers": int(active_end.sum()),
                     "new_mrr": float(amount[new].sum()), "churned_mrr": float(amount[churned].sum()),
                     "churn_pct": (churned.sum() / n_start * 100) if n_start else np.nan})
    t = pd.DataFrame(rows).set_index("month")
    t["net_new_mrr"] = t["new_mrr"] - t["churned_mrr"]
    partial = last.normalize() < (months[-1] + pd.offsets.MonthEnd(0)).normalize()
    return SubscriptionStats(table=t, partial_last=bool(partial))


def recent_churn(stats: SubscriptionStats, months: int = 6) -> float | None:
    c = stats.complete["churn_pct"].dropna().tail(months)
    return float(c.mean()) if len(c) else None
