"""
User data fixes, applied as a list of small operations on top of the cleaned
data. The original upload is never modified, so every step can be undone.

Operation dicts:
  {"op": "rename",  "col": c, "to": new_name}
  {"op": "retype",  "col": c, "to": "number" | "date" | "text"}
  {"op": "fill",    "col": c, "how": "zero" | "mean" | "median" | "value" | "drop_rows", "value": ...}
  {"op": "drop",    "col": c}
  {"op": "join",    "file": file_id, "left_on": c, "right_on": c2, "label": name}
"""

from __future__ import annotations

import pandas as pd

from core.cleaning import MISSING_TEXT
from core.detection import standardize_column_name


class TransformError(ValueError):
    def __init__(self, code: str, **params):
        super().__init__(code)
        self.code = code
        self.params = params


def _is_missing(s: pd.Series) -> pd.Series:
    if pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s):
        return s.isna() | (s.astype("string") == MISSING_TEXT)
    return s.isna()


def _to_number(s: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(s):
        return s
    text = s.astype("string").str.strip().mask(lambda x: x == MISSING_TEXT)
    text = text.str.replace(r"[€$£%\s]", "", regex=True)
    # "1.234,56" (European) -> "1234.56"; "1,234.56" -> "1234.56"
    eu = text.str.contains(r"\d\.\d{3},\d", na=False)
    text = text.where(~eu, text.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    text = text.str.replace(",", "", regex=False)
    return pd.to_numeric(text, errors="coerce")


def apply_op(df: pd.DataFrame, op: dict, files: dict | None = None) -> pd.DataFrame:
    kind = op.get("op")
    col = op.get("col")
    if kind != "join" and col not in df.columns:
        raise TransformError("missing_column", col=col)
    out = df.copy()

    if kind == "rename":
        new = standardize_column_name(op.get("to", ""))
        if not new:
            raise TransformError("bad_name")
        if new in out.columns and new != col:
            raise TransformError("name_taken", col=new)
        return out.rename(columns={col: new})

    if kind == "retype":
        to = op.get("to")
        if to == "number":
            out[col] = _to_number(out[col])
        elif to == "date":
            text = out[col].astype("string").mask(lambda x: x == MISSING_TEXT)
            out[col] = pd.to_datetime(text, errors="coerce", format="mixed", dayfirst=bool(op.get("dayfirst")))
        elif to == "text":
            out[col] = out[col].astype("string").fillna(MISSING_TEXT).astype(str)
        else:
            raise TransformError("bad_type")
        return out

    if kind == "fill":
        how = op.get("how")
        missing = _is_missing(out[col])
        if how == "drop_rows":
            return out[~missing].reset_index(drop=True)
        if how in ("zero", "mean", "median"):
            if not pd.api.types.is_numeric_dtype(out[col]):
                raise TransformError("needs_number", col=col)
            value = 0 if how == "zero" else getattr(out[col], how)()
            out[col] = out[col].fillna(value)
            return out
        if how == "value":
            value = op.get("value", "")
            if pd.api.types.is_numeric_dtype(out[col]):
                try:
                    value = float(value)
                except (TypeError, ValueError) as e:
                    raise TransformError("needs_number", col=col) from e
                out[col] = out[col].fillna(value)
            else:
                out[col] = out[col].mask(missing, str(value))
            return out
        raise TransformError("bad_fill")

    if kind == "drop":
        return out.drop(columns=[col])

    if kind == "join":
        right = (files or {}).get(op.get("file"))
        if right is None:
            raise TransformError("join_file_missing")
        left_on, right_on = op.get("left_on"), op.get("right_on")
        if left_on not in out.columns or right_on not in right.columns:
            raise TransformError("missing_column", col=left_on if left_on not in out.columns else right_on)
        return join_lookup(out, right, left_on, right_on)[0]

    raise TransformError("bad_op")


def _key(s: pd.Series) -> pd.Series:
    return s.astype("string").str.strip().str.casefold()


def join_lookup(left: pd.DataFrame, right: pd.DataFrame, left_on: str, right_on: str) -> tuple:
    """
    Left join that can never multiply rows: duplicate keys on the right keep their
    first row. Returns (joined frame, stats dict).
    """
    r = right.copy()
    r["__key"] = _key(r[right_on])
    duplicates = int(r["__key"].duplicated().sum())
    r = r.drop_duplicates("__key").drop(columns=[right_on])
    clash = [c for c in r.columns if c in left.columns and c != "__key"]
    r = r.rename(columns={c: f"{c}_2" for c in clash})
    lft = left.copy()
    lft["__key"] = _key(lft[left_on])
    joined = lft.merge(r, on="__key", how="left").drop(columns="__key")
    new_cols = [c for c in r.columns if c != "__key"]
    matched = float(lft["__key"].isin(set(r["__key"])).mean() * 100) if len(lft) else 0.0
    for c in new_cols:
        if pd.api.types.is_object_dtype(joined[c]) or pd.api.types.is_string_dtype(joined[c]):
            joined[c] = joined[c].astype("string").fillna(MISSING_TEXT).astype(str)
    return joined, {"matched_pct": matched, "right_duplicates": duplicates, "new_columns": new_cols}


def apply_ops(df: pd.DataFrame, ops: list, files: dict | None = None) -> pd.DataFrame:
    for op in ops:
        df = apply_op(df, op, files)
    return df


def rename_map(ops: list) -> dict:
    """old -> new names produced by rename ops (to keep the column mapping in step)."""
    out = {}
    for op in ops:
        if op.get("op") == "rename":
            new = standardize_column_name(op.get("to", ""))
            for k, v in list(out.items()):
                if v == op["col"]:
                    out[k] = new
            out.setdefault(op["col"], new)
    return out
