"""
Saved views: the whole dashboard set-up (source, column mapping, fixes,
filters, period, target, alerts) packed into one URL parameter, ?view=...

Nothing is stored on a server. Uploaded files are never part of the link:
for those, the link remembers the set-up and asks for the same file again.
A link is decoded with strict checks, since anyone can edit a URL.
"""

from __future__ import annotations

import base64
import json
import re
import zlib

from core.alerts import clean_rules

VERSION = 1
MAX_TOKEN = 8000
KINDS = ("sample", "gsheet", "file")
CFG_KEYS = ("date_col", "metric_col", "category_col", "segment_col", "secondary_col", "agg",
            "entity_col", "quantity_col", "order_col")
OP_KINDS = ("rename", "retype", "fill", "drop")
GRANS = ("day", "week", "month", "quarter")
TOPS = ("all", "5", "10", "20")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SIG = re.compile(r"^[0-9a-f]{6,64}$")


class ViewError(ValueError):
    pass


def _s(v, n=200) -> str | None:
    return None if v is None else str(v)[:n]


def _list(v, n=300) -> list | None:
    if v is None:
        return None
    if not isinstance(v, list):
        raise ViewError("bad")
    return [str(x)[:200] for x in v[:n]]


def clean_goal(raw) -> dict | None:
    """{"period": month|quarter|year, "amount": > 0} or None."""
    if not isinstance(raw, dict) or raw.get("period") not in ("month", "quarter", "year"):
        return None
    try:
        amount = float(raw.get("amount"))
    except (TypeError, ValueError):
        return None
    return {"period": raw["period"], "amount": amount} if 0 < amount < 1e15 else None


def clean_notes(raw) -> list:
    """Up to 20 dated notes: [{"date": "YYYY-MM-DD", "text": "..."}]."""
    out = []
    for n in raw if isinstance(raw, list) else []:
        if isinstance(n, dict) and isinstance(n.get("date"), str) and _DATE.match(n["date"]):
            text = _s(n.get("text"), 80)
            if text:
                out.append({"date": n["date"], "text": text})
    return out[:20]


def clean_view(raw: dict) -> dict:
    if not isinstance(raw, dict) or raw.get("v") != VERSION:
        raise ViewError("bad")
    src = raw.get("src") or {}
    kind = src.get("kind")
    if kind not in KINDS:
        raise ViewError("bad")
    out_src = {"kind": kind, "name": _s(src.get("name"), 120) or ""}
    if kind == "sample":
        out_src["sample"] = _s(src.get("sample"), 40)
    if kind == "gsheet":
        from core.loading import LoadError, google_sheet_csv_url
        try:
            google_sheet_csv_url(src.get("url", ""))
        except LoadError as e:
            raise ViewError("bad") from e
        out_src["url"] = str(src["url"])[:500]
    sig = src.get("sig")
    out_src["sig"] = sig if isinstance(sig, str) and _SIG.match(sig) else None

    cfg_in = raw.get("cfg") or {}
    if not isinstance(cfg_in, dict):
        raise ViewError("bad")
    cfg = {k: _s(cfg_in.get(k)) for k in CFG_KEYS}
    cfg["agg"] = cfg["agg"] if cfg["agg"] in ("sum", "mean") else "sum"

    ops = []
    for op in raw.get("ops") or []:
        if isinstance(op, dict) and op.get("op") in OP_KINDS:
            ops.append({k: (v if isinstance(v, bool) else _s(v)) for k, v in op.items()
                        if k in ("op", "col", "to", "how", "value", "dayfirst")})
    dates = raw.get("dates")
    if dates is not None:
        if not (isinstance(dates, list) and len(dates) == 2 and all(isinstance(d, str) and _DATE.match(d)
                                                                    for d in dates)):
            raise ViewError("bad")
    try:
        target = max(0.0, float(raw.get("target") or 0.0))
    except (TypeError, ValueError):
        target = 0.0
    return {
        "v": VERSION, "src": out_src, "fmcg": bool(raw.get("fmcg")), "cfg": cfg, "ops": ops[:30],
        "gran": raw.get("gran") if raw.get("gran") in GRANS else None,
        "dates": dates, "to_latest": bool(raw.get("to_latest")),
        "cat": _list(raw.get("cat")), "seg": _list(raw.get("seg")),
        "top_cat": raw.get("top_cat") if raw.get("top_cat") in TOPS else "all",
        "top_seg": raw.get("top_seg") if raw.get("top_seg") in TOPS else "all",
        "target": target if target == target and target < 1e15 else 0.0,
        "alerts": clean_rules(raw.get("alerts")),
        "goal": clean_goal(raw.get("goal")),
        "notes": clean_notes(raw.get("notes")),
        "hol": raw.get("hol") if isinstance(raw.get("hol"), str) and re.fullmatch(r"[A-Z]{2}", raw["hol"]) else None,
        "lang": raw.get("lang") if raw.get("lang") in ("en", "sq") else "en",
    }


def encode_view(view: dict) -> str:
    data = json.dumps(clean_view(view), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    token = base64.urlsafe_b64encode(zlib.compress(data, 9)).decode("ascii").rstrip("=")
    if len(token) > MAX_TOKEN:
        raise ViewError("too_big")
    return token


def decode_view(token: str) -> dict:
    token = (token or "").strip()
    if "view=" in token:                         # a whole link was pasted
        token = token.split("view=", 1)[1].split("&", 1)[0]
    if not token or len(token) > MAX_TOKEN or not re.fullmatch(r"[A-Za-z0-9_-]+", token):
        raise ViewError("bad")
    try:
        raw = zlib.decompressobj().decompress(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)), 200_000)
        return clean_view(json.loads(raw.decode("utf-8")))
    except ViewError:
        raise
    except Exception as e:                       # corrupted or hand-edited link
        raise ViewError("bad") from e
