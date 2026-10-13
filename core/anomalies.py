"""
Anomaly detection on a time series.

1. Strictly positive series are scored in log space, so a 50% jump counts the
   same in a quiet month and a busy one (noise in sales data is proportional).
2. Expected value = centred rolling median (robust to the spike itself).
3. For daily data, the typical weekday effect is removed from the residuals,
   so "Saturdays are busy" is not reported as an anomaly.
4. Residuals are scored with a robust z-score (median / MAD); |z| above the
   threshold is flagged.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MIN_POINTS = 8
DEFAULT_THRESHOLD = 3.5


def detect_anomalies(series: pd.Series, threshold: float = DEFAULT_THRESHOLD,
                     window: int | None = None) -> pd.DataFrame:
    """Return value, expected, score, direction for each flagged point (empty frame if none)."""
    s = series.dropna().astype(float)
    empty = pd.DataFrame(columns=["value", "expected", "score", "direction"])
    if len(s) < MIN_POINTS:
        return empty
    if window is None:
        window = int(np.clip(len(s) // 6, 2, 4)) * 2 + 1          # 5, 7 or 9
    log_scale = bool((s > 0).all())
    work = np.log(s) if log_scale else s
    baseline = work.rolling(window, center=True, min_periods=window // 2 + 1).median()
    resid = work - baseline

    daily = len(s) >= 28 and isinstance(s.index, pd.DatetimeIndex) and \
        pd.Series(s.index).diff().dt.days.median() == 1
    if daily:
        weekday_effect = resid.groupby(s.index.dayofweek).transform("median")
        resid = resid - weekday_effect
        baseline = baseline + weekday_effect

    mad = (resid - resid.median()).abs().median()
    if mad and not np.isnan(mad):
        score = 0.6745 * (resid - resid.median()) / mad
    else:
        sd = resid.std()
        if not sd or np.isnan(sd):
            return empty
        score = (resid - resid.mean()) / sd

    expected = np.exp(baseline) if log_scale else baseline
    flagged = score.abs() > threshold
    out = pd.DataFrame({"value": s, "expected": expected, "score": score})[flagged]
    out["direction"] = np.where(out["score"] > 0, "spike", "drop")
    return out
