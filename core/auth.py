"""
Password gate helpers.

Rate limiting lives in st.session_state, so it slows down guessing inside a
browser session; it is not a substitute for platform-level protection (a new
session starts with a clean counter).
"""

from __future__ import annotations

import hmac
import time

FREE_ATTEMPTS = 3
BASE_LOCKOUT_SECONDS = 30
MAX_LOCKOUT_SECONDS = 15 * 60


def passwords_match(supplied: str, expected: str) -> bool:
    return hmac.compare_digest(str(supplied).encode("utf-8"), str(expected).encode("utf-8"))


def lockout_seconds(failures: int) -> int:
    """No delay for the first few misses, then 30s, 60s, 120s … capped at 15 minutes."""
    if failures < FREE_ATTEMPTS:
        return 0
    return min(BASE_LOCKOUT_SECONDS * 2 ** (failures - FREE_ATTEMPTS), MAX_LOCKOUT_SECONDS)


def register_attempt(state: dict, supplied: str, expected: str, now: float | None = None) -> str:
    """
    Check one attempt and update `state` (a session_state-like mapping).
    Returns "ok", "wrong" or "locked".
    """
    now = time.time() if now is None else now
    if state.get("auth_locked_until", 0) > now:
        return "locked"
    if passwords_match(supplied, expected):
        state["auth_ok"] = True
        state["auth_failures"] = 0
        state["auth_locked_until"] = 0
        return "ok"
    failures = state.get("auth_failures", 0) + 1
    state["auth_failures"] = failures
    state["auth_locked_until"] = now + lockout_seconds(failures)
    return "wrong"


def seconds_remaining(state: dict, now: float | None = None) -> int:
    now = time.time() if now is None else now
    return max(0, int(round(state.get("auth_locked_until", 0) - now)))
