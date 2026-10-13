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


SEASON_LENGTH = {"day": 7, "week": 52, "month": 12, "quarter": 4}


def holt_winters_forecast(ts: pd.Series, granularity: str, periods_ahead: int = 4,
                          simulations: int = 400) -> Forecast | None:
    """
    Holt-Winters exponential smoothing. Uses additive seasonality when there are
    at least two full seasons of history, otherwise trend only (Holt). The band
    is the 5th-95th percentile of simulated future paths.
    """
    ts = ts.dropna().astype(float)
    if len(ts) < 10:
        return None
    import warnings
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    season = SEASON_LENGTH.get(granularity)
    seasonal = "add" if season and len(ts) >= 2 * season else None
    values = ts.to_numpy()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = ExponentialSmoothing(values, trend="add", damped_trend=True, seasonal=seasonal,
                                     seasonal_periods=season if seasonal else None,
                                     initialization_method="estimated")
        fit = model.fit(optimized=True)
        point = fit.forecast(periods_ahead)
        sims = fit.simulate(periods_ahead, repetitions=simulations, error="add", random_state=0)
    sims = np.asarray(sims).reshape(periods_ahead, -1)
    lower, upper = np.percentile(sims, 5, axis=1), np.percentile(sims, 95, axis=1)
    floor = 0 if (values >= 0).all() else None
    idx = _future_index(ts, periods_ahead)
    slope = point[-1] - values[-1]
    direction = "upward" if slope > 0 else "downward" if slope < 0 else "flat"
    label = "Holt-Winters (seasonal)" if seasonal else "Holt (trend)"
    return Forecast(values=pd.Series(np.clip(point, floor, None), index=idx), method=label, direction=direction,
                    lower=pd.Series(np.clip(lower, floor, None), index=idx), upper=pd.Series(upper, index=idx))


def backtest_mae(ts: pd.Series, granularity: str, holdout: int | None = None) -> dict:
    """Fit each method without the last `holdout` points and score it on them (lower is better)."""
    ts = ts.dropna().astype(float)
    holdout = holdout or max(2, min(6, len(ts) // 5))
    if len(ts) - holdout < 10:
        return {}
    train, test = ts.iloc[:-holdout], ts.iloc[-holdout:]
    scores = {}
    lin = linear_forecast(train, holdout)
    if lin is not None:
        scores[lin.method] = float(np.mean(np.abs(lin.values.to_numpy() - test.to_numpy())))
    hw = holt_winters_forecast(train, granularity, holdout, simulations=50)
    if hw is not None:
        scores[hw.method] = float(np.mean(np.abs(hw.values.to_numpy() - test.to_numpy())))
    return scores
