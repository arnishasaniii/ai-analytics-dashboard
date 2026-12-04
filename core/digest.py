"""
Email digest: rebuild a saved view from its source (a demo dataset or a
public Google Sheet) and write a short summary email: key figures, the
written summary, triggered alerts and the top findings.

Used by scripts/send_digest.py (run weekly by GitHub Actions). Uploaded files
are never stored, so views built on them can't be sent as digests.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

import pandas as pd

from core import alerts
from core.analysis import ColumnConfig, Filters, apply_filters, run_analysis
from core.cleaning import clean_data
from core.loading import SAMPLES, fetch_google_sheet, read_sample, read_table
from core.metrics import GRANULARITIES, auto_granularity
from core.transform import apply_ops


class DigestError(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class Prepared:
    cfg: ColumnConfig
    granularity: str
    data: pd.DataFrame
    analysis: object
    filters: Filters


def load_source(view: dict) -> tuple[bytes, str]:
    src = view["src"]
    if src["kind"] == "sample" and src.get("sample") in SAMPLES:
        return read_sample(src["sample"])
    if src["kind"] == "gsheet":
        return fetch_google_sheet(src["url"]), "google_sheet.csv"
    raise DigestError("no_source")               # uploaded files are not kept anywhere


def prepare(view: dict, data: bytes, file_name: str) -> Prepared:
    df, _ = clean_data(read_table(data, file_name), fmcg_mode=view["fmcg"])
    if view["ops"]:
        df = apply_ops(df, view["ops"])
    cfg = ColumnConfig(**view["cfg"])
    missing = [c for k, c in vars(cfg).items() if k != "agg" and c and c not in df.columns]
    if missing:
        raise DigestError("columns_changed")
    date_range = None
    if view["dates"] and cfg.date_col and df[cfg.date_col].notna().any():
        start, end = (pd.Timestamp(d) for d in view["dates"])
        if view["to_latest"]:
            end = df[cfg.date_col].max().normalize()
        date_range = (start.date(), end.date())

    def picked(col, values, top):
        if not col:
            return None
        if values:
            present = set(df[col].astype(str))
            return tuple(v for v in values if v in present) or None
        if top != "all" and cfg.metric_col:
            ranked = df.groupby(col)[cfg.metric_col].sum().sort_values(ascending=False)
            return tuple(ranked.index[:int(top)].astype(str))
        return None

    flt = Filters(date_range=date_range, categories=picked(cfg.category_col, view["cat"], view["top_cat"]),
                  segments=picked(cfg.segment_col, view["seg"], view["top_seg"]))
    filtered = apply_filters(df, cfg, flt)
    if filtered.empty:
        raise DigestError("no_rows")
    gran = view["gran"] if view["gran"] in GRANULARITIES else (
        auto_granularity(filtered[cfg.date_col]) if cfg.date_col else "week")
    return Prepared(cfg=cfg, granularity=gran, data=filtered, analysis=run_analysis(filtered, cfg, gran),
                    filters=flt)


def _rich(text: str) -> str:
    """Escape, then turn **bold** into <b>."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text))


def build_email(view: dict, p: Prepared, source_label: str, link: str | None) -> dict:
    """Subject, plain text and HTML in the view's language. Text helpers come from ui.i18n."""
    from ui.i18n import alert_message, brief_sentences, fmt_date, insight_text, kpi_label, t
    a, labels = p.analysis, p.cfg.labels()
    hits = alerts.check(view["alerts"], a.comparison)
    period = None
    if a.comparison is not None:
        from ui.i18n import period_label
        period = period_label(a.comparison.current_start, p.granularity)
    alert_lines = [alert_message(rule, actual, labels.metric, period or "") for rule, actual in hits]
    kpis = [(kpi_label(k, labels, p.cfg.agg), k.display, k.delta_pct) for k in a.kpis]
    brief = brief_sentences(a, labels, p.granularity, p.cfg.agg)
    findings = [insight_text(i, labels, p.granularity) for i in a.insights if i.key != "none"][:5]
    span = f"{fmt_date(a.date_span[0])} – {fmt_date(a.date_span[1])}" if a.date_span else ""

    subject = t("dg_subject", source=source_label) + (f" · {t('dg_alerts_n', n=len(hits))}" if hits else "")
    plain = [subject, span, ""]
    if alert_lines:
        plain += [t("dg_alerts")] + [f"! {x}" for x in alert_lines] + [""]
    plain += [f"{l}: {v}" + (f" ({d:+.1f}%)" if d is not None else "") for l, v, d in kpis] + [""]
    plain += [" ".join(brief).replace("**", ""), ""]
    if findings:
        plain += [t("findings")] + [f"- {f.replace('**', '')}" for f in findings] + [""]
    if link:
        plain += [f"{t('dg_open')}: {link}"]
    plain += ["", t("dg_footer")]

    def kpi_cell(l, v, d):
        delta = ""
        if d is not None:
            color = "#067647" if d >= 0 else "#B42318"
            delta = f'<div style="color:{color};font-size:13px">{d:+.1f}%</div>'
        return (f'<td style="padding:12px 16px;border:1px solid #E4E7EC;border-radius:8px;vertical-align:top">'
                f'<div style="color:#475467;font-size:12px">{html.escape(l)}</div>'
                f'<div style="font-size:22px;font-weight:600;color:#0F1B2D">{html.escape(v)}</div>{delta}</td>')

    parts = [
        '<div style="font-family:Inter,Segoe UI,Arial,sans-serif;max-width:640px;margin:auto;color:#0F1B2D">',
        f'<h2 style="margin:0 0 4px">{html.escape(t("dg_title"))}</h2>',
        f'<div style="color:#475467;font-size:13px;margin-bottom:16px">{html.escape(source_label)}'
        f'{" · " + html.escape(span) if span else ""}</div>',
    ]
    if alert_lines:
        parts.append('<div style="background:#FEF3F2;border:1px solid #FECDCA;border-radius:8px;padding:12px 16px;'
                     f'margin-bottom:16px"><b>{html.escape(t("dg_alerts"))}</b><ul style="margin:6px 0 0 18px;'
                     f'padding:0">{"".join(f"<li>{_rich(x)}</li>" for x in alert_lines)}</ul></div>')
    parts.append('<table style="border-collapse:separate;border-spacing:8px;margin:0 -8px 8px"><tr>'
                 + "".join(kpi_cell(*k) for k in kpis) + "</tr></table>")
    parts.append(f'<p style="line-height:1.6">{" ".join(_rich(s) for s in brief)}</p>')
    if findings:
        parts.append(f'<h3 style="margin:20px 0 6px">{html.escape(t("findings"))}</h3><ul style="padding-left:18px;'
                     f'line-height:1.6">{"".join(f"<li>{_rich(f)}</li>" for f in findings)}</ul>')
    if link:
        parts.append(f'<p style="margin:24px 0"><a href="{html.escape(link, quote=True)}" style="background:#2A78D6;'
                     f'color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none">'
                     f'{html.escape(t("dg_open"))}</a></p>')
    parts.append(f'<p style="color:#8A94A6;font-size:12px">{html.escape(t("dg_footer"))}</p></div>')
    return {"subject": subject, "text": "\n".join(plain), "html": "".join(parts), "alerts": len(hits)}
