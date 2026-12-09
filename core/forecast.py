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
    key: str = ""                  # stable id: linear, holt, naive, seasonal_naive (labels can change)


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
                    upper=pd.Series(point + band, index=idx), key="linear")


SEASON_LENGTH = {"day": 7, "week": 52, "month": 12, "quarter": 4}


def holt_winters_forecast(ts: pd.Series, granularity: str, periods_ahead: int = 4,
                          simulations: int = 400, seasonal: bool | None = None) -> Forecast | None:
    """
    Holt-Winters exponential smoothing. Uses additive seasonality when there are
    at least two full seasons of history, otherwise trend only (Holt). The band
    is the 5th-95th percentile of simulated future paths. `seasonal` forces the choice (used by the
    back-test, so it scores the same model that is shown); a forced seasonal fit on too short a series
    raises ValueError.
    """
    ts = ts.dropna().astype(float)
    if len(ts) < 10:
        return None
    import warnings
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    season = SEASON_LENGTH.get(granularity)
    if seasonal is None:
        seasonal = bool(season and len(ts) >= 2 * season)
    if seasonal and not (season and len(ts) >= 2 * season):
        raise ValueError("a seasonal model needs two full seasons")
    seasonal = "add" if seasonal else None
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
                    lower=pd.Series(np.clip(lower, floor, None), index=idx), upper=pd.Series(upper, index=idx),
                    key="holt")


def naive_forecast(ts: pd.Series, periods_ahead: int = 4) -> Forecast | None:
    """Benchmark: every future period equals the last one."""
    ts = ts.dropna().astype(float)
    if len(ts) < 2:
        return None
    idx = _future_index(ts, periods_ahead)
    return Forecast(values=pd.Series(float(ts.iloc[-1]), index=idx), method="Naive (last value)",
                    direction="flat", key="naive")


def seasonal_naive_forecast(ts: pd.Series, granularity: str, periods_ahead: int = 4) -> Forecast | None:
    """Benchmark: every future period equals the same period one season earlier."""
    ts = ts.dropna().astype(float)
    season = SEASON_LENGTH.get(granularity)
    if not season or len(ts) < season or len(ts) < 2:
        return None
    last_season = ts.to_numpy()[-season:]
    values = np.array([last_season[i % season] for i in range(periods_ahead)])
    idx = _future_index(ts, periods_ahead)
    first, end = float(ts.iloc[-1]), float(values[-1])
    direction = "upward" if end > first else "downward" if end < first else "flat"
    return Forecast(values=pd.Series(values, index=idx), method="Seasonal naive", direction=direction,
                    key="seasonal_naive")


MIN_PERIODS_TO_TEST = 12     # below this, no back-test is meaningful
BACKTEST_ORIGINS = 3


def _candidates(train: pd.Series, granularity: str, horizon: int, seasonal_holt: bool | None) -> dict:
    out = {}
    for key, make in (("naive", lambda: naive_forecast(train, horizon)),
                      ("seasonal_naive", lambda: seasonal_naive_forecast(train, granularity, horizon)),
                      ("linear", lambda: linear_forecast(train, horizon)),
                      ("holt", lambda: holt_winters_forecast(train, granularity, horizon, simulations=30,
                                                             seasonal=seasonal_holt))):
        try:
            fc = make()
        except Exception:          # too short for this model, or statsmodels didn't converge
            fc = None
        if fc is not None:
            out[key] = fc
    return out


def backtest(ts: pd.Series, granularity: str, horizon: int = 4, seasonal_holt: bool | None = None) -> dict:
    """
    Rolling-origin back-test: refit each method on the history up to an origin, forecast `horizon`
    periods, compare with what really happened, and repeat for the last few origins.
    Returns {key: mean absolute error}; only methods that ran at *every* origin are scored, so all
    scores cover the same test periods.
    """
    ts = ts.dropna().astype(float)
    n = len(ts)
    if n < MIN_PERIODS_TO_TEST:
        return {}
    horizon = max(1, min(horizon, n // 4))
    origins = [n - horizon - k for k in range(BACKTEST_ORIGINS)]
    origins = [o for o in origins if o >= 8]
    if not origins:
        return {}
    errors: dict = {}
    for o in origins:
        train, test = ts.iloc[:o], ts.iloc[o:o + horizon]
        for key, fc in _candidates(train, granularity, horizon, seasonal_holt).items():
            errors.setdefault(key, []).append(np.abs(fc.values.to_numpy()[:len(test)] - test.to_numpy()))
    return {k: float(np.mean(np.concatenate(v))) for k, v in errors.items() if len(v) == len(origins)}


@dataclass
class ForecastChoice:
    chosen: Forecast | None            # what to show by default
    options: dict                      # key -> Forecast, every method that could be fitted on the full history
    scores: dict                       # key -> back-test mean absolute error (same test periods for all)
    benchmark: str | None              # the better of "seasonal_naive" and "naive": the bar a model has to clear
    status: str                        # "ok" | "no_better" | "short" | "none"
    tested_periods: int = 0
    horizon: int = 4

    @property
    def reliable(self) -> bool:
        return self.status == "ok"

    @property
    def error(self) -> float | None:
        return self.scores.get(self.chosen.key) if self.chosen is not None else None

    @property
    def gain_vs_benchmark(self) -> float | None:
        """How much smaller the chosen model's error is than the benchmark's (0.25 = 25% smaller)."""
        if self.chosen is None or self.benchmark is None or self.chosen.key == self.benchmark:
            return None
        b, e = self.scores.get(self.benchmark), self.scores.get(self.chosen.key)
        return None if not b or e is None else 1 - e / b


def choose_forecast(ts: pd.Series | None, granularity: str, periods_ahead: int = 4) -> ForecastChoice:
    """
    Fit every method on the full history and pick by rolling back-test error. A trend model is only
    chosen when it beats the simple benchmark (the same period last season, or the last value); when
    none does, or the history is too short to test, the benchmark is shown and labelled as such.
    """
    empty = ForecastChoice(None, {}, {}, None, "none", 0, periods_ahead)
    if ts is None:
        return empty
    ts = ts.dropna().astype(float)
    if len(ts) < 2:
        return empty
    options = _candidates(ts, granularity, periods_ahead, None)
    if not options:
        return empty
    seasonal_holt = options["holt"].method.startswith("Holt-Winters") if "holt" in options else None
    scores = backtest(ts, granularity, periods_ahead, seasonal_holt)
    horizon = max(1, min(periods_ahead, len(ts) // 4))
    tested = horizon * len([k for k in range(BACKTEST_ORIGINS) if len(ts) - horizon - k >= 8]) if scores else 0
    # the bar to clear is the *better* of the two simple methods on the same test periods
    simple = [k for k in ("seasonal_naive", "naive") if k in scores and k in options]
    benchmark = min(simple, key=scores.get) if simple else None
    fallback = options.get("seasonal_naive") or options.get("naive")
    if not scores or benchmark is None:
        return ForecastChoice(fallback, options, scores, None, "short", 0, periods_ahead)
    models = [k for k in ("linear", "holt") if k in scores and k in options]
    best = min(models, key=scores.get) if models else None
    if best is not None and scores[best] < scores[benchmark]:
        return ForecastChoice(options[best], options, scores, benchmark, "ok", tested, periods_ahead)
    return ForecastChoice(options[benchmark], options, scores, benchmark, "no_better", tested, periods_ahead)
