"""
PDF executive summary.

Charts are rendered with matplotlib (pure Python, no headless browser), so
export works the same locally and on Streamlit Cloud. The bundled DejaVu Sans
font covers Albanian characters (ë, ç) and the euro sign.
"""

from __future__ import annotations

import os
import tempfile
from datetime import datetime
from pathlib import Path

import pandas as pd

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"


def _strip_markdown(text: str) -> str:
    return str(text).replace("**", "")


def render_trend_png(series: pd.Series, title: str, path: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 3.4), dpi=150)
    ax.plot(series.index, series.values, color="#2F6FEB", linewidth=2)
    ax.fill_between(series.index, series.values, color="#2F6FEB", alpha=0.08)
    ax.set_title(title, loc="left", fontsize=11, color="#0F172A")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#E2E8F0")
    ax.tick_params(colors="#475569", labelsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def generate_pdf_report(kpi_values, insights, ts, metric_label) -> tuple[bytes, list]:
    """Returns (pdf_bytes, warnings)."""
    from fpdf import FPDF

    warnings = []
    pdf = FPDF()
    pdf.add_font("DejaVu", "", str(FONT_DIR / "DejaVuSans.ttf"))
    pdf.add_font("DejaVu", "B", str(FONT_DIR / "DejaVuSans-Bold.ttf"))
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("DejaVu", "B", 18)
    pdf.cell(0, 10, "Data Analytics Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", "", 10)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 6, f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)

    pdf.set_font("DejaVu", "B", 13)
    pdf.cell(0, 8, "Key Performance Indicators", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", "", 11)
    for label, value in kpi_values:
        pdf.cell(0, 7, f"{label}: {value}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font("DejaVu", "B", 13)
    pdf.cell(0, 8, "Analyst Findings", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", "", 11)
    for point in insights:
        pdf.multi_cell(0, 6, f"- {_strip_markdown(point)}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    if ts is not None and len(ts) > 0:
        fd, tmp_path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        try:
            render_trend_png(ts, f"{metric_label} trend", tmp_path)
            pdf.ln(4)
            pdf.set_font("DejaVu", "B", 13)
            pdf.cell(0, 8, "Trend", new_x="LMARGIN", new_y="NEXT")
            pdf.image(tmp_path, w=180)
        except Exception as e:
            warnings.append(f"The trend chart could not be added to the PDF ({type(e).__name__}: {e}).")
        finally:
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    return bytes(pdf.output()), warnings
