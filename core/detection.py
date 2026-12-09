"""Column-type detection: which columns are dates, and FMCG alias mapping."""

from __future__ import annotations

import re
import warnings

import pandas as pd

DATE_PARSE_THRESHOLD = 0.8
DATE_NAME_HINTS = ("date", "period", "month", "week", "day", "time", "timestamp")
_NUMERIC_TEXT = re.compile(r"^\s*[-+]?[\d.,\s]+\s*$")

COLUMN_ALIASES = {
    "volume": ["volume", "units", "unit_sales", "qty", "quantity", "cases", "volume_units"],
    "revenue": ["revenue", "sales", "sales_value", "net_revenue", "turnover", "value", "amount",
                "revenue_eur", "revenue_euro", "sales_eur"],
    "account_name": [
        "account_name", "account", "retailer", "retail_partner", "customer",
        "customer_name", "store", "outlet", "partner_name", "key_account",
    ],
    "date": ["date", "period", "transaction_date", "order_date", "week", "month", "day"],
    "stock": ["stock", "stock_allocation", "inventory", "allocated_stock", "stock_qty"],
    "campaign": ["campaign", "campaign_name", "promo", "promotion", "campaign_id"],
}


def standardize_column_name(col) -> str:
    col = str(col).strip().lower()
    col = re.sub(r"[^\w]+", "_", col)
    col = re.sub(r"_+", "_", col)
    return col.strip("_") or "column"


def dedupe_names(names) -> list:
    """Make column names unique: revenue, revenue_2, revenue_3 …"""
    seen, out = {}, []
    for name in names:
        if name in seen:
            seen[name] += 1
            candidate = f"{name}_{seen[name]}"
            while candidate in seen:
                seen[name] += 1
                candidate = f"{name}_{seen[name]}"
            seen[candidate] = 1
            out.append(candidate)
        else:
            seen[name] = 1
            out.append(name)
    return out


def map_to_canonical(columns) -> dict:
    """
    Map alias column names to canonical FMCG names without ever creating a
    duplicate: a canonical name that already exists is left alone, and each
    canonical name is used at most once.
    """
    existing = set(columns)
    mapping = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        if canonical in existing:
            continue
        for col in columns:
            if col in aliases and col not in mapping and col != canonical:
                mapping[col] = canonical
                existing.add(canonical)
                break
    return mapping


_TZ_SUFFIX = re.compile(r"(?:\s*(?:Z|UTC|GMT)|\s*[+-]\d{2}:?\d{2})$", re.IGNORECASE)


def _parse_dates(values: pd.Series) -> pd.Series:
    """
    Parse text as dates, keeping each value's local clock time. Exports such as Shopify's write a UTC
    offset that changes with daylight saving (-0500 / -0400); the offset is dropped rather than
    converting to UTC, so an order placed at 23:30 local time stays on its own day.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            parsed = pd.to_datetime(values, errors="coerce", format="mixed")
        except (ValueError, TypeError):      # mixed offsets in one column
            text = values.astype(str).str.strip().str.replace("T", " ", n=1, regex=False)
            parsed = pd.to_datetime(text.str.replace(_TZ_SUFFIX, "", regex=True), errors="coerce", format="mixed")
        if isinstance(parsed.dtype, pd.DatetimeTZDtype):
            parsed = parsed.dt.tz_localize(None)
        return parsed


def date_parse_rate(series: pd.Series, sample_size: int = 200) -> float:
    """Share of non-null text values that parse as dates (pure numbers never count)."""
    values = series.dropna().astype(str).str.strip()
    values = values[values != ""]
    if values.empty:
        return 0.0
    if len(values) > sample_size:
        values = values.sample(sample_size, random_state=0)
    numeric_like = values.str.fullmatch(_NUMERIC_TEXT.pattern)
    parsed = _parse_dates(values[~numeric_like])
    return float(parsed.notna().sum()) / len(values)


def detect_date_columns(df: pd.DataFrame, threshold: float = DATE_PARSE_THRESHOLD) -> list:
    """
    Text columns where at least `threshold` of non-null values parse as dates.
    Numeric columns are never candidates. A date-like name only moves a column
    up the list; it never lets a column through on its own.
    """
    scored = []
    for col in df.columns:
        s = df[col]
        if not (pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s)):
            continue
        rate = date_parse_rate(s)
        if rate >= threshold:
            hint = any(k in str(col).lower() for k in DATE_NAME_HINTS)
            scored.append((not hint, -rate, col))
    return [col for *_, col in sorted(scored, key=lambda t: (t[0], t[1]))]


def existing_date_columns(df: pd.DataFrame) -> list:
    return [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])]


def find_first_match(df: pd.DataFrame, canonical_name: str, fallback_keywords) -> str | None:
    if canonical_name in df.columns:
        return canonical_name
    for col in df.columns:
        if any(k in col for k in fallback_keywords):
            return col
    return None


def guess_category_columns(df: pd.DataFrame, text_cols, max_unique: int = 50) -> list:
    """Text columns that make good groupings: 2..max_unique distinct values, ID-like columns last."""
    good, rest = [], []
    for col in text_cols:
        n = df[col].nunique(dropna=True)
        filled = max(int(df[col].notna().sum()), 1)
        is_grouping = 2 <= n <= max_unique and n / filled <= 0.5   # mostly-unique columns are IDs/names
        (good if is_grouping else rest).append((n, col))
    return [c for _, c in good] + [c for _, c in sorted(rest)]


def looks_like_fmcg(columns) -> bool:
    """True when at least two commercial concepts (besides date) are recognisable by name."""
    names = {standardize_column_name(c) for c in columns}
    hits = {canonical for canonical, aliases in COLUMN_ALIASES.items()
            if canonical != "date" and (canonical in names or names & set(aliases))}
    return len(hits) >= 2


ENTITY_HINTS = ("customer", "client", "user", "member", "buyer", "account_id", "patient", "student")
QUANTITY_HINTS = ("quantity", "qty", "units", "volume", "cases", "pieces", "pcs")


def guess_entity_column(df: pd.DataFrame, text_cols) -> str | None:
    """A customer/user id: name hint plus many distinct values that repeat (people come back)."""
    for col in text_cols:
        name = str(col).lower()
        if any(h in name for h in ENTITY_HINTS):
            n = df[col].nunique()
            if 10 <= n < len(df):
                return col
    return None


def guess_quantity_column(df: pd.DataFrame, numeric_cols, exclude=()) -> str | None:
    for col in numeric_cols:
        if col in exclude:
            continue
        if any(h in str(col).lower() for h in QUANTITY_HINTS):
            return col
    return None
