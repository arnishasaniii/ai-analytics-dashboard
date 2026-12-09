import io

import numpy as np
import pandas as pd
import pytest

from core import profiles
from core.anomalies import detect_anomalies
from core.forecast import backtest, holt_winters_forecast, linear_forecast
from reports.excel import build_excel


def _series(n=40, spike_at=None, factor=3.0, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2025-01-06", periods=n, freq="W-MON")
    v = 100 + rng.normal(0, 3, n)
    if spike_at is not None:
        v[spike_at] *= factor
    return pd.Series(v, index=idx)


def test_anomaly_spike_and_drop_found():
    s = _series(spike_at=20)
    s.iloc[30] = 20
    found = detect_anomalies(s)
    assert set(found.index) == {s.index[20], s.index[30]}
    assert found.loc[s.index[20], "direction"] == "spike"
    assert found.loc[s.index[30], "direction"] == "drop"


def test_no_anomalies_in_clean_or_short_series():
    assert detect_anomalies(_series()).empty
    assert detect_anomalies(_series(n=5, spike_at=2)).empty


def test_holt_winters_seasonal_with_band():
    idx = pd.date_range("2022-01-01", periods=36, freq="MS")
    season = 100 + 30 * np.sin(np.arange(36) / 12 * 2 * np.pi)
    ts = pd.Series(season + np.arange(36), index=idx)
    fc = holt_winters_forecast(ts, "month", periods_ahead=4)
    assert fc.method == "Holt-Winters (seasonal)"
    assert len(fc.values) == 4 and (fc.lower <= fc.values).all() and (fc.values <= fc.upper).all()
    assert fc.values.index[0] == pd.Timestamp("2025-01-01")


def test_holt_trend_only_when_short_and_none_when_tiny():
    ts = _series(n=14)
    assert holt_winters_forecast(ts, "week").method == "Holt (trend)"
    assert holt_winters_forecast(_series(n=6), "week") is None
    assert linear_forecast(ts).lower is not None


def test_backtest_scores_models_and_benchmarks():
    scores = backtest(_series(n=40), "week")
    assert set(scores) == {"naive", "linear", "holt"}          # 40 weeks: too short for a same-week-last-year benchmark
    assert all(v >= 0 for v in scores.values())


def test_profiles_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "PROFILE_DIR", tmp_path)
    cols = ["date", "revenue", "account_name"]
    sig = profiles.signature(cols, True)
    assert sig == profiles.signature(list(reversed(cols)), True)
    assert sig != profiles.signature(cols, False)
    assert profiles.load(sig, cols) is None
    profiles.save(sig, {"date_col": "date", "metric_col": "revenue", "category_col": "account_name", "agg": "sum"}, "Sales")
    loaded = profiles.load(sig, cols)
    assert loaded["name"] == "Sales" and loaded["config"]["metric_col"] == "revenue"
    assert profiles.load(sig, ["date", "units"]) is None        # referenced column missing -> ignored


def test_profile_signature_rejects_path_tricks():
    with pytest.raises(ValueError):
        profiles._path("../../etc/passwd")


def test_profile_import_export():
    text = profiles.export_json({"date_col": "d", "metric_col": "m", "agg": "mean"}, ["d", "m"], False, "x")
    assert profiles.import_json(text, ["d", "m", "z"])["agg"] == "mean"
    assert profiles.import_json(text, ["d"]) is None
    assert profiles.import_json("not json", ["d"]) is None


def test_excel_export_sheets():
    data = pd.DataFrame({"date": pd.date_range("2026-01-01", periods=3), "account": ["Arbëria", "Kalaja", "Iliria"],
                         "revenue": [1200.5, 300.0, 50.25]})
    xls = build_excel(app_name="App", title="Report", source_label="file.csv", date_span="Jan 2026",
                      filters=["Account: Arbëria"], kpis=[("Total revenue", "1.6K", 1550.75, -12.5)],
                      insights=[("risk", "Risk", "-12.5%", "**Revenue** fell.")], data=data,
                      quality={"Rows in": 3})
    sheets = pd.read_excel(io.BytesIO(xls), sheet_name=None)
    assert list(sheets) == ["Summary", "Findings", "Data", "Data quality"]
    assert sheets["Data"]["account"].tolist() == ["Arbëria", "Kalaja", "Iliria"]
    assert sheets["Findings"].iloc[0, 2] == "Revenue fell."
