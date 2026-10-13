"""Simple, honest forecasting."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Forecast:
    values: pd.Series
    method: str
    direction: str
    lower: pd.Series | None = None
    upper: pd.Series | None = None


def _future_index(ts: pd.Series, periods: int) -> pd.DatetimeIndex:
    freq = ts.index.freq or pd.infer_freq(ts.index)
    if freq is None:
        step = ts.index[-1] - ts.index[-2]
        return pd.DatetimeIndex([ts.index[-1] + step * (i + 1) for i in range(periods)])
    return pd.date_range(ts.index[-1], periods=periods + 1, freq=freq)[1:]


def linear_forecast(ts: pd.Series, periods_ahead: int = 4) -> Forecast | None:
    if ts is None or len(ts.dropna()) < 4:
        return None
    ts = ts.dropna()
    y = ts.values.astype(float)
    x = np.arange(len(y))
    slope, intercept = np.polyfit(x, y, 1)
    future_x = np.arange(len(y), len(y) + periods_ahead)
    fitted = slope * x + intercept
    resid_sd = float(np.std(y - fitted, ddof=2)) if len(y) > 2 else 0.0
    point = slope * future_x + intercept
    floor = 0 if (y >= 0).all() else None
    idx = _future_index(ts, periods_ahead)
    values = pd.Series(np.clip(point, floor, None), index=idx)
    band = 1.96 * resid_sd
    direction = "upward" if slope > 0 else "downward" if slope < 0 else "flat"
    return Forecast(values=values, method="Linear trend", direction=direction,
                    lower=pd.Series(np.clip(point - band, floor, None), index=idx),
                    upper=pd.Series(point + band, index=idx))
