"""
Column-mapping profiles: remember which column is the date / metric / grouping
for a given file layout, so a returning user can skip the confirm step.

Profiles contain column names only (never data) and are stored as JSON files in
PROFILE_DIR. On Streamlit Community Cloud that directory lasts until the app
restarts; profiles can also be exported/imported as JSON.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path

PROFILE_DIR = Path(os.environ.get("PROFILE_DIR", Path(__file__).resolve().parents[1] / "profiles"))
CONFIG_KEYS = ("date_col", "metric_col", "category_col", "segment_col", "secondary_col", "agg",
               "entity_col", "quantity_col", "order_col")


def signature(columns, fmcg_mode: bool) -> str:
    """Stable id for a file layout: the sorted (cleaned) column names plus the mode."""
    payload = json.dumps({"cols": sorted(map(str, columns)), "fmcg": bool(fmcg_mode)})
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _path(sig: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{16}", sig):
        raise ValueError("invalid profile signature")
    return PROFILE_DIR / f"{sig}.json"


def load(sig: str, columns) -> dict | None:
    """Return the saved config if it exists and every referenced column is still present."""
    try:
        data = json.loads(_path(sig).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    cfg = {k: data.get("config", {}).get(k) for k in CONFIG_KEYS}
    cols = set(columns)
    if any(v and k != "agg" and v not in cols for k, v in cfg.items()):
        return None
    cfg["agg"] = cfg.get("agg") if cfg.get("agg") in ("sum", "mean") else "sum"
    return {"name": str(data.get("name", ""))[:80], "config": cfg, "saved_at": data.get("saved_at")}


def save(sig: str, config: dict, name: str = "") -> None:
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    data = {"name": name[:80], "saved_at": datetime.now().isoformat(timespec="seconds"),
            "config": {k: config.get(k) for k in CONFIG_KEYS}}
    _path(sig).write_text(json.dumps(data, indent=2), encoding="utf-8")


def delete(sig: str) -> None:
    try:
        _path(sig).unlink()
    except OSError:
        pass


def export_json(config: dict, columns, fmcg_mode: bool, name: str = "") -> str:
    return json.dumps({"name": name, "fmcg_mode": fmcg_mode, "columns": sorted(map(str, columns)),
                       "config": {k: config.get(k) for k in CONFIG_KEYS}}, indent=2)


def import_json(text: str, columns) -> dict | None:
    """Parse an exported profile; returns the config if it fits these columns."""
    try:
        data = json.loads(text)
        cfg = {k: data["config"].get(k) for k in CONFIG_KEYS}
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    cols = set(columns)
    if any(v and k != "agg" and v not in cols for k, v in cfg.items()):
        return None
    cfg["agg"] = cfg.get("agg") if cfg.get("agg") in ("sum", "mean") else "sum"
    return cfg
