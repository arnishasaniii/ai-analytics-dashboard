"""The dashboard summary as text to paste into Slack, Teams, WhatsApp or an email."""

from __future__ import annotations

import re

FORMATS = ("slack", "email", "plain")
_BOLD = re.compile(r"\*\*(.+?)\*\*")


def _bold(text: str, fmt: str) -> str:
    return _BOLD.sub(r"*\1*" if fmt == "slack" else r"\1", text)


def summary_text(fmt: str, title: str, span: str | None, kpis: list, sentences: list,
                 findings: list, link: str | None = None) -> str:
    """kpis: [(label, display, delta_pct or None)]; sentences and findings may contain **bold**."""
    bullet = "•" if fmt == "slack" else "-"
    lines = [f"*{title}*" if fmt == "slack" else title]
    if span:
        lines.append(span)
    lines.append("")
    for label, value, delta in kpis:
        change = ""
        if delta is not None:
            arrow = "▲" if delta >= 0 else "▼"
            change = f" ({arrow} {delta:+.1f}%)" if fmt == "slack" else f" ({delta:+.1f}%)"
        lines.append(f"{bullet} {label}: {f'*{value}*' if fmt == 'slack' else value}{change}")
    if sentences:
        lines += ["", _bold(" ".join(sentences), fmt)]
    if findings:
        lines += ["", "*Findings*" if fmt == "slack" else "Findings"]
        lines += [f"{bullet} {_bold(f, fmt)}" for f in findings[:5]]
    if link:
        lines += ["", (f"<{link}|Open the dashboard>" if fmt == "slack" else f"Open the dashboard: {link}")]
    if fmt == "email":
        lines += ["", "Made with TesseraAnalysis"]
    return "\n".join(lines).strip() + "\n"
