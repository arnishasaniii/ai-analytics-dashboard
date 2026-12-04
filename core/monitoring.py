"""
Optional error reporting with Sentry's free tier (set the SENTRY_DSN secret).

Nothing personal or data-derived is sent: exception messages (which can quote
cell values) and local variables are stripped; only the error type and the
code location remain.
"""

from __future__ import annotations

_initialised = False


def scrub(event: dict, _hint=None) -> dict:
    for exc in (event.get("exception") or {}).get("values", []):
        exc["value"] = ""
        for frame in (exc.get("stacktrace") or {}).get("frames", []):
            frame.pop("vars", None)
    event.pop("request", None)
    event.pop("user", None)
    event.pop("breadcrumbs", None)
    event.pop("extra", None)
    return event


def init_monitoring(dsn: str | None, release: str | None = None) -> bool:
    global _initialised
    if _initialised or not dsn:
        return _initialised
    try:
        import sentry_sdk
    except ImportError:
        return False
    sentry_sdk.init(dsn=dsn, release=release, send_default_pii=False, include_local_variables=False,
                    max_breadcrumbs=0, traces_sample_rate=0.0, before_send=scrub)
    _hook_streamlit()
    _initialised = True
    return True


def _hook_streamlit() -> None:
    """Streamlit catches script errors itself; forward them to Sentry before it shows them."""
    try:
        import streamlit.runtime.scriptrunner.exec_code as exec_code
        original = exec_code.handle_user_script_exception
        if getattr(original, "_tessera", False):
            return

        def wrapped(ex, *args, **kwargs):
            report(ex)
            return original(ex, *args, **kwargs)

        wrapped._tessera = True
        exec_code.handle_user_script_exception = wrapped
    except Exception:          # private API may move between Streamlit versions; reporting is optional
        pass


def report(exc: BaseException) -> None:
    if not _initialised:
        return
    try:
        import sentry_sdk
        sentry_sdk.capture_exception(exc)
    except Exception:
        pass
