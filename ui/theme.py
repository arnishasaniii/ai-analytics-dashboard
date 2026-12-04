"""
Visual system: light and dark tokens, one Plotly template per mode, a little CSS.

Colours and fonts for Streamlit's own widgets live in .streamlit/config.toml
([theme.light] / [theme.dark]). The CSS here only handles what the theme can't:
hiding Streamlit chrome, card elevation, custom components and layout details.
The categorical palette is the validated dataviz reference order; the dark
variant uses the same hues stepped for the dark surface.
"""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

APP_NAME = "TesseraAnalysis"
FONT = "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif"

TOKENS = {
    "light": {
        "ink": "#0F1B2D", "ink2": "#475467", "muted": "#626B7E", "grid": "#EEF0F3", "axis": "#D0D5DD",
        "surface": "#FFFFFF", "page": "#F7F7F5", "accent": "#2A78D6", "accent_strong": "#256ABF",
        "good": "#0CA30C", "good_text": "#067647", "bad": "#D03B3B", "bad_text": "#B42318", "other": "#B4BAC5",
        "chip_bg": "#EAF2FC", "chip_border": "#CDE2FB", "opp_bg": "#E7F6EC", "risk_bg": "#FDECEC",
        "info_bg": "#EAF2FC", "shadow": "0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.06)",
        "fill": "rgba(42,120,214,0.08)", "band": "rgba(42,120,214,0.12)", "hero": "#0F1B2D",
    },
    "dark": {
        "ink": "#E6EBF2", "ink2": "#AEB8C6", "muted": "#8E99AB", "grid": "#233044", "axis": "#33425A",
        "surface": "#141E2E", "page": "#0B1320", "accent": "#3987E5", "accent_strong": "#5598E7",
        "good": "#0CA30C", "good_text": "#3CCB5A", "bad": "#E66767", "bad_text": "#F08A8A", "other": "#56637A",
        "chip_bg": "#17304F", "chip_border": "#24446E", "opp_bg": "#123524", "risk_bg": "#3A1A1C",
        "info_bg": "#17304F", "shadow": "0 1px 2px rgba(0,0,0,.35)",
        "fill": "rgba(57,135,229,0.14)", "band": "rgba(57,135,229,0.20)", "hero": "#141E2E",
    },
}
CATEGORICAL = {
    "light": ["#2A78D6", "#EB6834", "#1BAF7A", "#EDA100", "#E87BA4", "#008300", "#4A3AA7", "#E34948"],
    "dark": ["#3987E5", "#D95926", "#199E70", "#C98500", "#D55181", "#008300", "#9085E9", "#E66767"],
}
SEQUENTIAL = ["#CDE2FB", "#9EC5F4", "#6DA7EC", "#3987E5", "#2A78D6", "#256ABF", "#1C5CAB", "#184F95", "#104281", "#0D366B"]


def mode() -> str:
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except Exception:
        return "light"


def tok(name: str) -> str:
    return TOKENS[mode()][name]


def categorical() -> list:
    return CATEGORICAL[mode()]


def sequential() -> list:
    return SEQUENTIAL if mode() == "light" else list(reversed(SEQUENTIAL))


def _template(m: str) -> go.layout.Template:
    t = TOKENS[m]
    axis = dict(showgrid=True, gridcolor=t["grid"], gridwidth=1, zeroline=False, showline=True,
                linecolor=t["axis"], linewidth=1, ticks="", tickfont=dict(color=t["muted"], size=11),
                title=dict(font=dict(color=t["ink2"], size=12), standoff=8), automargin=True)
    return go.layout.Template(
        layout=dict(
            font=dict(family=FONT, color=t["ink"], size=12), colorway=CATEGORICAL[m],
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            title=dict(font=dict(size=14, color=t["ink"]), x=0, xanchor="left", y=0.98, yanchor="top"),
            margin=dict(l=8, r=8, t=48, b=8), xaxis={**axis, "showgrid": False}, yaxis=axis,
            legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0,
                        font=dict(size=11, color=t["ink2"]), title=dict(text="")),
            hoverlabel=dict(bgcolor=t["surface"], bordercolor=t["axis"], font=dict(family=FONT, color=t["ink"], size=12)),
            hovermode="closest", bargap=0.28,
        ),
        data=dict(scatter=[go.Scatter(line=dict(width=2), marker=dict(size=7))],
                  bar=[go.Bar(marker=dict(line=dict(width=0)))]),
    )


def register_plotly_template() -> None:
    for m in TOKENS:
        name = f"app_{m}"
        if name not in pio.templates:
            pio.templates[name] = _template(m)


def style(fig: go.Figure, height: int = 340, hover_format: str = ",.0f") -> go.Figure:
    """Apply the current mode's template plus figure-specific defaults."""
    register_plotly_template()
    title = fig.layout.title.text
    legend = fig.layout.showlegend is not False and len(fig.data) > 1
    top = 44 if title else (36 if legend else 12)
    fig.update_layout(template=f"app_{mode()}", height=height, title_text=title or "",
                      margin=dict(l=8, r=16, t=top, b=8),
                      # set on the figure itself: Streamlit paints its own background when these are unset
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    fig.update_yaxes(tickformat="~s", hoverformat=hover_format)
    return fig


CHART_CONFIG = {"displaylogo": False, "displayModeBar": False}


def _css(t: dict) -> str:
    return f"""
<style>
/* hide Streamlit chrome; keep the toolbar (sidebar toggle) and the minimal menu (theme switch) */
footer, [data-testid="stToolbarActions"], [data-testid="stDecoration"],
[data-testid="stAppDeployButton"], .stDeployButton, [data-testid="stStatusWidget"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; }}

:root {{ --s1: 8px; --s2: 16px; --s3: 24px; --s4: 32px; --s5: 48px; }}
.block-container {{ padding-top: var(--s4) !important; padding-bottom: var(--s5) !important; max-width: 1360px; }}

/* bordered containers ("cards"): newer Streamlit marks them with an overflow attribute */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]),
[data-testid="stMain"] [data-testid="stVerticalBlock"][overflow][direction="column"]:not(.st-key-kpi_grid):not([class*="st-key-kpi_grid_"]):not(.st-key-insight_grid):not(.st-key-feature_grid):not(.st-key-sample_grid),
[data-testid="stMetric"] {{ background: {t["surface"]}; box-shadow: {t["shadow"]}; }}
[data-testid="stMain"] [data-testid="stVerticalBlock"][overflow][direction="column"]:not(.st-key-kpi_grid):not([class*="st-key-kpi_grid_"]):not(.st-key-insight_grid):not(.st-key-feature_grid):not(.st-key-sample_grid) {{ padding: 20px 20px 16px !important; }}
[data-testid="stMetric"] {{ padding: var(--s2) var(--s2) var(--s1); }}
[data-testid="stMetricLabel"] p {{ color: {t["ink2"]}; font-weight: 500; font-size: 0.82rem; }}
[data-testid="stMetricValue"] {{ font-weight: 600; letter-spacing: -0.02em; }}

.st-key-kpi_grid, [class*="st-key-kpi_grid_"], .st-key-insight_grid, .st-key-feature_grid, .st-key-sample_grid {{ display: grid !important; gap: var(--s2); align-items: stretch; }}
.st-key-kpi_grid, [class*="st-key-kpi_grid_"] {{ grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); }}
.st-key-insight_grid {{ grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); }}
.st-key-feature_grid {{ grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); }}
.st-key-sample_grid {{ grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); }}
.st-key-kpi_grid > div, [class*="st-key-kpi_grid_"] > div, .st-key-insight_grid > div, .st-key-feature_grid > div, .st-key-sample_grid > div {{ width: auto !important; min-width: 0; }}
.st-key-insight_grid [data-testid="stVerticalBlockBorderWrapper"], .st-key-insight_grid > div > div,
.st-key-sample_grid [data-testid="stVerticalBlockBorderWrapper"], .st-key-sample_grid > div > div {{ height: 100%; }}

.st-key-filter_chips {{ flex-wrap: wrap; gap: var(--s1) !important; margin-bottom: var(--s1); }}
.st-key-filter_chips button {{ border-radius: 999px !important; padding: 2px 12px !important; min-height: 30px;
  background: {t["chip_bg"]} !important; border: 1px solid {t["chip_border"]} !important; color: {t["accent_strong"]} !important; font-size: 0.82rem; }}

.ax-brand {{ display: flex; align-items: center; gap: 10px; margin-bottom: var(--s1); }}
.ax-mark {{ width: 28px; height: 28px; border-radius: 8px; background: {t["accent"]}; display: grid; place-items: center; }}
.ax-mark i {{ display: grid; grid-template-columns: 1fr 1fr; gap: 2px; width: 14px; height: 14px; }}
.ax-mark i b {{ background: #fff; border-radius: 2px; }}
.ax-mark i b:nth-child(2), .ax-mark i b:nth-child(3) {{ opacity: .55; }}
.ax-name {{ font-weight: 650; font-size: 1.05rem; color: {t["ink"]}; letter-spacing: -0.01em; }}
.ax-tag {{ color: {t["muted"]}; font-size: 0.85rem; }}

.ax-section {{ margin: var(--s3) 0 var(--s1); }}
.ax-section h3 {{ margin: 0; font-size: 1.05rem; font-weight: 600; color: {t["ink"]}; }}
[data-testid="stVerticalBlockBorderWrapper"] .ax-section,
[data-testid="stVerticalBlock"][overflow] .ax-section {{ margin-top: 0; }}
.ax-section p {{ margin: 2px 0 0; color: {t["ink2"]}; font-size: 0.86rem; }}

.ax-steps {{ display: flex; gap: var(--s1); flex-wrap: wrap; margin: var(--s1) 0 var(--s3); }}
.ax-step {{ display: flex; align-items: center; gap: 8px; padding: 6px 12px 6px 6px; border-radius: 999px;
  border: 1px solid {t["axis"]}; background: {t["surface"]}; color: {t["ink2"]}; font-size: 0.82rem; font-weight: 500; }}
.ax-step .n {{ width: 22px; height: 22px; border-radius: 999px; display: grid; place-items: center;
  background: {t["grid"]}; color: {t["ink2"]}; font-size: 0.75rem; font-weight: 600; }}
.ax-step.active {{ border-color: {t["accent"]}; color: {t["ink"]}; }}
.ax-step.active .n {{ background: {t["accent"]}; color: #fff; }}
.ax-step.done .n {{ background: {t["good_text"]}; color: #fff; }}

.ax-tag-pill {{ font-size: 0.7rem; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; padding: 2px 8px; border-radius: 999px; }}
.ax-tag-opportunity {{ background: {t["opp_bg"]}; color: {t["good_text"]}; }}
.ax-tag-risk {{ background: {t["risk_bg"]}; color: {t["bad_text"]}; }}
.ax-tag-info {{ background: {t["info_bg"]}; color: {t["accent_strong"]}; }}
.ax-headline {{ font-size: 1.75rem; font-weight: 650; letter-spacing: -0.02em; color: {t["ink"]}; margin: 6px 0 2px; line-height: 1.15; }}
.ax-insight-text {{ color: {t["ink2"]}; font-size: 0.9rem; line-height: 1.45; min-height: 2.9em; }}

.ax-empty {{ text-align: center; padding: var(--s5) var(--s3); color: {t["ink2"]}; }}
.ax-empty h2 {{ color: {t["ink"]}; font-weight: 650; letter-spacing: -0.02em; margin-bottom: 4px; }}

/* landing */
.ax-hero {{ background: {t["hero"]}; border-radius: 16px; padding: 44px 40px; color: #fff; margin-bottom: 0; height: 100%;
  background-image: radial-gradient(circle at 85% 20%, rgba(57,135,229,.35), transparent 45%); }}
.ax-hero h1 {{ color: #fff; font-size: 2.35rem; line-height: 1.12; letter-spacing: -0.03em; margin: 0 0 12px; max-width: 760px; font-weight: 700; }}
.ax-hero p {{ color: #C6D2E3; font-size: 1.05rem; max-width: 640px; margin: 0; line-height: 1.5; }}
.ax-hero .ax-free {{ display: inline-block; margin-bottom: 16px; padding: 3px 10px; border-radius: 999px; font-size: .78rem;
  font-weight: 600; letter-spacing: .04em; text-transform: uppercase; background: rgba(255,255,255,.12); color: #E6EBF2; }}
.st-key-feature_grid [data-testid="stMarkdownContainer"] p {{ margin: 0; }}
.st-key-feature_grid span[role="img"] {{ color: {t["accent"]}; font-size: 26px !important; }}
/* sample cards: same height, button pinned to the bottom */
.st-key-sample_grid [data-testid="stVerticalBlock"][overflow] {{ height: 100%; }}
.st-key-sample_grid [data-testid="stVerticalBlock"][overflow] > :last-child {{ margin-top: auto; }}
.st-key-hero_start {{ height: 100%; }}
.ax-tour {{ display:flex; gap: 6px 20px; flex-wrap: wrap; color: {t["ink2"]}; font-size: .88rem; }}
.ax-tour b {{ color: {t["ink"]}; font-weight: 600; }}
.st-key-tour_dismiss button p {{ white-space: nowrap; }}
.st-key-cmd_triggers, .st-key-recent_js {{ display: none; }}
.ax-embed-foot {{ font-size: 12px; text-align: right; }}
.ax-embed-foot a {{ color: {t["muted"]}; text-decoration: none; }}
.ax-recent {{ background: {t["surface"]}; border: 1px solid {t["axis"]}; border-radius: 12px; padding: 14px 18px; }}
.ax-recent-head {{ display: flex; justify-content: space-between; align-items: center; color: {t["ink"]}; }}
.ax-recent-sub {{ color: {t["muted"]}; font-size: 13px; margin: 2px 0 8px; }}
.ax-recent ul {{ list-style: none; margin: 0; padding: 0; }}
.ax-recent li {{ display: flex; justify-content: space-between; gap: 12px; padding: 6px 0; border-top: 1px solid {t["grid"]}; }}
.ax-recent li a {{ color: {t["accent"]}; font-weight: 500; text-decoration: none; }}
.ax-recent li a:hover {{ text-decoration: underline; }}
.ax-recent li span {{ color: {t["muted"]}; font-size: 13px; white-space: nowrap; }}
.ax-recent-clear {{ background: none; border: 0; color: {t["muted"]}; cursor: pointer; font-size: 13px; }}
.ax-recent-clear:hover {{ color: {t["ink"]}; }}
/* accessibility: visible keyboard focus, text only for screen readers, less motion when asked */
button:focus-visible, a:focus-visible, [role="tab"]:focus-visible, input:focus-visible, textarea:focus-visible,
[role="option"]:focus-visible {{ outline: 2px solid {t["accent"]} !important; outline-offset: 2px; }}
.ax-sr {{ position: absolute !important; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden;
  clip: rect(0 0 0 0); white-space: nowrap; border: 0; }}
[data-testid="stElementContainer"]:has(.ax-sr) {{ position: absolute !important; width: 1px; height: 1px;
  overflow: hidden; margin: 0 !important; }}
@media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ animation-duration: .01ms !important;
  animation-iteration-count: 1 !important; transition-duration: .01ms !important; scroll-behavior: auto !important; }} }}
[class*="st-key-cmd_item_"] button, [class*="st-key-cmd_item_"] button > div {{ justify-content: flex-start; }}
[class*="st-key-cmd_item_"] button {{ padding: 0.35rem 0.6rem; border-radius: 0.5rem; }}
[class*="st-key-cmd_item_"] button:hover {{ background: var(--ax-soft, rgba(127,127,127,0.12)); }}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] div, [data-testid="stMetricLabel"] p {{ white-space: normal !important; overflow: visible !important; text-overflow: clip !important; }}
.ax-feature h4 {{ margin: 8px 0 4px; font-size: .98rem; color: {t["ink"]}; }}
.ax-feature p {{ margin: 0; color: {t["ink2"]}; font-size: .88rem; line-height: 1.45; }}
.ax-feature .material-symbols-rounded {{ color: {t["accent"]}; font-size: 26px; }}
.ax-brief {{ font-size: 1rem; line-height: 1.6; color: {t["ink"]}; }}
.ax-footer {{ margin-top: var(--s5); padding-top: var(--s2); border-top: 1px solid {t["axis"]}; color: {t["muted"]}; font-size: .82rem; }}

[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {{ font-size: 0.78rem; text-transform: uppercase;
  letter-spacing: 0.06em; font-weight: 600; opacity: 0.75; }}
[data-baseweb="tab-list"] {{ gap: var(--s2); overflow-x: auto; scrollbar-width: thin; }}
[data-baseweb="tab"] {{ font-weight: 500; white-space: nowrap; }}

@media (max-width: 640px) {{
  .block-container {{ padding-left: var(--s2) !important; padding-right: var(--s2) !important; padding-top: var(--s2) !important; }}
  .ax-headline {{ font-size: 1.45rem; }}
  .st-key-kpi_grid, [class*="st-key-kpi_grid_"] {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--s1); }}
  [data-testid="stMetric"] {{ padding: 12px 12px 4px; }}
  [data-testid="stMetricValue"] {{ font-size: 1.35rem !important; }}
  .ax-step {{ font-size: 0.75rem; }}
  .ax-hero {{ padding: 28px 20px; }}
  .ax-hero h1 {{ font-size: 1.6rem; }}
}}
</style>
"""


def inject_css() -> None:
    st.html(_css(TOKENS[mode()]))
