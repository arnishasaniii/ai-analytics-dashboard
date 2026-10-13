"""
Data cleaning that reports exactly what it did.

Rules:
- numeric NaN stays NaN (never silently filled with 0)
- missing text is labelled "(missing)" so it stays visible in groupings
- every change is recorded in a CleaningReport shown in the UI
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from core.detection import (dedupe_names, detect_date_columns, map_to_canonical,
                            standardize_column_name, _parse_dates)

MISSING_TEXT = "(missing)"
_NUMBER_TEXT = re.compile(r"^\s*[-+]?(€|\$|£)?\s*\d{1,3}([,\s]\d{3})*(\.\d+)?\s*(%|€)?\s*$|^\s*[-+]?\d+(\.\d+)?\s*$")


@dataclass
class CleaningReport:
    rows_in: int = 0
    cols_in: int = 0
    rows_out: int = 0
    cols_out: int = 0
    standardized_names: dict = field(default_factory=dict)   # original -> standardized (only when changed)
    alias_renames: dict = field(default_factory=dict)        # standardized -> canonical (FMCG mode)
    empty_columns_dropped: list = field(default_factory=list)
    empty_rows_dropped: int = 0
    duplicates_removed: int = 0
    date_columns_converted: list = field(default_factory=list)
    numeric_columns_converted: list = field(default_factory=list)
    unparseable_dates: dict = field(default_factory=dict)    # col -> values that became NaT
    missing_by_column: dict = field(default_factory=dict)    # col -> missing count (after cleaning)

    @property
    def has_changes(self) -> bool:
        return any([self.alias_renames, self.empty_columns_dropped, self.empty_rows_dropped,
                    self.duplicates_removed, self.date_columns_converted,
                    self.numeric_columns_converted, self.missing_by_column])


def _looks_numeric(series: pd.Series, threshold: float = 0.95) -> bool:
    values = series.dropna().astype(str).str.strip()
    values = values[values != ""]
    if values.empty:
        return False
    if values.str.match(r"^0\d").mean() > 0.2:      # leading zeros: IDs / postcodes, keep as text
        return False
    return values.str.match(_NUMBER_TEXT).mean() >= threshold


def _to_number(series: pd.Series) -> pd.Series:
    cleaned = (series.astype("string").str.strip()
               .str.replace(r"[€$£%\s]", "", regex=True)
               .str.replace(",", "", regex=False))
    return pd.to_numeric(cleaned, errors="coerce")


def clean_data(raw: pd.DataFrame, fmcg_mode: bool = False) -> tuple[pd.DataFrame, CleaningReport]:
    report = CleaningReport(rows_in=len(raw), cols_in=raw.shape[1])
    df = raw.copy()

    new_names = dedupe_names([standardize_column_name(c) for c in df.columns])
    report.standardized_names = {str(o): n for o, n in zip(raw.columns, new_names) if str(o) != n}
    df.columns = new_names

    # text: trim, and treat blank strings as missing
    for col in df.columns:
        if pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col]):
            s = df[col].astype("string").str.strip()
            df[col] = s.mask(s == "").astype(object)

    empty_cols = [c for c in df.columns if df[c].isna().all()]
    report.empty_columns_dropped = empty_cols
    df = df.drop(columns=empty_cols)
    before = len(df)
    df = df.dropna(axis=0, how="all")
    report.empty_rows_dropped = before - len(df)

    if fmcg_mode:
        mapping = map_to_canonical(list(df.columns))
        report.alias_renames = mapping
        df = df.rename(columns=mapping)

    for col in detect_date_columns(df):
        parsed = _parse_dates(df[col])
        bad = df[col].notna() & parsed.isna()
        if bad.any():
            report.unparseable_dates[col] = df.loc[bad, col].astype(str).unique()[:5].tolist()
        df[col] = parsed
        report.date_columns_converted.append(col)

    for col in df.columns:
        if (pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col])) and _looks_numeric(df[col]):
            df[col] = _to_number(df[col])
            report.numeric_columns_converted.append(col)

    before = len(df)
    df = df.drop_duplicates()
    report.duplicates_removed = before - len(df)

    missing = df.isna().sum()
    report.missing_by_column = {c: int(n) for c, n in missing.items() if n > 0}

    for col in df.columns:
        if pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col]):
            df[col] = df[col].fillna(MISSING_TEXT).astype(str)

    df = df.reset_index(drop=True)
    report.rows_out, report.cols_out = df.shape
    return df, report
