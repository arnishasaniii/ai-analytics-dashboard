"""
PowerPoint deck from the same data as the PDF report: title, key figures with
the written summary, findings, then one chart per slide. Charts are rendered
with matplotlib (shared with the PDF), so it works on Streamlit Cloud too.
"""

from __future__ import annotations

import io
import os
import re
import tempfile

from reports.pdf import (BAD, DEFAULT_LABELS, GOOD, INK, INK_2, MUTED, TAG, ReportData, note_lines, render_bars_png,
                         render_trend_png)

ACCENT = (42, 120, 214)
FONT = "Calibri"


def _rgb(c):
    from pptx.dml.color import RGBColor
    return RGBColor(*c)


def _plain(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", str(text))


def _text(slide, x, y, w, h, text, size=14, color=INK, bold=False, wrap=True):
    from pptx.util import Pt
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    run.font.size, run.font.bold, run.font.name = Pt(size), bold, FONT
    run.font.color.rgb = _rgb(color)
    return tf


def _rich_paragraph(p, text: str, size: int, color=INK):
    """**bold** segments become bold runs."""
    from pptx.util import Pt
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", str(text))):
        if not part:
            continue
        r = p.add_run()
        r.text = part
        r.font.size, r.font.name, r.font.bold = Pt(size), FONT, i % 2 == 1
        r.font.color.rgb = _rgb(color)


def _header(slide, title, subtitle=None):
    from pptx.util import Inches
    _text(slide, Inches(0.6), Inches(0.35), Inches(12), Inches(0.6), title, size=26, bold=True)
    if subtitle:
        _text(slide, Inches(0.6), Inches(0.95), Inches(12), Inches(0.4), subtitle, size=13, color=MUTED)


def build_deck(data: ReportData, summary: list | None = None) -> tuple[bytes, list]:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Inches, Pt

    lb = {**DEFAULT_LABELS, **data.labels}
    warnings = []
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    span = " · ".join(x for x in [data.source_label, data.date_span] if x)

    # 1. title
    s = prs.slides.add_slide(blank)
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.18))
    band.fill.solid()
    band.fill.fore_color.rgb = _rgb(ACCENT)
    band.line.fill.background()
    _text(s, Inches(0.8), Inches(2.4), Inches(11.5), Inches(1.0), data.title, size=40, bold=True)
    _text(s, Inches(0.8), Inches(3.4), Inches(11.5), Inches(0.6), span, size=18, color=INK_2)
    filters = "; ".join(data.filters) if data.filters else lb["no_filters"]
    _text(s, Inches(0.8), Inches(4.1), Inches(11.5), Inches(0.5), f"{lb['filters']}: {filters}", size=13,
          color=MUTED)
    extra = ([f"{lb['goal']}: {data.goal}"] if data.goal else []) + (
        [f"{lb['notes']}: {note_lines(data.notes)}"] if data.notes else [])
    for n, line in enumerate(extra):
        _text(s, Inches(0.8), Inches(4.6 + 0.5 * n), Inches(11.5), Inches(0.5), line, size=13, color=MUTED)
    foot = f"{data.app_name}" + (f" · {lb['generated']} {data.generated}" if data.generated else "")
    _text(s, Inches(0.8), Inches(6.6), Inches(11.5), Inches(0.4), foot, size=11, color=MUTED)

    # 2. key figures + summary
    s = prs.slides.add_slide(blank)
    _header(s, lb["kpis"], span)
    kpis = data.kpis[:4]
    if kpis:
        gap, width = Inches(0.25), (prs.slide_width - Inches(1.2) - Inches(0.25) * (len(kpis) - 1)) / len(kpis)
        for i, (label, display, delta, higher_good) in enumerate(kpis):
            x = Inches(0.6) + (width + gap) * i
            card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, Inches(1.6), width, Inches(1.6))
            card.adjustments[0] = 0.08
            card.fill.solid()
            card.fill.fore_color.rgb = _rgb((255, 255, 255))
            card.line.color.rgb = _rgb((228, 231, 236))
            card.shadow.inherit = False
            _text(s, x + Inches(0.2), Inches(1.7), width - Inches(0.4), Inches(0.4), label, size=13, color=INK_2)
            _text(s, x + Inches(0.2), Inches(2.05), width - Inches(0.4), Inches(0.6), display, size=28, bold=True)
            if delta is not None:
                good = (delta >= 0) == bool(higher_good)
                _text(s, x + Inches(0.2), Inches(2.7), width - Inches(0.4), Inches(0.4), f"{delta:+.1f}%",
                      size=13, color=GOOD if good else BAD, bold=True)
    if summary:
        box = s.shapes.add_textbox(Inches(0.6), Inches(3.6), Inches(12.1), Inches(3.4))
        box.text_frame.word_wrap = True
        _rich_paragraph(box.text_frame.paragraphs[0], " ".join(summary), 16)

    # 3. findings
    if data.insights:
        s = prs.slides.add_slide(blank)
        _header(s, lb["findings"])
        order = {"risk": 0, "opportunity": 1, "info": 2}
        items = sorted(data.insights, key=lambda i: order.get(i[0], 3))[:6]
        for n, (kind, tag, headline, text) in enumerate(items):
            col, row = n % 2, n // 2
            x, y = Inches(0.6) + Inches(6.2) * col, Inches(1.5) + Inches(1.9) * row
            bg, fg = TAG.get(kind, TAG["info"])
            pill = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, Inches(1.4), Inches(0.32))
            pill.fill.solid()
            pill.fill.fore_color.rgb = _rgb(bg)
            pill.line.fill.background()
            pill.shadow.inherit = False
            tf = pill.text_frame
            tf.paragraphs[0].text = tag.upper()
            tf.paragraphs[0].runs[0].font.size = Pt(10)
            tf.paragraphs[0].runs[0].font.bold = True
            tf.paragraphs[0].runs[0].font.color.rgb = _rgb(fg)
            _text(s, x, y + Inches(0.35), Inches(5.9), Inches(0.5), headline, size=22, bold=True)
            box = s.shapes.add_textbox(x, y + Inches(0.85), Inches(5.9), Inches(0.95))
            box.text_frame.word_wrap = True
            _rich_paragraph(box.text_frame.paragraphs[0], text, 14, INK_2)

    # 4+. charts
    def chart_slide(title, render, *args, **kwargs):
        fd, path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        try:
            render(*args, path=path, **kwargs)
            s = prs.slides.add_slide(blank)
            _header(s, title, span)
            s.shapes.add_picture(path, Inches(0.6), Inches(1.6), width=Inches(12.1))
        except Exception as e:                       # a chart must never break the whole export
            warnings.append(f"{title}: {type(e).__name__}")
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    if data.trend is not None and len(data.trend) > 1:
        chart_slide(lb["trend"].format(metric=data.trend_label), render_trend_png, data.trend,
                    partial_last=data.partial_last, partial_label=lb["incomplete"],
                    marks=[w for w, _ in data.notes] or None)
    if data.categories is not None and len(data.categories):
        chart_slide(lb["top"].format(category=data.category_label), render_bars_png, data.categories.head(12))
    history = data.forecast_history if data.forecast_history is not None else data.trend
    if data.forecast is not None and history is not None:
        label = data.forecast_label or lb["forecast"]
        chart_slide(label, render_trend_png, history, forecast=data.forecast, forecast_label=label)

    out = io.BytesIO()
    prs.save(out)
    return out.getvalue(), warnings
