"""
Optional, cookie-free visitor stats through GoatCounter (free for non-commercial
use, https://www.goatcounter.com). The app reports events from the server:
the event name and the anonymous, salted visitor hash. No IP address, no user
agent, no file names, no data, no cookies.

Enabled only when both secrets are set:
    GOATCOUNTER_CODE   the site code, e.g. "tessera" for tessera.goatcounter.com
    GOATCOUNTER_TOKEN  an API token with "Record pageviews" permission
"""

from __future__ import annotations

import json
import re
import threading
import urllib.request

CODE = re.compile(r"^[a-z0-9-]{2,50}$")
EVENT = re.compile(r"^[a-z0-9_]{1,40}$")


class GoatCounter:
    def __init__(self, code: str, token: str, timeout: float = 5.0):
        self.url = f"https://{code}.goatcounter.com/api/v0/count"
        self._token = token
        self.timeout = timeout

    @classmethod
    def from_secrets(cls, code, token) -> "GoatCounter | None":
        code, token = str(code or "").strip().lower(), str(token or "").strip()
        return cls(code, token) if CODE.match(code) and token else None

    def payload(self, name: str, visitor: str | None) -> dict | None:
        if not EVENT.match(name or ""):
            return None
        hit = {"path": name, "title": name.replace("_", " "), "event": True}
        if visitor:
            hit["session"] = str(visitor)[:64]
        return {"no_sessions": not visitor, "hits": [hit]}

    def _post(self, body: dict) -> None:
        req = urllib.request.Request(self.url, data=json.dumps(body).encode("utf-8"), method="POST",
                                     headers={"Authorization": f"Bearer {self._token}",
                                              "Content-Type": "application/json",
                                              "User-Agent": "TesseraAnalysis/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:      # noqa: S310 (fixed host)
                resp.read()
        except Exception:
            pass                       # stats must never affect the app

    def send(self, name: str, visitor: str | None = None) -> None:
        """Fire and forget on a daemon thread."""
        body = self.payload(name, visitor)
        if body:
            threading.Thread(target=self._post, args=(body,), daemon=True).start()
