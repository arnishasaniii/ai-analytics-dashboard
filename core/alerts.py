"""
Threshold alerts on the main metric, checked against the latest complete
period (the same comparison the KPI cards use). Rules are plain dicts so they
can travel inside a saved-view link and be checked by the email digest.
"""

from __future__ import annotations

KINDS = ("drop_pct", "rise_pct", "below", "above")
MAX_RULES = 10


def clean_rules(raw) -> list:
    """Keep only well-formed rules: [{"kind": one of KINDS, "value": number >= 0}]."""
    out = []
    for r in raw if isinstance(raw, list) else []:
        if not isinstance(r, dict) or r.get("kind") not in KINDS:
            continue
        try:
            value = float(r.get("value"))
        except (TypeError, ValueError):
            continue
        if value != value or value < 0 or value > 1e15:
            continue
        rule = {"kind": r["kind"], "value": value}
        if rule not in out:
            out.append(rule)
    return out[:MAX_RULES]


def check(rules: list, comparison) -> list:
    """[(rule, actual)] for every rule the latest complete period breaks. actual is a % or a value."""
    if comparison is None:
        return []
    hits = []
    pct, cur = comparison.pct_change, comparison.current
    for r in clean_rules(rules):
        k, v = r["kind"], r["value"]
        if k == "drop_pct" and pct is not None and pct <= -v:
            hits.append((r, pct))
        elif k == "rise_pct" and pct is not None and pct >= v:
            hits.append((r, pct))
        elif k == "below" and cur < v:
            hits.append((r, cur))
        elif k == "above" and cur > v:
            hits.append((r, cur))
    return hits
