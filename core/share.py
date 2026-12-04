"""
Shareable report snapshots, stored as unlisted ("secret") GitHub Gists.

A snapshot contains only what the report shows: KPIs, findings, a trend series
and the top groups. Never raw rows. The viewer only renders gists created by
the configured token's own account, and validates every field before display.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

FILE_NAME = "tessera_report.json"
SCHEMA_VERSION = 1
MAX_BYTES = 200_000
_GIST_ID = re.compile(r"^[0-9a-f]{20,40}$")
API = "https://api.github.com/gists"


class ShareError(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _clip(value, n=300) -> str:
    return str(value)[:n]


def build_snapshot(*, title, source, date_span, filters, kpis, insights, trend, trend_label, top, top_label,
                   language, app_name) -> dict:
    """kpis: [(label, display, delta_pct)], insights: [(kind, tag, headline, text)], trend/top: pandas Series."""
    snap = {
        "v": SCHEMA_VERSION, "app": _clip(app_name, 60), "title": _clip(title, 120), "source": _clip(source, 120),
        "date_span": _clip(date_span or "", 80), "filters": [_clip(f, 120) for f in (filters or [])][:10],
        "language": language if language in ("en", "sq") else "en",
        "kpis": [{"label": _clip(l, 80), "value": _clip(v, 40),
                  "delta": None if d is None else round(float(d), 2)} for l, v, d in kpis][:6],
        "insights": [{"kind": k if k in ("risk", "opportunity", "info") else "info", "tag": _clip(tag, 30),
                      "headline": _clip(h, 30), "text": _clip(txt, 500)} for k, tag, h, txt in insights][:12],
        "trend": None, "top": None,
    }
    if trend is not None and len(trend):
        s = trend.tail(104)
        snap["trend"] = {"label": _clip(trend_label, 80), "x": [str(i.date()) if hasattr(i, "date") else str(i)
                                                                 for i in s.index],
                         "y": [None if v != v else round(float(v), 4) for v in s.values]}
    if top is not None and len(top):
        s = top.head(12)
        snap["top"] = {"label": _clip(top_label, 80), "x": [_clip(i, 60) for i in s.index],
                       "y": [round(float(v), 4) for v in s.values]}
    return snap


def validate_snapshot(data) -> dict:
    """Re-check types and sizes of a snapshot read back from storage."""
    if not isinstance(data, dict) or data.get("v") != SCHEMA_VERSION:
        raise ShareError("bad_report")
    try:
        clean = build_snapshot(
            title=data["title"], source=data["source"], date_span=data.get("date_span"),
            filters=list(data.get("filters") or []),
            kpis=[(k["label"], k["value"], k.get("delta")) for k in data.get("kpis") or []],
            insights=[(i["kind"], i["tag"], i["headline"], i["text"]) for i in data.get("insights") or []],
            trend=None, trend_label="", top=None, top_label="", language=data.get("language"),
            app_name=data.get("app", ""))
        for key in ("trend", "top"):
            block = data.get(key)
            if block:
                xs = [_clip(x, 60) for x in block["x"]][:104]
                ys = [None if y is None else float(y) for y in block["y"]][:104]
                if len(xs) != len(ys):
                    raise ShareError("bad_report")
                clean[key] = {"label": _clip(block.get("label", ""), 80), "x": xs, "y": ys}
    except (KeyError, TypeError, ValueError) as e:
        raise ShareError("bad_report") from e
    return clean


def _request(url, token, method="GET", body=None, timeout=15):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "TesseraAnalysis/1.0",
               "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    if data:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:      # noqa: S310 (fixed GitHub API host)
            return json.loads(resp.read(MAX_BYTES * 3).decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise ShareError("not_found" if e.code == 404 else "storage_failed") from e
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise ShareError("storage_failed") from e


def save_snapshot(snapshot: dict, token: str) -> str:
    content = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))
    if len(content.encode("utf-8")) > MAX_BYTES:
        raise ShareError("too_big")
    gist = _request(API, token, "POST", {"description": "TesseraAnalysis shared report", "public": False,
                                         "files": {FILE_NAME: {"content": content}}})
    return gist["id"]


def load_snapshot(gist_id: str, token: str, owner: str | None) -> dict:
    if not _GIST_ID.match(gist_id or ""):
        raise ShareError("not_found")
    gist = _request(f"{API}/{gist_id}", token)
    if owner and (gist.get("owner") or {}).get("login", "").lower() != owner.lower():
        raise ShareError("not_found")                   # only render reports this app created
    file = (gist.get("files") or {}).get(FILE_NAME)
    if not file or file.get("truncated"):
        raise ShareError("bad_report")
    try:
        data = json.loads(file["content"])
    except (KeyError, ValueError) as e:
        raise ShareError("bad_report") from e
    return validate_snapshot(data)


def token_owner(token: str) -> str | None:
    try:
        return _request("https://api.github.com/user", token).get("login")
    except ShareError:
        return None
