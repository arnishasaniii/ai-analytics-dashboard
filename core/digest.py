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
from core.insights import by_importance, fmt_num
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


def week_change(data, cfg) -> dict | None:
    """The last 7 days of data against the 7 before: what changed since last week's email."""
    if not (cfg.date_col and cfg.date_col in data.columns) or data[cfg.date_col].dropna().empty:
        return None
    d = data.dropna(subset=[cfg.date_col])
    end = d[cfg.date_col].max().normalize() + pd.Timedelta(days=1)
    cur = d[(d[cfg.date_col] >= end - pd.Timedelta(days=7)) & (d[cfg.date_col] < end)]
    prev = d[(d[cfg.date_col] >= end - pd.Timedelta(days=14)) & (d[cfg.date_col] < end - pd.Timedelta(days=7))]
    if prev.empty or cur.empty:
        return None

    def total(x):
        if not cfg.metric_col:
            return float(len(x))
        return float(x[cfg.metric_col].sum() if cfg.agg == "sum" else x[cfg.metric_col].mean())
    a, b = total(prev), total(cur)
    movers = []
    if cfg.category_col and cfg.metric_col and cfg.agg == "sum":
        ch = (cur.groupby(cfg.category_col)[cfg.metric_col].sum()
              .sub(prev.groupby(cfg.category_col)[cfg.metric_col].sum(), fill_value=0))
        ch = ch[ch != 0]
        movers = [(str(k), float(v)) for k, v in ch.reindex(ch.abs().sort_values(ascending=False).index).head(3).items()]
    return {"current": b, "previous": a, "pct": (b - a) / abs(a) * 100 if a else None,
            "start": (end - pd.Timedelta(days=7)), "end": end - pd.Timedelta(days=1), "movers": movers}


def bars_html(values, color: str = "#2A78D6", height: int = 60) -> str:
    """A tiny bar chart made of table cells: works in every email client (no images, no SVG)."""
    vals = [float(v) for v in values if v == v]
    if len(vals) < 2 or max(vals) <= 0:
        return ""
    top = max(vals)
    cells = "".join(
        f'<td style="vertical-align:bottom;padding:0 2px"><div style="width:16px;height:{max(2, round(v / top * height))}px;'
        f'background:{color if i == len(vals) - 1 else "#9EC5F4"};border-radius:2px 2px 0 0"></div></td>'
        for i, v in enumerate(vals))
    return f'<table role="presentation" style="border-collapse:collapse;height:{height}px"><tr>{cells}</tr></table>'


def goal_text_for(view: dict, p: Prepared) -> str | None:
    """The saved view's goal (month / quarter / year total) as one line, or None."""
    goal = view.get("goal")
    if not (goal and p.cfg.date_col and p.cfg.metric_col and p.cfg.agg == "sum"):
        return None
    from core.business import goal_status
    from ui.views_biz import goal_text
    gs = goal_status(p.data, p.cfg.date_col, p.cfg.metric_col, goal["period"], goal["amount"])
    return goal_text(gs) if gs else None


def report_pdf(view: dict, p: Prepared, source_label: str) -> tuple[bytes, list]:
    """The same PDF report the app exports, for attaching to the email."""
    from datetime import datetime

    from core.analysis import top_n_with_other
    from core.forecast import backtest_mae, holt_winters_forecast, linear_forecast
    from reports.pdf import ReportData, build_report
    from ui.i18n import fmt_date, insight_text, kpi_label, t
    a, labels = p.analysis, p.cfg.labels()
    ps = a.period_series
    fc = None
    if ps is not None and len(ps.complete) >= 6:
        fc = linear_forecast(ps.complete, periods_ahead=4)
        try:                                       # same choice as the app: the lower back-test error wins
            hw = holt_winters_forecast(ps.complete, p.granularity, periods_ahead=4)
            scores = backtest_mae(ps.complete, p.granularity)
            if hw is not None and scores.get(hw.method, float("inf")) < scores.get(fc.method if fc else "", float("inf")):
                fc = hw
        except Exception:
            pass
    tags = {"opportunity": t("tag_opportunity"), "risk": t("tag_risk"), "info": t("tag_info")}
    span = f"{fmt_date(a.date_span[0])} – {fmt_date(a.date_span[1])}" if a.date_span else None
    data = ReportData(
        title=t("report_title"), app_name="TesseraAnalysis", source_label=source_label, date_span=span,
        kpis=[(kpi_label(k, labels, p.cfg.agg), k.display, k.delta_pct, k.higher_is_better) for k in a.kpis],
        insights=[(i.kind, tags[i.kind], i.headline, insight_text(i, labels, p.granularity)) for i in a.insights],
        trend=ps.values if ps is not None else None, trend_label=labels.metric,
        partial_last=bool(ps and ps.partial_last), forecast=fc,
        forecast_history=ps.complete if ps is not None else None,
        generated=f"{fmt_date(datetime.now())} {datetime.now():%H:%M}",
        categories=top_n_with_other(a.category_table, 10) if a.category_table is not None else None,
        category_label=labels.category.lower(),
        notes=[(n["date"], n["text"]) for n in view.get("notes") or []],
        goal=goal_text_for(view, p),
    )
    return build_report(data)


def build_email(view: dict, p: Prepared, source_label: str, link: str | None) -> dict:
    """Subject, plain text and HTML in the view's language. Text helpers come from ui.i18n."""
    from ui.i18n import alert_message, brief_sentences, fmt_date, insight_text, kpi_label, t
    a, labels = p.analysis, p.cfg.labels()
    hits = alerts.check(view["alerts"], a.comparison)
    from ui.i18n import period_label
    period = None
    if a.comparison is not None:
        period = period_label(a.comparison.current_start, p.granularity)
    alert_lines = [alert_message(rule, actual, labels.metric, period or "") for rule, actual in hits]
    kpis = [(kpi_label(k, labels, p.cfg.agg), k.display, k.delta_pct) for k in a.kpis]
    brief = brief_sentences(a, labels, p.granularity, p.cfg.agg)
    findings = [insight_text(i, labels, p.granularity) for i in by_importance(a.insights) if i.key != "none"][:5]
    span = f"{fmt_date(a.date_span[0])} – {fmt_date(a.date_span[1])}" if a.date_span else ""
    week = week_change(p.data, p.cfg)
    metric_name = labels.metric if p.cfg.metric_col else t("records")
    week_line = None
    if week:
        week_line = (f"{metric_name}, {fmt_date(week['start'])} – {fmt_date(week['end'])}: **{fmt_num(week['current'])}**"
                     + (f" ({week['pct']:+.1f}% vs the 7 days before)" if week["pct"] is not None else ""))
        if week["movers"]:
            week_line += ". Biggest changes: " + ", ".join(
                f"{name} {'+' if v >= 0 else '−'}{fmt_num(abs(v))}" for name, v in week["movers"])
    ps = a.period_series
    trend = ps.complete.tail(12) if ps is not None else None
    goal_line = goal_text_for(view, p)

    subject = t("dg_subject", source=source_label) + (f" · {t('dg_alerts_n', n=len(hits))}" if hits else "")
    plain = [subject, span, ""]
    if alert_lines:
        plain += [t("dg_alerts")] + [f"! {x}" for x in alert_lines] + [""]
    if goal_line:
        plain += [t("goal_section"), goal_line, ""]
    if week_line:
        plain += ["Since last week", week_line.replace("**", ""), ""]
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
    if goal_line:
        parts.append('<div style="background:#ECFDF3;border:1px solid #ABEFC6;border-radius:8px;padding:12px 16px;'
                     f'margin-bottom:16px"><b>{html.escape(t("goal_section"))}</b>'
                     f'<div style="margin-top:4px">{html.escape(goal_line)}</div></div>')
    if week_line:
        parts.append('<div style="background:#F2F7FE;border:1px solid #CDE2FB;border-radius:8px;padding:12px 16px;'
                     f'margin-bottom:16px"><b>Since last week</b><div style="margin-top:4px">{_rich(week_line)}</div></div>')
    parts.append('<table style="border-collapse:separate;border-spacing:8px;margin:0 -8px 8px"><tr>'
                 + "".join(kpi_cell(*k) for k in kpis) + "</tr></table>")
    chart = bars_html(trend.tolist()) if trend is not None else ""
    if chart:
        first, last = trend.index[0], trend.index[-1]
        parts.append(f'<div style="margin:8px 0 16px"><div style="color:#475467;font-size:12px;margin-bottom:6px">'
                     f'{html.escape(metric_name)} · {html.escape(period_label(first, p.granularity))} – '
                     f'{html.escape(period_label(last, p.granularity))}</div>{chart}</div>')
    parts.append(f'<p style="line-height:1.6">{" ".join(_rich(s) for s in brief)}</p>')
    if findings:
        parts.append(f'<h3 style="margin:20px 0 6px">{html.escape(t("findings"))}</h3><ul style="padding-left:18px;'
                     f'line-height:1.6">{"".join(f"<li>{_rich(f)}</li>" for f in findings)}</ul>')
    if link:
        parts.append(f'<p style="margin:24px 0"><a href="{html.escape(link, quote=True)}" style="background:#2A78D6;'
                     f'color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none">'
                     f'{html.escape(t("dg_open"))}</a></p>')
    parts.append(f'<p style="color:#626B7E;font-size:12px">{html.escape(t("dg_footer"))}</p></div>')
    return {"subject": subject, "text": "\n".join(plain), "html": "".join(parts), "alerts": len(hits)}
