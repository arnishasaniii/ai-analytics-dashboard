"""
Branded PDF report.

Charts are rendered with matplotlib (pure Python, no headless browser), so
export works the same locally and on Streamlit Cloud. The bundled DejaVu Sans
font covers Albanian characters (ë, ç) and the euro sign.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"

NAVY = (15, 27, 45)
INK = (15, 27, 45)
INK_2 = (71, 84, 103)
MUTED = (98, 107, 126)
BORDER = (228, 231, 236)
ACCENT = (42, 120, 214)
GOOD = (6, 118, 71)
BAD = (180, 35, 24)
TAG = {"opportunity": ((231, 246, 236), GOOD), "risk": ((253, 236, 236), BAD), "info": ((234, 242, 252), (37, 106, 191))}
HEX = {"accent": "#2A78D6", "ink": "#0F1B2D", "muted": "#626B7E", "grid": "#EEF0F3", "other": "#B4BAC5"}


@dataclass
class ReportData:
    title: str
    app_name: str
    source_label: str
    date_span: str | None
    filters: list = field(default_factory=list)          # human-readable filter strings
    kpis: list = field(default_factory=list)             # (label, display, delta_pct or None, higher_is_better)
    insights: list = field(default_factory=list)         # (kind, tag_label, headline, text)
    trend: pd.Series | None = None
    trend_label: str = ""
    partial_last: bool = False
    forecast: object | None = None                       # core.forecast.Forecast
    forecast_history: pd.Series | None = None            # complete periods the forecast was fitted on
    forecast_label: str = ""                             # e.g. "Forecast (Holt-Winters)"
    generated: str | None = None                         # localised timestamp; defaults to now
    categories: pd.Series | None = None
    category_label: str = ""
    labels: dict = field(default_factory=dict)            # translated section titles
    notes: list = field(default_factory=list)            # (ISO date, text): the user's dated notes
    goal: str | None = None                              # e.g. "Month goal 100k: 62% done, on pace"
    reconciliation: list = field(default_factory=list)   # (label, amount text, kind): how the numbers add up
    reconciliation_note: str = ""                        # left-out rows, difference vs store totals


def note_lines(notes: list) -> str:
    out = []
    for when, text in notes:
        try:
            when = pd.Timestamp(when).strftime("%d %b %Y")
        except (ValueError, TypeError):
            pass
        out.append(f"{when}: {text}")
    return "; ".join(out)


DEFAULT_LABELS = {
    "kpis": "Key figures", "findings": "Findings", "charts": "Charts", "filters": "Filters",
    "no_filters": "None (all data)", "generated": "Generated", "page": "Page", "of": "of",
    "trend": "{metric} over time", "top": "Top {category}", "forecast": "Forecast",
    "incomplete": "Incomplete period", "notes": "Notes", "goal": "Goal",
    "reconciliation": "How the numbers add up",
}


def _matplotlib():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": HEX["grid"],
                         "axes.labelcolor": HEX["muted"], "xtick.color": HEX["muted"], "ytick.color": HEX["muted"]})
    return plt


def _short(v, _pos=None):
    a = abs(v)
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if a >= div:
            return f"{v / div:.1f}{suf}"
    return f"{v:,.0f}"


def _clean_axes(ax, grid_axis="y"):
    from matplotlib.ticker import FuncFormatter
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#D0D5DD")
    ax.grid(axis=grid_axis, color=HEX["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    (ax.yaxis if grid_axis == "y" else ax.xaxis).set_major_formatter(FuncFormatter(_short))


def render_trend_png(series: pd.Series, path: str, forecast=None, partial_last=False,
                     forecast_label: str = "Forecast", partial_label: str = "Incomplete period",
                     marks: list | None = None) -> None:
    plt = _matplotlib()
    fig, ax = plt.subplots(figsize=(9, 3.2), dpi=160)
    if marks and len(series):
        lo, hi = series.index.min(), series.index.max()
        for when in marks:
            when = pd.Timestamp(when)
            if lo <= when <= hi:
                ax.axvline(when, color=HEX["muted"], linestyle=":", linewidth=1, zorder=1)
    ax.plot(series.index, series.values, color=HEX["accent"], linewidth=2)
    ax.fill_between(series.index, series.values, color=HEX["accent"], alpha=0.08)
    if partial_last and len(series):
        ax.scatter([series.index[-1]], [series.values[-1]], s=40, facecolor="white",
                   edgecolor=HEX["accent"], linewidth=1.5, zorder=3, label=partial_label)
    if forecast is not None:
        idx = forecast.values.index
        ax.plot([series.index[-1], *idx], [series.values[-1], *forecast.values.values],
                color=HEX["accent"], linewidth=2, linestyle="--", label=forecast_label)
        if forecast.lower is not None:
            ax.fill_between(idx, forecast.lower.values, forecast.upper.values, color=HEX["accent"], alpha=0.12)
    if partial_last or forecast is not None:
        ax.legend(frameon=False, loc="upper left", fontsize=8)
    _clean_axes(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def render_bars_png(values: pd.Series, path: str) -> None:
    plt = _matplotlib()
    s = values.iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 0.32 * len(s) + 0.8), dpi=160)
    colors = [HEX["other"] if str(i) == "Other" else HEX["accent"] for i in s.index]
    ax.barh([str(i) for i in s.index], s.values, color=colors, height=0.62)
    for y, v in enumerate(s.values):
        ax.text(v, y, "  " + _short(v), va="center", fontsize=8, color=HEX["muted"])
    _clean_axes(ax, grid_axis="x")
    ax.tick_params(axis="y", labelcolor=HEX["ink"])
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


class _Report:
    def __init__(self, data: ReportData):
        from fpdf import FPDF

        order = {"risk": 0, "opportunity": 1, "info": 2}
        data.insights = sorted(data.insights, key=lambda i: order.get(i[0], 3))
        self.d = data
        self.lb = {**DEFAULT_LABELS, **data.labels}
        lb = self.lb
        app_name = data.app_name

        class PDF(FPDF):
            def footer(self):
                self.set_y(-12)
                self.set_font("DejaVu", "", 8)
                self.set_text_color(*MUTED)
                self.cell(0, 6, app_name, align="L")
                self.set_x(self.l_margin)
                self.cell(0, 6, f"{lb['page']} {self.page_no()} {lb['of']} {{nb}}", align="R")

        pdf = PDF(format="A4")
        pdf.add_font("DejaVu", "", str(FONT_DIR / "DejaVuSans.ttf"))
        pdf.add_font("DejaVu", "B", str(FONT_DIR / "DejaVuSans-Bold.ttf"))
        pdf.set_margins(16, 16, 16)
        pdf.set_auto_page_break(auto=True, margin=18)
        pdf.add_page()
        self.pdf = pdf
        self.warnings = []
        self.width = pdf.w - pdf.l_margin - pdf.r_margin

    # -- blocks
    def cover(self):
        pdf, d = self.pdf, self.d
        pdf.set_fill_color(*NAVY)
        pdf.rect(0, 0, pdf.w, 46, style="F")
        pdf.set_fill_color(*ACCENT)
        pdf.rect(16, 12, 7, 7, style="F", round_corners=True, corner_radius=1.5)
        pdf.set_xy(16, 12)
        pdf.set_font("DejaVu", "B", 9)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(7, 7, d.app_name[:1], align="C")
        pdf.set_xy(26, 12)
        pdf.cell(0, 7, d.app_name)
        pdf.set_xy(16, 23)
        pdf.set_font("DejaVu", "B", 20)
        pdf.cell(0, 10, d.title)
        pdf.set_xy(16, 34)
        pdf.set_font("DejaVu", "", 9)
        pdf.set_text_color(200, 210, 225)
        meta = [d.source_label]
        if d.date_span:
            meta.append(d.date_span)
        meta.append(f"{self.lb['generated']} {d.generated or datetime.now().strftime('%d %b %Y %H:%M')}")
        pdf.cell(0, 6, "  ·  ".join(meta))
        pdf.set_xy(16, 52)
        pdf.set_text_color(*INK_2)
        pdf.set_font("DejaVu", "B", 8.5)
        pdf.cell(18, 5, f"{self.lb['filters']}:")
        pdf.set_font("DejaVu", "", 8.5)
        pdf.multi_cell(self.width - 18, 5, "; ".join(d.filters) if d.filters else self.lb["no_filters"],
                       new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)
        extra = ([(self.lb["goal"], d.goal)] if d.goal else []) + (
            [(self.lb["notes"], note_lines(d.notes))] if d.notes else [])
        for head, text in extra:
            pdf.set_text_color(*INK_2)
            pdf.set_font("DejaVu", "B", 8.5)
            pdf.cell(18, 5, f"{head}:")
            pdf.set_font("DejaVu", "", 8.5)
            pdf.multi_cell(self.width - 18, 5, text, new_x="LMARGIN", new_y="NEXT")
        if extra:
            pdf.ln(3)

    def _fit(self, text, width):
        """Truncate text with an ellipsis so it fits the current font in `width` mm."""
        if self.pdf.get_string_width(text) <= width:
            return text
        while text and self.pdf.get_string_width(text + "…") > width:
            text = text[:-1]
        return text.rstrip() + "…"

    def heading(self, text):
        pdf = self.pdf
        pdf.set_font("DejaVu", "B", 12)
        pdf.set_text_color(*INK)
        pdf.cell(0, 8, text, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

    def kpi_grid(self):
        if not self.d.kpis:
            return
        pdf = self.pdf
        self.heading(self.lb["kpis"])
        n = len(self.d.kpis)
        gap = 4
        w = (self.width - gap * (n - 1)) / n
        h = 24
        y = pdf.get_y()
        for i, (label, display, delta, higher_is_better) in enumerate(self.d.kpis):
            x = pdf.l_margin + i * (w + gap)
            pdf.set_draw_color(*BORDER)
            pdf.rect(x, y, w, h, style="D", round_corners=True, corner_radius=2.5)
            pdf.set_xy(x + 4, y + 3)
            pdf.set_font("DejaVu", "", 7.5)
            pdf.set_text_color(*INK_2)
            pdf.cell(w - 8, 4, self._fit(label, w - 8))
            pdf.set_xy(x + 4, y + 8)
            pdf.set_font("DejaVu", "B", 15)
            pdf.set_text_color(*INK)
            pdf.cell(w - 8, 8, display)
            if delta is not None:
                good = (delta >= 0) == higher_is_better
                color = MUTED if abs(delta) < 0.05 else (GOOD if good else BAD)
                arrow = "" if abs(delta) < 0.05 else ("▲ " if delta > 0 else "▼ ")
                pdf.set_xy(x + 4, y + 17)
                pdf.set_font("DejaVu", "B", 7.5)
                pdf.set_text_color(*color)
                pdf.cell(w - 8, 4, f"{arrow}{delta:+.1f}%")
        pdf.set_y(y + h + 6)

    def reconciliation(self):
        d = self.d
        if not d.reconciliation:
            return
        pdf = self.pdf
        if pdf.get_y() + 12 + 6 * len(d.reconciliation) > pdf.h - 20:
            pdf.add_page()
        self.heading(self.lb["reconciliation"])
        label_w, amount_w = 70, 35
        for label, amount, kind in d.reconciliation:
            strong = kind in ("result", "total")
            if strong:
                pdf.set_draw_color(*BORDER)
                pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + label_w + amount_w, pdf.get_y())
            pdf.set_font("DejaVu", "B" if strong else "", 9)
            pdf.set_text_color(*(INK if strong else INK_2))
            pdf.cell(label_w, 6, label)
            pdf.cell(amount_w, 6, amount, align="R", new_x="LMARGIN", new_y="NEXT")
        if d.reconciliation_note:
            pdf.ln(1)
            pdf.set_font("DejaVu", "", 8)
            pdf.set_text_color(*INK_2)
            pdf.multi_cell(self.width, 4.2, d.reconciliation_note, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

    def insight_cards(self):
        if not self.d.insights:
            return
        pdf = self.pdf
        self.heading(self.lb["findings"])
        gap = 4
        w = (self.width - gap) / 2
        col = 0
        row_top = pdf.get_y()
        row_bottom = row_top
        for kind, tag, headline, text in self.d.insights:
            # measure height
            pdf.set_font("DejaVu", "", 8.5)
            lines = pdf.multi_cell(w - 8, 4.4, text, dry_run=True, output="LINES", markdown=True, align="L")
            h = 20 + 4.4 * len(lines)
            if col == 0 and row_top + h > pdf.h - 20:
                pdf.add_page()
                row_top = row_bottom = pdf.get_y()
            x = pdf.l_margin + col * (w + gap)
            y = row_top
            pdf.set_draw_color(*BORDER)
            pdf.rect(x, y, w, h, style="D", round_corners=True, corner_radius=2.5)
            bg, fg = TAG.get(kind, TAG["info"])
            pdf.set_font("DejaVu", "B", 6.5)
            tw = pdf.get_string_width(tag.upper()) + 5
            pdf.set_fill_color(*bg)
            pdf.rect(x + 4, y + 3.5, tw, 4.5, style="F", round_corners=True, corner_radius=2)
            pdf.set_xy(x + 4, y + 3.5)
            pdf.set_text_color(*fg)
            pdf.cell(tw, 4.5, tag.upper(), align="C")
            pdf.set_xy(x + 4, y + 9)
            pdf.set_font("DejaVu", "B", 14)
            pdf.set_text_color(*INK)
            pdf.cell(w - 8, 7, headline)
            pdf.set_xy(x + 4, y + 17)
            pdf.set_font("DejaVu", "", 8.5)
            pdf.set_text_color(*INK_2)
            pdf.multi_cell(w - 8, 4.4, text, markdown=True, align="L")
            row_bottom = max(row_bottom, y + h)
            col += 1
            if col == 2:
                col = 0
                row_top = row_bottom + gap
        pdf.set_y((row_bottom if col else row_top - gap) + 6)

    def chart(self, title, render, *args, **kwargs):
        pdf = self.pdf
        fd, path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        try:
            render(*args, path, **kwargs)
            from PIL import Image
            with Image.open(path) as im:
                ratio = im.height / im.width
            h = self.width * ratio
            if pdf.get_y() + h + 12 > pdf.h - 18:
                pdf.add_page()
            pdf.set_font("DejaVu", "B", 10)
            pdf.set_text_color(*INK)
            pdf.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")
            pdf.image(path, w=self.width)
            pdf.ln(5)
        except Exception as e:
            self.warnings.append(f"The chart '{title}' could not be added to the PDF ({type(e).__name__}: {e}).")
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    def build(self) -> tuple[bytes, list]:
        d, lb = self.d, self.lb
        self.cover()
        self.kpi_grid()
        self.reconciliation()
        self.insight_cards()
        if d.trend is not None and len(d.trend) > 1:
            self.chart(lb["trend"].format(metric=d.trend_label), render_trend_png, d.trend,
                       partial_last=d.partial_last, partial_label=lb["incomplete"],
                       marks=[w for w, _ in d.notes] or None)
        if d.categories is not None and len(d.categories) > 0:
            self.chart(lb["top"].format(category=d.category_label), render_bars_png, d.categories)
        history = d.forecast_history if d.forecast_history is not None else d.trend
        if d.forecast is not None and history is not None:
            label = d.forecast_label or f"{lb['forecast']} ({d.forecast.method})"
            self.chart(label, render_trend_png, history, forecast=d.forecast, forecast_label=label)
        return bytes(self.pdf.output()), self.warnings


def build_report(data: ReportData) -> tuple[bytes, list]:
    return _Report(data).build()


def generate_pdf_report(kpi_values, insights, ts, metric_label) -> tuple[bytes, list]:
    """Minimal report from plain values (kept for simple callers and tests)."""
    data = ReportData(title="Data report", app_name="Report", source_label="", date_span=None,
                      kpis=[(label, value, None, True) for label, value in kpi_values],
                      insights=[("info", "Info", "", str(i)) for i in insights],
                      trend=ts, trend_label=metric_label)
    return build_report(data)
