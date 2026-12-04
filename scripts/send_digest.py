"""
Send the weekly email digest for saved views (run by .github/workflows/digest.yml).

Configuration comes from environment variables (GitHub Actions secrets):

    DIGESTS         JSON list, e.g.
                    [{"view": "https://<app>/?view=eJy...", "to": ["me@example.com"], "only_on_alert": false,
                      "pdf": true}]
                    "pdf": true attaches the PDF report (the same one the app exports).
    RESEND_API_KEY  free Resend API key (https://resend.com). Without it, emails are only written
                    to digest_out/ as HTML files (a dry run).
    DIGEST_FROM     sender, e.g. "TesseraAnalysis <digest@yourdomain.com>" (a domain verified in Resend;
                    "onboarding@resend.dev" works for sending to your own Resend account address)
    APP_URL         public app address, used for the "Open the dashboard" button

Only views built on a demo dataset or a public Google Sheet can be sent: uploaded files are never stored.

    python scripts/send_digest.py            # uses the environment
    python scripts/send_digest.py --dry-run  # never sends, writes digest_out/*.html
"""

from __future__ import annotations

import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402  (the text helpers read the language from session state)

from core.digest import DigestError, build_email, load_source, prepare, report_pdf  # noqa: E402
from core.loading import LoadError  # noqa: E402
from core.saved import ViewError, decode_view, encode_view  # noqa: E402

EMAIL = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")
OUT = Path("digest_out")


def send(api_key: str, sender: str, to: list, mail: dict, pdf: bytes | None = None) -> None:
    payload = {"from": sender, "to": to, "subject": mail["subject"], "html": mail["html"], "text": mail["text"]}
    if pdf:
        payload["attachments"] = [{"filename": "report.pdf", "content": base64.b64encode(pdf).decode("ascii")}]
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request("https://api.resend.com/emails", data=body, method="POST",
                                 headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                                          "User-Agent": "TesseraAnalysis-digest/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:       # noqa: S310 (fixed Resend host)
        resp.read()


def source_label(view: dict) -> str:
    from ui.i18n import t
    src = view["src"]
    if src["kind"] == "sample":
        return f"{t('sample_' + src['sample'] + '_title')} ({t('sample_suffix')})"
    return src.get("name") or "Google Sheet"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")     # Albanian subjects on a Windows console
    dry = "--dry-run" in sys.argv
    raw = os.environ.get("DIGESTS", "").strip()
    if not raw:
        print("DIGESTS is not set: nothing to send.")
        return 0
    try:
        entries = json.loads(raw)
        assert isinstance(entries, list)
    except (ValueError, AssertionError):
        print("DIGESTS must be a JSON list.")
        return 1
    api_key = os.environ.get("RESEND_API_KEY", "")
    sender = os.environ.get("DIGEST_FROM", "TesseraAnalysis <onboarding@resend.dev>")
    app_url = os.environ.get("APP_URL", "").rstrip("/")
    if dry or not api_key:
        OUT.mkdir(exist_ok=True)
        print("Dry run: writing emails to", OUT.resolve())

    failures = 0
    for n, entry in enumerate(entries, 1):
        label = f"digest {n}"
        try:
            view = decode_view(str(entry.get("view", "")))
            to = [a for a in entry.get("to", []) if isinstance(a, str) and EMAIL.match(a)][:20]
            if not to and not dry and api_key:
                raise ValueError("no valid recipients")
            st.session_state["lang"] = view["lang"]
            data, name = load_source(view)
            prepared = prepare(view, data, name)
            link = f"{app_url}/?view={encode_view(view)}" if app_url else None
            mail = build_email(view, prepared, source_label(view), link)
            if entry.get("only_on_alert") and not mail["alerts"]:
                print(f"{label}: no alerts, skipped")
                continue
            pdf = None
            if entry.get("pdf"):
                try:
                    pdf, _ = report_pdf(view, prepared, source_label(view))
                except Exception as e:                  # the email still goes out without the attachment
                    print(f"{label}: PDF skipped ({type(e).__name__})")
            if dry or not api_key:
                (OUT / f"digest_{n}.html").write_text(mail["html"], encoding="utf-8")
                if pdf:
                    (OUT / f"digest_{n}.pdf").write_bytes(pdf)
                print(f"{label}: written ({mail['subject']})" + (" + PDF" if pdf else ""))
            else:
                send(api_key, sender, to, mail, pdf)
                print(f"{label}: sent to {len(to)} recipient(s)")     # addresses are not logged
        except (ViewError, DigestError, LoadError, ValueError, urllib.error.URLError, OSError) as e:
            failures += 1
            code = getattr(e, "code", None) or type(e).__name__
            print(f"{label}: failed ({code})")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
