"""
What-if planning: what happens to a summed metric (usually revenue) if price
and volume change, overall or per group.

    revenue = price x volume
    new revenue = revenue x (1 + price change) x (1 + volume change)

Optionally, volume reacts to price through an elasticity: an elasticity of -1
means a 5% price rise loses about 5% of volume.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

MAX_PCT = 500.0


@dataclass
class Scenario:
    table: pd.DataFrame                 # index = group; baseline, scenario, change, change_pct (+ units)
    baseline: float
    scenario: float
    units_baseline: float | None = None
    units_scenario: float | None = None
    notes: list = field(default_factory=list)

    @property
    def change(self) -> float:
        return self.scenario - self.baseline

    @property
    def change_pct(self) -> float | None:
        return self.change / abs(self.baseline) * 100 if self.baseline else None


def _clamp(pct) -> float:
    try:
        v = float(pct)
    except (TypeError, ValueError):
        return 0.0
    if v != v:                          # NaN
        return 0.0
    return max(-100.0, min(MAX_PCT, v))


def run_scenario(df: pd.DataFrame, metric_col: str, group_col: str | None, qty_col: str | None,
                 price_pct: float = 0.0, volume_pct: float = 0.0, elasticity: float = 0.0,
                 overrides: dict | None = None) -> Scenario:
    """
    overrides: {group: (price_pct, volume_pct)} replacing the overall changes for that group.
    Percentages are plain numbers (5 means +5%).
    """
    if group_col and group_col in df.columns:
        grouped = df.groupby(df[group_col].astype(str))
        base = grouped[metric_col].sum()
        units = grouped[qty_col].sum() if qty_col and qty_col in df.columns else None
    else:
        base = pd.Series({"All": df[metric_col].sum()})
        units = pd.Series({"All": df[qty_col].sum()}) if qty_col and qty_col in df.columns else None

    overrides = overrides or {}
    p_all, v_all = _clamp(price_pct), _clamp(volume_pct)
    e = max(-5.0, min(5.0, float(elasticity or 0.0)))
    price_f, vol_f = {}, {}
    for g in base.index:
        p, v = overrides.get(g, (p_all, v_all))
        p, v = _clamp(p), _clamp(v)
        price_f[g] = 1 + p / 100
        # the price reaction applies on top of any planned volume change
        vol_f[g] = max(0.0, (1 + v / 100) * (1 + e * p / 100))
    pf, vf = pd.Series(price_f), pd.Series(vol_f)

    t = pd.DataFrame({"baseline": base.astype(float)})
    t["scenario"] = t["baseline"] * pf * vf
    t["change"] = t["scenario"] - t["baseline"]
    t["change_pct"] = (t["change"] / t["baseline"].abs() * 100).where(t["baseline"] != 0)
    ub = us = None
    if units is not None:
        t["units_baseline"] = units.astype(float)
        t["units_scenario"] = t["units_baseline"] * vf
        ub, us = float(t["units_baseline"].sum()), float(t["units_scenario"].sum())
    t = t.sort_values("baseline", ascending=False)
    return Scenario(table=t, baseline=float(t["baseline"].sum()), scenario=float(t["scenario"].sum()),
                    units_baseline=ub, units_scenario=us)


def break_even_volume(price_pct: float) -> float | None:
    """Volume change (in %) that keeps revenue flat for a given price change."""
    p = _clamp(price_pct)
    if p <= -100:
        return None
    return (1 / (1 + p / 100) - 1) * 100
