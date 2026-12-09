"""
Personal data minimisation.

Store exports carry customers' contact details (names, emails, phone numbers, street addresses). Most of
them are not used by any analysis. Columns the user has not mapped to a role are dropped as soon as the
mapping is confirmed, so they are never held, exported, shared or sent anywhere. Sample values from
personal columns are never sent to the AI, even when the user allows sample values.
"""

from __future__ import annotations

import re

import pandas as pd

_NAME_PATTERNS = re.compile(
    r"(^|_)(e_?mail|email_address|phone|mobile|telephone|tel|fax|"
    r"address|address_?[12]|street|house_number|"
    r"first_?name|last_?name|full_?name|surname|"
    r"billing_name|shipping_name|customer_name|buyer_name|recipient|contact_?name|"
    r"ip_address|birth_?date|date_of_birth|dob|ssn|tax_id|vat_number|iban)($|_)",
    re.IGNORECASE)
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
_PHONE = re.compile(r"^\+?[\d\s().-]{7,20}$")


def _looks_personal_values(s: pd.Series) -> bool:
    if not (pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s)):
        return False
    sample = s.dropna().astype(str).str.strip()
    sample = sample[sample.ne("") & sample.ne("(missing)")].head(200)
    if not len(sample):
        return False
    if sample.map(lambda v: bool(_EMAIL.match(v))).mean() > 0.8:
        return True
    if len(sample) < 3:
        return False
    digits = sample.str.count(r"\d")
    return bool((sample.map(lambda v: bool(_PHONE.match(v))) & (digits >= 7)).mean() > 0.8
                and sample.str.contains(r"[\s+()]").mean() > 0.5)   # IDs like 111-2223334-5556667 are not phones


def is_personal(name: str, s: pd.Series | None = None) -> bool:
    """A column that identifies or contacts a person, by its name or (for unnamed ones) its values."""
    if _NAME_PATTERNS.search(str(name)) or str(name).lower() in {"customer", "buyer", "client"}:
        return True
    return s is not None and _looks_personal_values(s)


def personal_columns(df: pd.DataFrame) -> list:
    return [c for c in df.columns if is_personal(c, df[c])]


def drop_unused_personal(df: pd.DataFrame, cfg) -> tuple:
    """(table without personal columns that no role uses, names of the dropped columns)."""
    used = {cfg.date_col, cfg.metric_col, cfg.category_col, cfg.segment_col, cfg.secondary_col,
            cfg.entity_col, cfg.quantity_col, cfg.order_col}
    dropped = [c for c in personal_columns(df) if c not in used]
    return (df.drop(columns=dropped) if dropped else df), dropped
