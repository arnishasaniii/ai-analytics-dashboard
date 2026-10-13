"""
Visual system: one palette, one Plotly template, a little CSS.

Colours and fonts live in .streamlit/config.toml. CSS here only handles what
the theme can't: hiding Streamlit chrome, card elevation, and small layout
details. The categorical palette is the validated dataviz reference order
(checked with the palette validator against the white card surface).
"""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---- palette ----
NAVY = "#0F1B2D"
INK = "#0F1B2D"
INK_2 = "#475467"
MUTED = "#8A94A6"
GRID = "#EEF0F3"
AXIS = "#D0D5DD"
SURFACE = "#FFFFFF"
PAGE = "#F7F7F5"
ACCENT = "#2A78D6"
ACCENT_DARK = "#256ABF"
GOOD = "#0CA30C"
GOOD_TEXT = "#067647"
BAD = "#D03B3B"
OTHER_GREY = "#B4BAC5"

CATEGORICAL = ["#2A78D6", "#EB6834", "#1BAF7A", "#EDA100", "#E87BA4", "#008300", "#4A3AA7", "#E34948"]
SEQUENTIAL = ["#CDE2FB", "#9EC5F4", "#6DA7EC", "#3987E5", "#2A78D6", "#256ABF", "#1C5CAB", "#184F95", "#104281", "#0D366B"]
DIVERGING = [[0.0, "#D03B3B"], [0.5, "#F0EFEC"], [1.0, "#2A78D6"]]

# Placeholder product name until the final one is chosen (see README).
APP_NAME = "Stratum"
APP_TAGLINE = "Drop in a spreadsheet. Get the analyst's read."

FONT = "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif"
TEMPLATE_NAME = "app"


def register_plotly_template() -> None:
    if TEMPLATE_NAME in pio.templates:
        return
    axis = dict(
        showgrid=True, gridcolor=GRID, gridwidth=1, zeroline=False,
        showline=True, linecolor=AXIS, linewidth=1, ticks="",
        tickfont=dict(color=MUTED, size=11), title=dict(font=dict(color=INK_2, size=12), standoff=8),
        automargin=True,
    )
    pio.templates[TEMPLATE_NAME] = go.layout.Template(
        layout=dict(
            font=dict(family=FONT, color=INK, size=12),
            colorway=CATEGORICAL,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            title=dict(font=dict(size=14, color=INK), x=0, xanchor="left", y=0.98, yanchor="top"),
            margin=dict(l=8, r=8, t=48, b=8),
            xaxis={**axis, "showgrid": False},
            yaxis=axis,
            legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0,
                        font=dict(size=11, color=INK_2), title=dict(text="")),
            hoverlabel=dict(bgcolor=SURFACE, bordercolor=AXIS, font=dict(family=FONT, color=INK, size=12)),
            hovermode="closest",
            bargap=0.28,
            colorscale=dict(sequential=[[i / 9, c] for i, c in enumerate(SEQUENTIAL)]),
        ),
        data=dict(
            scatter=[go.Scatter(line=dict(width=2), marker=dict(size=7))],
            bar=[go.Bar(marker=dict(line=dict(width=0)))],
        ),
    )
    pio.templates.default = TEMPLATE_NAME


def style(fig: go.Figure, height: int = 340, hover_format: str = ",.0f") -> go.Figure:
    """Apply shared defaults that depend on the figure (height, number format)."""
    title = fig.layout.title.text
    legend = fig.layout.showlegend is not False and len(fig.data) > 1
    top = 44 if title else (36 if legend else 12)
    fig.update_layout(template=TEMPLATE_NAME, height=height, title_text=title or "",
                      margin=dict(l=8, r=16, t=top, b=8))
    fig.update_yaxes(tickformat="~s", hoverformat=hover_format)
    return fig


CHART_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
                "displayModeBar": False}


CSS = f"""
<style>
/* hide Streamlit chrome */
/* (keep stToolbar itself: it hosts the expand-sidebar button) */
#MainMenu, footer, [data-testid="stMainMenu"], [data-testid="stToolbarActions"], [data-testid="stDecoration"],
[data-testid="stAppDeployButton"], .stDeployButton, [data-testid="stStatusWidget"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* 8px spacing scale */
:root {{ --s1: 8px; --s2: 16px; --s3: 24px; --s4: 32px; --s5: 48px; }}
.block-container {{ padding-top: var(--s4) !important; padding-bottom: var(--s5) !important; max-width: 1360px; }}

/* cards: bordered containers and metrics get a soft elevation */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]),
[data-testid="stMetric"] {{
  background: {SURFACE};
  box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04), 0 1px 3px rgba(16, 24, 40, 0.06);
}}
[data-testid="stMetric"] {{ padding: var(--s2) var(--s2) var(--s1); }}
[data-testid="stMetricLabel"] p {{ color: {INK_2}; font-weight: 500; font-size: 0.82rem; }}
[data-testid="stMetricValue"] {{ font-weight: 600; letter-spacing: -0.02em; }}

/* responsive card grids */
.st-key-kpi_grid, .st-key-insight_grid {{ display: grid !important; gap: var(--s2); align-items: stretch; }}
.st-key-kpi_grid {{ grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); }}
.st-key-insight_grid {{ grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); }}
.st-key-kpi_grid > div, .st-key-insight_grid > div {{ width: auto !important; min-width: 0; }}
.st-key-insight_grid [data-testid="stVerticalBlockBorderWrapper"],
.st-key-insight_grid > div > div {{ height: 100%; }}

/* filter chips */
.st-key-filter_chips {{ flex-wrap: wrap; gap: var(--s1) !important; margin-bottom: var(--s1); }}
.st-key-filter_chips button {{ border-radius: 999px !important; padding: 2px 12px !important; min-height: 30px;
  background: #EAF2FC !important; border: 1px solid #CDE2FB !important; color: {ACCENT_DARK} !important; font-size: 0.82rem; }}

/* product header */
.ax-brand {{ display: flex; align-items: center; gap: 10px; margin-bottom: var(--s1); }}
.ax-mark {{ width: 28px; height: 28px; border-radius: 8px; background: {ACCENT};
  display: grid; place-items: center; color: #fff; font-weight: 700; font-size: 15px; }}
.ax-name {{ font-weight: 650; font-size: 1.05rem; color: {INK}; letter-spacing: -0.01em; }}
.ax-tag {{ color: {MUTED}; font-size: 0.85rem; }}

/* section header */
.ax-section {{ margin: var(--s3) 0 var(--s1); }}
.ax-section h3 {{ margin: 0; font-size: 1.05rem; font-weight: 600; color: {INK}; }}
[data-testid="stVerticalBlockBorderWrapper"] .ax-section {{ margin-top: 0; }}
.ax-section p {{ margin: 2px 0 0; color: {INK_2}; font-size: 0.86rem; }}

/* steps */
.ax-steps {{ display: flex; gap: var(--s1); flex-wrap: wrap; margin: var(--s1) 0 var(--s3); }}
.ax-step {{ display: flex; align-items: center; gap: 8px; padding: 6px 12px 6px 6px; border-radius: 999px;
  border: 1px solid {AXIS}; background: {SURFACE}; color: {INK_2}; font-size: 0.82rem; font-weight: 500; }}
.ax-step .n {{ width: 22px; height: 22px; border-radius: 999px; display: grid; place-items: center;
  background: {GRID}; color: {INK_2}; font-size: 0.75rem; font-weight: 600; }}
.ax-step.active {{ border-color: {ACCENT}; color: {INK}; }}
.ax-step.active .n {{ background: {ACCENT}; color: #fff; }}
.ax-step.done .n {{ background: {GOOD_TEXT}; color: #fff; }}

/* insight cards */
.ax-insight-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }}
.ax-tag-pill {{ font-size: 0.7rem; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase;
  padding: 2px 8px; border-radius: 999px; }}
.ax-tag-opportunity {{ background: #E7F6EC; color: {GOOD_TEXT}; }}
.ax-tag-risk {{ background: #FDECEC; color: #B42318; }}
.ax-tag-info {{ background: #EAF2FC; color: {ACCENT_DARK}; }}
.ax-headline {{ font-size: 1.75rem; font-weight: 650; letter-spacing: -0.02em; color: {INK};
  margin: 6px 0 2px; line-height: 1.15; }}
.ax-insight-text {{ color: {INK_2}; font-size: 0.9rem; line-height: 1.45; min-height: 2.9em; }}

/* empty state / landing */
.ax-empty {{ text-align: center; padding: var(--s5) var(--s3); color: {INK_2}; }}
.ax-empty h2 {{ color: {INK}; font-weight: 650; letter-spacing: -0.02em; margin-bottom: 4px; }}
.ax-empty .material-symbols-rounded {{ font-size: 40px; color: {ACCENT}; }}

/* answer card */
.ax-answer {{ font-size: 0.98rem; line-height: 1.55; color: {INK}; }}

/* sidebar */
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {{ font-size: 0.78rem; text-transform: uppercase;
  letter-spacing: 0.06em; font-weight: 600; opacity: 0.75; }}

/* tabs: quieter */
[data-baseweb="tab-list"] {{ gap: var(--s2); }}
[data-baseweb="tab"] {{ font-weight: 500; }}

/* responsive */
@media (max-width: 640px) {{
  .block-container {{ padding-left: var(--s2) !important; padding-right: var(--s2) !important; padding-top: var(--s2) !important; }}
  .ax-headline {{ font-size: 1.45rem; }}
  .st-key-kpi_grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--s1); }}
  [data-testid="stMetric"] {{ padding: 12px 12px 4px; }}
  [data-testid="stMetricValue"] {{ font-size: 1.35rem !important; }}
  .ax-step {{ font-size: 0.75rem; }}
}}
</style>
"""


def inject_css() -> None:
    st.html(CSS)
