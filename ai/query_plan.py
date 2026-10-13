"""
Structured query plans for "Ask Your Data".

The LLM never writes code. It returns a small JSON plan, which is validated
against the real dataframe schema and then executed here with plain pandas.
Anything the plan language can't express comes back as a clear "can't answer"
message instead of being improvised.

Plan shape (every key optional except `metrics` or `count_rows`):

{
  "answerable": true,
  "reason": "only used when answerable is false",
  "filters":   [{"column": "region", "op": "in", "value": ["North", "South"]}],
  "time_bucket": {"column": "date", "freq": "month"},
  "groupby":   ["region"],
  "metrics":   [{"column": "revenue", "agg": "sum"}],
  "post":      "share_of_total" | "pct_change" | "cumulative" | null,
  "sort":      {"by": "revenue_sum", "ascending": false},
  "top_n":     5
}
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

FILTER_OPS = {"==", "!=", ">", ">=", "<", "<=", "in", "not_in", "contains", "between", "is_null", "not_null"}
AGGREGATIONS = {"sum", "mean", "median", "min", "max", "count", "nunique", "std"}
FREQS = {"day": "D", "week": "W-MON", "month": "MS", "quarter": "QS", "year": "YS"}
POST_OPS = {"share_of_total", "pct_change", "cumulative"}
MAX_GROUPBY = 3
MAX_METRICS = 5
MAX_FILTERS = 10
MAX_TOP_N = 500


class PlanError(ValueError):
    """Raised when a plan is malformed or references something that doesn't exist."""


@dataclass
class PlanResult:
    result: object                       # DataFrame, Series or scalar
    steps: list = field(default_factory=list)   # human-readable calculation steps
    rows_used: int = 0


def parse_plan(text: str) -> dict:
    """Extract the first JSON object from an LLM response."""
    if not text:
        raise PlanError("The AI returned an empty response.")
    cleaned = re.sub(r"```(?:json)?", "", text).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise PlanError("The AI response did not contain a query plan.")
    try:
        plan = json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError as e:
        raise PlanError(f"The AI returned an invalid query plan ({e.msg}).") from e
    if not isinstance(plan, dict):
        raise PlanError("The query plan must be a JSON object.")
    return plan


def _require_column(df: pd.DataFrame, col, context: str) -> str:
    if not isinstance(col, str) or col not in df.columns:
        raise PlanError(f"{context}: column '{col}' does not exist in this dataset.")
    return col


def validate_plan(plan: dict, df: pd.DataFrame) -> dict:
    """Return a normalised copy of the plan or raise PlanError."""
    if not isinstance(plan, dict):
        raise PlanError("The query plan must be a JSON object.")
    if plan.get("answerable") is False:
        return {"answerable": False, "reason": str(plan.get("reason") or "")[:300]}

    out = {"answerable": True}

    filters = plan.get("filters") or []
    if not isinstance(filters, list) or len(filters) > MAX_FILTERS:
        raise PlanError("Filters must be a list of at most 10 conditions.")
    out["filters"] = []
    for f in filters:
        if not isinstance(f, dict):
            raise PlanError("Each filter must be an object.")
        col = _require_column(df, f.get("column"), "Filter")
        op = f.get("op")
        if op not in FILTER_OPS:
            raise PlanError(f"Filter operator '{op}' is not supported.")
        value = f.get("value")
        if op in {"in", "not_in"} and not isinstance(value, list):
            value = [value]
        if op == "between" and (not isinstance(value, list) or len(value) != 2):
            raise PlanError("A 'between' filter needs a [low, high] pair.")
        out["filters"].append({"column": col, "op": op, "value": value})

    tb = plan.get("time_bucket")
    if tb:
        if not isinstance(tb, dict):
            raise PlanError("time_bucket must be an object.")
        col = _require_column(df, tb.get("column"), "Time bucket")
        if not pd.api.types.is_datetime64_any_dtype(df[col]):
            raise PlanError(f"Column '{col}' is not a date column.")
        freq = str(tb.get("freq", "")).lower()
        if freq not in FREQS:
            raise PlanError(f"Time bucket '{freq}' is not supported (use day, week, month, quarter or year).")
        out["time_bucket"] = {"column": col, "freq": freq}

    groupby = plan.get("groupby") or []
    if isinstance(groupby, str):
        groupby = [groupby]
    if not isinstance(groupby, list) or len(groupby) > MAX_GROUPBY:
        raise PlanError("Group by at most 3 columns.")
    out["groupby"] = [_require_column(df, g, "Group by") for g in groupby]
    if "time_bucket" in out:
        # the bucketed date is already a grouping key; grouping on it again would duplicate it
        out["groupby"] = [g for g in out["groupby"] if g != out["time_bucket"]["column"]]
    out["groupby"] = list(dict.fromkeys(out["groupby"]))

    metrics = plan.get("metrics") or []
    if not isinstance(metrics, list) or len(metrics) > MAX_METRICS:
        raise PlanError("Metrics must be a list of at most 5 aggregations.")
    out["metrics"] = []
    for m in metrics:
        if not isinstance(m, dict):
            raise PlanError("Each metric must be an object.")
        agg = m.get("agg")
        if agg not in AGGREGATIONS:
            raise PlanError(f"Aggregation '{agg}' is not supported.")
        col = m.get("column")
        if agg == "count" and col in (None, "*", ""):
            col = "*"
        else:
            col = _require_column(df, col, "Metric")
            if agg not in {"count", "nunique", "min", "max"} and not pd.api.types.is_numeric_dtype(df[col]):
                raise PlanError(f"Can't compute {agg} of '{col}' — it isn't numeric.")
        out["metrics"].append({"column": col, "agg": agg})
    if not out["metrics"]:
        out["metrics"] = [{"column": "*", "agg": "count"}]

    post = plan.get("post")
    if post not in (None, "", *POST_OPS):
        raise PlanError(f"Post-processing '{post}' is not supported.")
    out["post"] = post or None
    if out["post"] == "pct_change" and "time_bucket" not in out:
        raise PlanError("Period-over-period change needs a time bucket.")

    sort = plan.get("sort")
    if sort:
        if not isinstance(sort, dict) or not isinstance(sort.get("by"), str):
            raise PlanError("sort must look like {\"by\": <column>, \"ascending\": false}.")
        out["sort"] = {"by": sort["by"], "ascending": bool(sort.get("ascending", False))}

    top_n = plan.get("top_n")
    if top_n is not None:
        try:
            top_n = int(top_n)
        except (TypeError, ValueError) as e:
            raise PlanError("top_n must be a whole number.") from e
        if not 1 <= top_n <= MAX_TOP_N:
            raise PlanError(f"top_n must be between 1 and {MAX_TOP_N}.")
    out["top_n"] = top_n
    return out


def _coerce(series: pd.Series, value):
    """Convert a JSON value to something comparable with the column."""
    if value is None:
        return None
    if pd.api.types.is_datetime64_any_dtype(series):
        ts = pd.to_datetime(value, errors="coerce")
        if pd.isna(ts):
            raise PlanError(f"'{value}' is not a valid date.")
        return ts
    if pd.api.types.is_numeric_dtype(series):
        try:
            return float(value)
        except (TypeError, ValueError) as e:
            raise PlanError(f"'{value}' is not a number.") from e
    return str(value)


def _text_key(series: pd.Series) -> pd.Series:
    return series.astype("string").str.strip().str.casefold()


def _apply_filter(df: pd.DataFrame, f: dict) -> pd.Series:
    s = df[f["column"]]
    op, value = f["op"], f["value"]
    is_text = not (pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s))

    if op == "is_null":
        return s.isna()
    if op == "not_null":
        return s.notna()
    if op == "contains":
        return s.astype("string").str.contains(str(value), case=False, regex=False, na=False)
    if op in {"in", "not_in"}:
        if is_text:
            wanted = {str(v).strip().casefold() for v in value}
            mask = _text_key(s).isin(wanted)
        else:
            mask = s.isin([_coerce(s, v) for v in value])
        return ~mask.fillna(False) if op == "not_in" else mask.fillna(False)
    if op == "between":
        lo, hi = (_coerce(s, v) for v in value)
        return s.between(lo, hi)

    target = _coerce(s, value)
    if is_text and op in {"==", "!="}:
        mask = _text_key(s) == str(target).strip().casefold()
        return ~mask.fillna(False) if op == "!=" else mask.fillna(False)
    if is_text:
        raise PlanError(f"Can't use '{op}' on text column '{f['column']}'.")
    ops = {"==": s.eq, "!=": s.ne, ">": s.gt, ">=": s.ge, "<": s.lt, "<=": s.le}
    return ops[op](target).fillna(False)


def _metric_name(m: dict) -> str:
    return "row_count" if m["column"] == "*" else f"{m['column']}_{m['agg']}"


def _resolve_sort_key(by: str, columns, metric_cols: list, time_col: str | None) -> str:
    """
    LLMs often invent sort names ("date_sum", "account_name_sum", "units").
    Resolve them predictably: exact column, then the time bucket, then a metric
    with the same aggregation suffix, then a metric on the same source column.
    """
    if by in columns:
        return by
    if time_col and by.startswith(time_col):
        return time_col
    for agg in AGGREGATIONS:
        if by.endswith(f"_{agg}"):
            same_agg = [m for m in metric_cols if m.endswith(f"_{agg}")]
            if same_agg:
                return same_agg[0]
    same_source = [m for m in metric_cols if m.startswith(f"{by}_")]
    return same_source[0] if same_source else metric_cols[0]


STEP_TEXT = {
    "en": {
        "filter": "Keep rows where `{col}` {op} {value}", "bucket": "Bucket `{col}` by {freq}",
        "group": "Group by {cols}", "compute": "Compute {metrics}", "count": "count of rows",
        "metric": "{agg} of `{col}`", "share_of_total": "Convert to % share of total",
        "pct_change": "Compute % change vs previous period", "cumulative": "Compute running total",
        "sort": "Sort by `{by}` ({direction})", "asc": "ascending", "desc": "descending",
        "top": "Keep the top {n} rows",
    },
    "sq": {
        "filter": "Mbaj rreshtat ku `{col}` {op} {value}", "bucket": "Grupo `{col}` sipas {freq}",
        "group": "Grupo sipas {cols}", "compute": "Llogarit {metrics}", "count": "numrin e rreshtave",
        "metric": "{agg} të `{col}`", "share_of_total": "Kthe në % të totalit",
        "pct_change": "Llogarit ndryshimin % nga periudha e mëparshme", "cumulative": "Llogarit totalin kumulativ",
        "sort": "Rendit sipas `{by}` ({direction})", "asc": "në rritje", "desc": "në zbritje",
        "top": "Mbaj {n} rreshtat e parë",
    },
}


def describe_plan(plan: dict, lang: str = "en") -> list:
    """Plain-language steps, shown under 'Show calculation'."""
    if not plan.get("answerable", True):
        return []
    tx = STEP_TEXT.get(lang, STEP_TEXT["en"])
    steps = []
    for f in plan.get("filters", []):
        steps.append(tx["filter"].format(col=f["column"], op=f["op"].replace("_", " "),
                                         value=json.dumps(f["value"], default=str, ensure_ascii=False)))
    if plan.get("time_bucket"):
        tb = plan["time_bucket"]
        steps.append(tx["bucket"].format(col=tb["column"], freq=tb["freq"]))
    if plan.get("groupby"):
        steps.append(tx["group"].format(cols=", ".join(f"`{g}`" for g in plan["groupby"])))
    metrics = ", ".join(tx["count"] if m["column"] == "*" else tx["metric"].format(agg=m["agg"], col=m["column"])
                        for m in plan.get("metrics", []))
    steps.append(tx["compute"].format(metrics=metrics))
    if plan.get("post"):
        steps.append(tx[plan["post"]])
    if plan.get("sort"):
        steps.append(tx["sort"].format(by=plan["sort"]["by"],
                                       direction=tx["asc"] if plan["sort"]["ascending"] else tx["desc"]))
    if plan.get("top_n"):
        steps.append(tx["top"].format(n=plan["top_n"]))
    return steps


def execute_plan(plan: dict, df: pd.DataFrame, lang: str = "en") -> PlanResult:
    """Run a *validated* plan against df using pandas only."""
    plan = validate_plan(plan, df)
    if not plan["answerable"]:
        raise PlanError(plan.get("reason") or "That question can't be answered from this dataset.")

    work = df
    for f in plan["filters"]:
        work = work[_apply_filter(work, f)]

    keys = []
    if plan.get("time_bucket"):
        tb = plan["time_bucket"]
        work = work.dropna(subset=[tb["column"]])
        keys.append(pd.Grouper(key=tb["column"], freq=FREQS[tb["freq"]]))
    keys.extend(plan["groupby"])

    named = {}
    for m in plan["metrics"]:
        name = _metric_name(m)
        if m["column"] == "*":
            named[name] = (work.columns[0], "size")
        else:
            named[name] = (m["column"], m["agg"])

    if keys:
        if work.empty:
            result = pd.DataFrame(columns=[k if isinstance(k, str) else plan["time_bucket"]["column"] for k in keys] + list(named))
        else:
            result = work.groupby(keys, dropna=False, observed=True).agg(**named).reset_index()
    else:
        values = {}
        for name, (col, agg) in named.items():
            values[name] = len(work) if agg == "size" else getattr(work[col], agg)()
        if len(values) == 1:
            result = next(iter(values.values()))
            if isinstance(result, (np.generic,)):
                result = result.item()
        else:
            result = pd.DataFrame([values])

    if isinstance(result, pd.DataFrame) and not result.empty:
        metric_cols = list(named)
        if plan["post"] == "share_of_total":
            for c in metric_cols:
                total = result[c].sum()
                result[f"{c}_share_pct"] = result[c] / total * 100 if total else np.nan
        elif plan["post"] in {"pct_change", "cumulative"}:
            date_key = plan["time_bucket"]["column"]
            result = result.sort_values(date_key)
            grp = result.groupby(plan["groupby"], dropna=False) if plan["groupby"] else None
            for c in metric_cols:
                src = grp[c] if grp is not None else result[c]
                if plan["post"] == "pct_change":
                    result[f"{c}_pct_change"] = src.pct_change() * 100
                else:
                    result[f"{c}_cumulative"] = src.cumsum()

        if plan.get("sort"):
            by = _resolve_sort_key(plan["sort"]["by"], result.columns, metric_cols,
                                   plan["time_bucket"]["column"] if plan.get("time_bucket") else None)
            result = result.sort_values(by, ascending=plan["sort"]["ascending"], na_position="last")
        elif plan["groupby"] and not plan.get("time_bucket"):
            result = result.sort_values(metric_cols[0], ascending=False, na_position="last")
        if plan.get("top_n"):
            result = result.head(plan["top_n"])
        result = result.reset_index(drop=True)

    return PlanResult(result=result, steps=describe_plan(plan, lang), rows_used=len(work))


def summarize_result(result, max_rows: int = 20) -> str:
    """Compact text rendering of a result (used for the local answer and, if allowed, the LLM)."""
    if isinstance(result, pd.DataFrame):
        return result.head(max_rows).to_string(index=False, max_colwidth=40)
    if isinstance(result, pd.Series):
        return result.head(max_rows).to_string(max_rows=max_rows)
    if isinstance(result, float):
        return f"{result:,.2f}"
    return str(result)
