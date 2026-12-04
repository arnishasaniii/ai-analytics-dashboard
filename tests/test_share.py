import json

import pandas as pd
import pytest

from core import share


def _snap():
    trend = pd.Series([1.0, 2.0, float("nan")], index=pd.date_range("2026-01-05", periods=3, freq="W-MON"))
    top = pd.Series({"Arbëria": 10.0, "<script>": 5.0})
    return share.build_snapshot(title="Report", source="file.csv", date_span="Jan 2026", filters=["A"],
                                kpis=[("Revenue", "1.2K", -3.5)], insights=[("risk", "Risk", "-3%", "x" * 900)],
                                trend=trend, trend_label="Revenue", top=top, top_label="store",
                                language="sq", app_name="TesseraAnalysis")


def test_snapshot_is_summary_only_and_clipped():
    snap = _snap()
    assert len(snap["insights"][0]["text"]) == 500
    assert snap["trend"]["y"][2] is None and snap["top"]["x"] == ["Arbëria", "<script>"]
    assert share.validate_snapshot(json.loads(json.dumps(snap))) == snap


def test_validate_rejects_garbage():
    for bad in ({}, {"v": 99}, {"v": 1, "title": "x"}, "not a dict"):
        with pytest.raises(share.ShareError):
            share.validate_snapshot(bad)


def test_load_only_from_owner(monkeypatch):
    payload = {"owner": {"login": "someone-else"},
               "files": {share.FILE_NAME: {"content": json.dumps(_snap()), "truncated": False}}}
    monkeypatch.setattr(share, "_request", lambda *a, **k: payload)
    gid = "a" * 32
    with pytest.raises(share.ShareError):
        share.load_snapshot(gid, "tok", owner="arnishasaniii")
    payload["owner"]["login"] = "ArnisHasaniii"
    assert share.load_snapshot(gid, "tok", owner="arnishasaniii")["title"] == "Report"
    with pytest.raises(share.ShareError):
        share.load_snapshot("../../etc", "tok", owner="x")


def test_monitoring_scrubs_messages_and_variables():
    from core.monitoring import scrub
    event = {"exception": {"values": [{"type": "ValueError", "value": "could not convert 'Arta Berisha'",
                                       "stacktrace": {"frames": [{"function": "f", "vars": {"name": "Arta"}}]}}]},
             "request": {"url": "x"}, "user": {"ip": "1.2.3.4"}, "breadcrumbs": [1], "extra": {"a": 1}}
    out = scrub(event)
    assert out["exception"]["values"][0]["value"] == "" and "vars" not in out["exception"]["values"][0]["stacktrace"]["frames"][0]
    assert not {"request", "user", "breadcrumbs", "extra"} & set(out)
