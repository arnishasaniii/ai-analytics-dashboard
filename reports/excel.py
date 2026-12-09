"""Formatted Excel export: Summary, Findings, Data and Data quality sheets."""

from __future__ import annotations

import io
import re
from datetime import datetime

import pandas as pd

NAVY = "#0F1B2D"
ACCENT = "#2A78D6"
BORDER = "#E4E7EC"
TAG_COLORS = {"opportunity": ("#E7F6EC", "#067647"), "risk": ("#FDECEC", "#B42318"), "info": ("#EAF2FC", "#256ABF")}


_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _neutralise(value):
    """Prefix text that a spreadsheet would read as a formula, so opening the file can't run it."""
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        try:
            float(value)          # a plain negative number like "-5" is harmless; keep it
            return value
        except ValueError:
            return "'" + value
    return value


def safe_csv_bytes(df: pd.DataFrame, index: bool = False) -> bytes:
    """CSV download that is safe to open in Excel, Numbers or Google Sheets."""
    out = df.copy()
    for col in out.columns:
        if out[col].dtype == object or pd.api.types.is_string_dtype(out[col]):
            out[col] = out[col].map(_neutralise)
    if index and (out.index.dtype == object or pd.api.types.is_string_dtype(out.index)):
        out.index = out.index.map(_neutralise)
    return out.to_csv(index=index).encode("utf-8")


def _plain(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", str(text))


def build_excel(*, app_name: str, title: str, source_label: str, date_span: str | None, filters: list,
                kpis: list, insights: list, data: pd.DataFrame, quality: dict | None = None,
                labels: dict | None = None, generated: str | None = None) -> bytes:
    """
    kpis:     [(label, display, value, delta_pct)]
    insights: [(kind, tag_label, headline, text)]
    quality:  {"Rows in": ..., ...} shown on its own sheet
    """
    lb = {"summary": "Summary", "findings": "Findings", "data": "Data", "quality": "Data quality",
          "generated": "Generated", "source": "Source", "period": "Period", "filters": "Filters",
          "none": "None (all data)", "metric": "Metric", "value": "Value", "change": "Change vs previous",
          "type": "Type", "key_number": "Key number", "finding": "Finding", "item": "Item", **(labels or {})}
    buf = io.BytesIO()
    # text from an uploaded file must never become a live formula in the report
    with pd.ExcelWriter(buf, engine="xlsxwriter",
                        engine_kwargs={"options": {"strings_to_formulas": False, "strings_to_urls": False}}) as xw:
        wb = xw.book
        f_title = wb.add_format({"bold": True, "font_size": 18, "font_color": NAVY})
        f_brand = wb.add_format({"bold": True, "font_color": ACCENT})
        f_label = wb.add_format({"font_color": "#475467"})
        f_head = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": NAVY, "border": 1,
                                "border_color": NAVY, "valign": "vcenter"})
        f_cell = wb.add_format({"border": 1, "border_color": BORDER, "valign": "top", "text_wrap": True})
        f_num = wb.add_format({"border": 1, "border_color": BORDER, "num_format": "#,##0.00"})
        f_int = wb.add_format({"border": 1, "border_color": BORDER, "num_format": "#,##0"})
        f_pct_up = wb.add_format({"border": 1, "border_color": BORDER, "num_format": "+0.0%;-0.0%",
                                  "font_color": "#067647"})
        f_pct_down = wb.add_format({"border": 1, "border_color": BORDER, "num_format": "+0.0%;-0.0%",
                                    "font_color": "#B42318"})
        f_big = wb.add_format({"border": 1, "border_color": BORDER, "bold": True, "font_size": 13})

        # ---- summary
        ws = wb.add_worksheet(lb["summary"])
        ws.hide_gridlines(2)
        ws.set_column("A:A", 34)
        ws.set_column("B:B", 22)
        ws.set_column("C:C", 22)
        ws.write("A1", app_name, f_brand)
        ws.write("A2", title, f_title)
        ws.set_row(1, 28)
        meta = [(lb["source"], source_label), (lb["period"], date_span or "—"),
                (lb["filters"], "; ".join(filters) if filters else lb["none"]),
                (lb["generated"], generated or datetime.now().strftime("%d %b %Y %H:%M"))]
        for i, (k, v) in enumerate(meta, start=3):
            ws.write(i, 0, k, f_label)
            ws.write(i, 1, v)
        row = 8
        ws.write_row(row, 0, [lb["metric"], lb["value"], lb["change"]], f_head)
        for label, display, value, delta in kpis:
            row += 1
            ws.write(row, 0, label, f_cell)
            if value is not None and pd.notna(value):
                ws.write_number(row, 1, float(value), f_int if float(value).is_integer() or abs(value) >= 1000 else f_num)
            else:
                ws.write(row, 1, display, f_cell)
            if delta is None:
                ws.write(row, 2, "—", f_cell)
            else:
                ws.write_number(row, 2, delta / 100, f_pct_up if delta >= 0 else f_pct_down)

        # ---- findings
        ws = wb.add_worksheet(lb["findings"])
        ws.hide_gridlines(2)
        ws.set_column("A:A", 14)
        ws.set_column("B:B", 14)
        ws.set_column("C:C", 90)
        ws.write_row(0, 0, [lb["type"], lb["key_number"], lb["finding"]], f_head)
        for i, (kind, tag, headline, text) in enumerate(insights, start=1):
            bg, fg = TAG_COLORS.get(kind, TAG_COLORS["info"])
            ws.write(i, 0, tag, wb.add_format({"bold": True, "bg_color": bg, "font_color": fg, "border": 1,
                                               "border_color": BORDER, "valign": "top"}))
            ws.write(i, 1, headline, f_big)
            ws.write(i, 2, _plain(text), f_cell)
            ws.set_row(i, 32)
        ws.freeze_panes(1, 0)

        # ---- data
        out = data.copy()
        for c in out.columns:
            if pd.api.types.is_datetime64_any_dtype(out[c]) and getattr(out[c].dt, "tz", None) is not None:
                out[c] = out[c].dt.tz_localize(None)
        out.to_excel(xw, sheet_name=lb["data"], index=False, startrow=1, header=False)
        ws = xw.sheets[lb["data"]]
        f_date = wb.add_format({"num_format": "yyyy-mm-dd"})
        for j, col in enumerate(out.columns):
            ws.write(0, j, str(col), f_head)
            s = out[col]
            if pd.api.types.is_datetime64_any_dtype(s):
                ws.set_column(j, j, 12, f_date)
            elif pd.api.types.is_integer_dtype(s):
                ws.set_column(j, j, max(10, min(len(str(col)) + 2, 24)), wb.add_format({"num_format": "#,##0"}))
            elif pd.api.types.is_float_dtype(s):
                ws.set_column(j, j, max(10, min(len(str(col)) + 2, 24)), wb.add_format({"num_format": "#,##0.00"}))
            else:
                width = int(min(max(s.astype(str).str.len().quantile(0.9) if len(s) else 8, len(str(col))) + 2, 48))
                ws.set_column(j, j, width)
        if len(out.columns):
            ws.autofilter(0, 0, max(len(out), 1), len(out.columns) - 1)
        ws.freeze_panes(1, 0)

        # ---- data quality
        if quality:
            ws = wb.add_worksheet(lb["quality"])
            ws.hide_gridlines(2)
            ws.set_column("A:A", 36)
            ws.set_column("B:B", 60)
            ws.write_row(0, 0, [lb["item"], lb["value"]], f_head)
            for i, (k, v) in enumerate(quality.items(), start=1):
                ws.write(i, 0, k, f_cell)
                ws.write(i, 1, str(v), f_cell)
    return buf.getvalue()
