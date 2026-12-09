"""
Free-tier protection and anonymous usage counts.

The Groq free tier is shared by every visitor, so AI questions are capped per
visitor per day and globally per day. Counts live in server memory only (they
reset when the app restarts), and visitors are identified by a salted hash of
their IP address or session id; nothing personal is stored.
"""

from __future__ import annotations

import hashlib
import ipaddress
import threading
from collections import Counter, defaultdict
from datetime import date

DEFAULT_PER_VISITOR = 20
DEFAULT_GLOBAL = 600


def _client_ip(forwarded: str) -> str:
    """
    The visitor's address from X-Forwarded-For. Each proxy appends the address it saw, so the left
    entries can be typed in by the visitor; the right-most public address was added by the hosting's
    own proxy and can't be faked. Private / internal addresses (the hosting's own hops) are skipped.
    """
    for part in reversed([p.strip() for p in forwarded.split(",") if p.strip()]):
        try:
            addr = ipaddress.ip_address(part)
        except ValueError:
            continue
        if addr.is_global:
            return str(addr)
    return ""


def visitor_id(headers: dict | None, ip: str | None, session_id: str, salt: str = "") -> str:
    """Stable anonymous id: the visitor's IP address if known, else the session id."""
    forwarded = (headers or {}).get("X-Forwarded-For") or (headers or {}).get("x-forwarded-for") or ""
    raw = _client_ip(forwarded) or (ip or "") or session_id
    return hashlib.sha256(f"{salt}|{raw}".encode("utf-8")).hexdigest()[:16]


class UsageTracker:
    def __init__(self, per_visitor: int = DEFAULT_PER_VISITOR, global_cap: int = DEFAULT_GLOBAL, on_event=None):
        self.per_visitor = per_visitor
        self.on_event = on_event                          # optional callback(name, visitor), e.g. GoatCounter
        self.global_cap = global_cap
        self._lock = threading.Lock()
        self._day = date.today()
        self._questions: Counter = Counter()
        self._events: dict = defaultdict(Counter)        # day -> event -> count
        self._visitors: dict = defaultdict(set)          # day -> visitor ids

    def _roll(self, today: date | None = None) -> None:
        today = today or date.today()
        if today != self._day:
            self._day = today
            self._questions.clear()

    def remaining(self, visitor: str, today: date | None = None) -> tuple[int, str | None]:
        """(questions left today for this visitor, reason if blocked)."""
        with self._lock:
            self._roll(today)
            if sum(self._questions.values()) >= self.global_cap:
                return 0, "global"
            left = self.per_visitor - self._questions[visitor]
            return max(left, 0), (None if left > 0 else "visitor")

    def record_question(self, visitor: str, today: date | None = None) -> None:
        with self._lock:
            self._roll(today)
            self._questions[visitor] += 1
        self.event("question", visitor, today)

    def event(self, name: str, visitor: str | None = None, today: date | None = None) -> None:
        day = (today or date.today()).isoformat()
        with self._lock:
            self._events[day][name] += 1
            if visitor:
                self._visitors[day].add(visitor)
        if self.on_event:
            try:
                self.on_event(name, visitor)
            except Exception:
                pass

    def stats(self, days: int = 14) -> list:
        with self._lock:
            out = []
            for day in sorted(self._events)[-days:]:
                row = {"day": day, "visitors": len(self._visitors.get(day, ()))}
                row.update(self._events[day])
                out.append(row)
            return out
