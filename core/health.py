"""
Data health check: things in a file that are probably mistakes or gaps rather
than real business changes. Each issue says what was found, so the reader can
decide; nothing is changed automatically.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

ID_WORDS = ("id", "number", "no", "code", "invoice", "order", "ticket", "ref")


@dataclass
class Issue:
    key: str                  # date_gaps, thin_period, negatives, duplicate_ids, future_dates, zeros
    severity: str             # "warn" or "info"
    params: dict = field(default_factory=dict)


def _date_gaps(dates: pd.Series) -> Issue | None:
    """Missing days in daily data, missing weeks in weekly data."""
    per_day = dates.dt.normalize().value_counts()
    days = pd.Series(per_day.index).sort_values()
    if len(days) < 14 or per_day.median() < 5:
        return None                                   # a quiet day with no sales is normal for small volumes
    step = days.diff().dt.days.median()
    if step == 1:
        full = pd.date_range(days.iloc[0], days.iloc[-1], freq="D")
        unit = "days"
    elif 6 <= step <= 8:
        full = pd.date_range(days.iloc[0], days.iloc[-1], freq=pd.Timedelta(days=int(step)))
        days = days[days.isin(full)] if len(days[days.isin(full)]) > len(days) * 0.8 else days
        unit = "weeks"
    else:
        return None
    missing = full.difference(days)
    if unit == "days":
        # judge each empty day against the days around it: on a day that usually has 8+ rows an empty
        # day is very unlikely to be real (a growing shop's quiet early days are not flagged)
        filled = per_day.reindex(full, fill_value=0)
        local = filled.rolling(29, center=True, min_periods=7).median()
        missing = missing[local.reindex(missing).fillna(0).to_numpy() >= 8]
    if len(missing) == 0 or len(missing) > len(full) * 0.5:
        return None                                   # nothing missing, or simply sparse data
    examples = ", ".join(d.strftime("%d %b %Y") for d in missing[:3])
    return Issue("date_gaps", "warn", {"n": len(missing), "unit": unit, "examples": examples})


def _thin_periods(df: pd.DataFrame, date_col: str) -> Issue | None:
    """A complete week with far fewer rows than usual usually means data is missing."""
    d = df[date_col].dropna()
    if d.empty or (d.max() - d.min()).days < 8 * 7:
        return None
    counts = d.dt.to_period("W").value_counts().sort_index().iloc[1:-1]      # drop partial edges
    if len(counts) < 6:
        return None
    # compare each week with its neighbours, so steady growth is not flagged
    local = counts.rolling(9, center=True, min_periods=4).median()
    thin = counts[(counts < local * 0.25) & (local >= 20)]
    if thin.empty:
        return None
    first = thin.index[0].start_time.strftime("%d %b %Y")
    return Issue("thin_period", "warn", {"n": len(thin), "first": first, "rows": int(thin.iloc[0]),
                                         "typical": int(local[thin.index[0]])})


def _negatives(df: pd.DataFrame, cols: list) -> list:
    out = []
    for col in cols:
        if col and col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
            n = int((df[col] < 0).sum())
            if n:
                out.append(Issue("negatives", "info", {"col": col, "n": n}))
    return out


def _duplicate_ids(df: pd.DataFrame, text_cols: list, skip: tuple) -> list:
    """Columns that look like unique IDs (almost every value different) but have a few repeats."""
    out = []
    for col in text_cols:
        if col in skip or not any(w in str(col).lower().split("_") for w in ID_WORDS):
            continue
        s = df[col].dropna()
        if len(s) < 50:
            continue
        unique = s.nunique()
        if 0.97 <= unique / len(s) < 1:
            dup = s[s.duplicated(keep=False)]
            out.append(Issue("duplicate_ids", "warn", {"col": col, "n": int(dup.nunique()),
                                                        "examples": ", ".join(map(str, dup.unique()[:3]))}))
    return out


def _future(dates: pd.Series, today: pd.Timestamp) -> Issue | None:
    n = int((dates > today + pd.Timedelta(days=1)).sum())
    if not n:
        return None
    return Issue("future_dates", "info", {"n": n, "last": dates.max().strftime("%d %b %Y")})


def _zeros(df: pd.DataFrame, col: str | None) -> Issue | None:
    if not col or col not in df.columns or not pd.api.types.is_numeric_dtype(df[col]) or len(df) < 20:
        return None
    share = float((df[col] == 0).mean() * 100)
    return Issue("zeros", "info", {"col": col, "pct": f"{share:.0f}"}) if share >= 30 else None


def check(df: pd.DataFrame, cfg, text_cols: list, today: pd.Timestamp | None = None) -> list:
    """Run every check; warnings first."""
    today = today or pd.Timestamp.today().normalize()
    issues = []
    if cfg.date_col and cfg.date_col in df.columns:
        dates = df[cfg.date_col].dropna()
        if not dates.empty:
            issues += [i for i in (_date_gaps(dates), _thin_periods(df, cfg.date_col), _future(dates, today)) if i]
    issues += _negatives(df, list(dict.fromkeys([cfg.quantity_col, cfg.metric_col])))
    # order and ticket IDs repeat on purpose (one row per line item), so they are not checked
    issues += _duplicate_ids(df, text_cols, skip=(cfg.order_col, cfg.entity_col, cfg.category_col, cfg.segment_col))
    zero = _zeros(df, cfg.metric_col)
    if zero:
        issues.append(zero)
    return sorted(issues, key=lambda i: i.severity != "warn")
