"""
Entry point and page layout. Business logic lives in core/, AI in ai/,
presentation helpers in ui/, exports in reports/.

    streamlit run app.py
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict
from datetime import datetime

import pandas as pd
import streamlit as st

from ui import theme

st.set_page_config(page_title=theme.APP_NAME, page_icon=":material/insights:", layout="wide",
                   initial_sidebar_state="auto")

from ai import groq_client  # noqa: E402
from core import auth  # noqa: E402
from core.analysis import (ColumnConfig, Filters, apply_filters, comparison_caption, label_for,  # noqa: E402
                           ratio_table, run_analysis)
from core.cleaning import MISSING_TEXT, clean_data  # noqa: E402
from core.detection import existing_date_columns, find_first_match, guess_category_columns, looks_like_fmcg  # noqa: E402
from core.forecast import linear_forecast  # noqa: E402
from core.loading import SAMPLES, read_sample, read_table  # noqa: E402
from core.metrics import AGGREGATIONS, GRANULARITIES, auto_granularity  # noqa: E402
from reports.pdf import ReportData, build_report  # noqa: E402
from ui import charts  # noqa: E402
from ui import components as ui  # noqa: E402
from ui.i18n import t  # noqa: E402

theme.register_plotly_template()
theme.inject_css()
state = st.session_state
NONE = "(none)"


# --------------------------------------------------------------------------- helpers

def get_secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


@st.cache_data(show_spinner=False, max_entries=8)
def load_and_clean(file_bytes: bytes, file_name: str, fmcg_mode: bool):
    raw = read_table(file_bytes, file_name)
    return clean_data(raw, fmcg_mode=fmcg_mode)


@st.cache_data(show_spinner=False, max_entries=32)
def analyse(df_full: pd.DataFrame, cfg: ColumnConfig, flt: Filters, granularity: str):
    df = apply_filters(df_full, cfg, flt)
    return df, (run_analysis(df, cfg, granularity) if len(df) else None)


def opt_index(options, value):
    try:
        return options.index(value)
    except ValueError:
        return 0


def none_if(value):
    return None if value in (None, NONE) else value


# --------------------------------------------------------------------------- auth

def check_password() -> bool:
    expected = get_secret("APP_PASSWORD")
    if not expected or state.get("auth_ok"):
        return True

    def submit():
        state["auth_last"] = auth.register_attempt(state, state.pop("password", ""), expected)

    ui.brand_header()
    locked_for = auth.seconds_remaining(state)
    with st.container(border=True, width=420):
        st.markdown("**Sign in**")
        st.text_input("Password", type="password", on_change=submit, key="password", disabled=locked_for > 0)
        if locked_for > 0:
            st.error(f"Too many incorrect attempts. Try again in {locked_for} seconds.")
        elif state.get("auth_last") == "wrong":
            st.error("Incorrect password.")
    return False


if not check_password():
    st.stop()


# --------------------------------------------------------------------------- step 1: source

def set_source(file_bytes: bytes, file_name: str, fmcg: bool, label: str):
    state["source"] = {"bytes": file_bytes, "name": file_name, "label": label,
                       "id": hashlib.sha1(file_bytes).hexdigest()[:12]}
    state["fmcg_mode"] = fmcg
    state.pop("cfg", None)
    state.pop("chat_history", None)


def on_upload():
    f = state.get("uploader")
    if f is None:
        return
    data = f.getvalue()
    try:
        header = read_table(data, f.name).columns
    except Exception:
        header = []
    set_source(data, f.name, fmcg=looks_like_fmcg(header), label=f.name)


def landing():
    ui.brand_header()
    ui.step_indicator(1)
    with st.container(border=True):
        ui.section_header("Upload a file", "CSV or Excel. Your data is processed in this session only.")
        st.file_uploader("Upload a CSV or Excel file", type=["csv", "xlsx"], key="uploader",
                         on_change=on_upload, label_visibility="collapsed")
    ui.section_header("Or try it with sample data")
    cols = st.columns(len(SAMPLES))
    for col, sample in zip(cols, SAMPLES.values()):
        with col, st.container(border=True):
            st.markdown(f"**{sample.title}**")
            st.caption(sample.description)
            if st.button("Open demo", key=f"sample_{sample.key}",
                         icon=":material/play_arrow:"):
                data, name = read_sample(sample.key)
                set_source(data, name, fmcg=sample.fmcg, label=f"{sample.title} (sample)")
                st.rerun()


if "source" not in state:
    landing()
    st.stop()

source = state["source"]


# --------------------------------------------------------------------------- sidebar: data settings

with st.sidebar:
    st.header("Data")
    st.caption(source["label"])
    fmcg_mode = st.toggle("FMCG / retail mode", key="fmcg_mode",
                          help="Recognises commercial columns (revenue, accounts, campaigns, stock) and "
                               "renames common aliases. Turn off for any other kind of data.")
    if st.button("Start over with a new file", icon=":material/restart_alt:", width="stretch"):
        for k in ("source", "cfg", "chat_history"):
            state.pop(k, None)
        st.rerun()

try:
    with st.spinner("Reading and cleaning your file..."):
        df_full, cleaning_report = load_and_clean(source["bytes"], source["name"], fmcg_mode)
except Exception as e:
    st.error(f"Could not read the file ({type(e).__name__}: {e}).")
    st.stop()

if df_full.empty:
    st.error("The file has no usable rows after cleaning.")
    st.stop()

numeric_cols = [c for c in df_full.columns if pd.api.types.is_numeric_dtype(df_full[c])]
text_cols = [c for c in df_full.columns
             if pd.api.types.is_object_dtype(df_full[c]) or pd.api.types.is_string_dtype(df_full[c])]
date_cols = existing_date_columns(df_full)


# --------------------------------------------------------------------------- step 2: confirm columns

def guess_config() -> ColumnConfig:
    ranked = guess_category_columns(df_full, text_cols)
    if fmcg_mode:
        volume = find_first_match(df_full, "volume", ["volume", "unit", "qty", "quantity", "case"])
        revenue = find_first_match(df_full, "revenue", ["revenue", "sales", "turnover", "value", "amount"])
        account = find_first_match(df_full, "account_name", ["account", "retail", "customer", "store", "outlet"])
        stock = find_first_match(df_full, "stock", ["stock", "inventory", "allocat"])
        campaign = find_first_match(df_full, "campaign", ["campaign", "promo"])
        date = find_first_match(df_full, "date", ["date", "period", "month", "week"])
        metric = revenue or volume or (numeric_cols[0] if numeric_cols else None)
        category = account or (ranked[0] if ranked else None)
        return ColumnConfig(
            date_col=date if date in date_cols else (date_cols[0] if date_cols else None),
            metric_col=metric,
            category_col=category,
            segment_col=campaign or next((c for c in ranked if c != category), None),
            secondary_col=stock or (volume if volume != metric else None),
        )
    metric = numeric_cols[0] if numeric_cols else None
    category = ranked[0] if ranked else None
    return ColumnConfig(
        date_col=date_cols[0] if date_cols else None,
        metric_col=metric,
        category_col=category,
        segment_col=next((c for c in ranked if c != category), None),
        secondary_col=next((c for c in numeric_cols if c != metric), None),
    )


def confirm_columns():
    ui.brand_header()
    ui.step_indicator(2)
    # configs live in session_state as plain dicts (robust across module reloads)
    current = ColumnConfig(**state["cfg_draft"]) if state.get("cfg_draft") else guess_config()
    fmt = lambda c: NONE if c == NONE else label_for(c)  # noqa: E731

    with st.container(border=True):
        ui.section_header("Confirm what your columns mean",
                          "We guessed from the data. Change anything that's wrong, then build the dashboard.")
        c1, c2, c3 = st.columns(3)
        date_opts = [NONE] + date_cols
        metric_opts = numeric_cols or [NONE]
        cat_opts = [NONE] + text_cols
        date_pick = c1.selectbox("Date column", date_opts, index=opt_index(date_opts, current.date_col), format_func=fmt)
        metric_pick = c2.selectbox("Main metric", metric_opts, index=opt_index(metric_opts, current.metric_col), format_func=fmt)
        cat_pick = c3.selectbox("Main grouping", cat_opts, index=opt_index(cat_opts, current.category_col), format_func=fmt)

        with st.expander("Optional: secondary metric, secondary grouping, aggregation"):
            a1, a2, a3 = st.columns(3)
            sec_opts = [NONE] + [c for c in numeric_cols if c != metric_pick]
            seg_opts = [NONE] + [c for c in text_cols if c != cat_pick]
            sec_pick = a1.selectbox("Secondary metric", sec_opts, index=opt_index(sec_opts, current.secondary_col),
                                    format_func=fmt, help="e.g. stock, cost, headcount")
            seg_pick = a2.selectbox("Secondary grouping", seg_opts, index=opt_index(seg_opts, current.segment_col),
                                    format_func=fmt, help="e.g. campaign, channel, region")
            agg = a3.segmented_control("Combine the metric as", list(AGGREGATIONS), default=current.agg,
                                       format_func=AGGREGATIONS.get,
                                       help="Sum for amounts (revenue, units). Average for rates, scores, salaries.")

        with st.expander("Data quality: what cleaning changed", icon=":material/fact_check:"):
            render_data_quality()

        if st.button("Build dashboard", type="primary", icon=":material/arrow_forward:"):
            state["cfg"] = asdict(ColumnConfig(date_col=none_if(date_pick), metric_col=none_if(metric_pick),
                                               category_col=none_if(cat_pick), segment_col=none_if(seg_pick),
                                               secondary_col=none_if(sec_pick), agg=agg or "sum"))
            state["cfg_source"] = (source["id"], fmcg_mode)
            state.pop("cfg_draft", None)
            st.rerun()


def render_data_quality():
    r = cleaning_report
    st.markdown(
        f"- **Rows:** {r.rows_in:,} in, {r.rows_out:,} kept "
        f"({r.duplicates_removed:,} exact duplicates removed, {r.empty_rows_dropped:,} empty rows removed)\n"
        f"- **Columns:** {r.cols_in} in, {r.cols_out} kept"
        + (f" (empty columns dropped: {', '.join(r.empty_columns_dropped)})" if r.empty_columns_dropped else "")
    )
    if r.date_columns_converted:
        st.markdown("- **Converted to dates:** " + ", ".join(f"`{c}`" for c in r.date_columns_converted))
        for col, bad in r.unparseable_dates.items():
            st.caption(f"`{col}`: some values could not be read as dates and are now blank, e.g. {', '.join(bad)}")
    if r.numeric_columns_converted:
        st.markdown("- **Text converted to numbers:** " + ", ".join(f"`{c}`" for c in r.numeric_columns_converted))
    if r.alias_renames:
        st.markdown("- **Renamed (FMCG aliases):** " + ", ".join(f"`{o}` → `{n}`" for o, n in r.alias_renames.items()))
    if r.missing_by_column:
        st.markdown("- **Missing values.** Numbers stay blank and are ignored in totals and averages; "
                    f"text is shown as `{MISSING_TEXT}`.")
        st.dataframe(pd.DataFrame({"Column": list(r.missing_by_column), "Missing": list(r.missing_by_column.values())})
                     .assign(Share=lambda d: (d["Missing"] / max(r.rows_out, 1) * 100).round(1).astype(str) + "%"),
                     hide_index=True, width="content")
    else:
        st.markdown("- **Missing values:** none")


cfg: ColumnConfig | None = ColumnConfig(**state["cfg"]) if state.get("cfg") else None
if cfg is None or state.get("cfg_source") != (source["id"], fmcg_mode) \
        or any(c and c not in df_full.columns for c in
               (cfg.date_col, cfg.metric_col, cfg.category_col, cfg.segment_col, cfg.secondary_col)):
    confirm_columns()
    st.stop()


# --------------------------------------------------------------------------- sidebar: filters + AI

labels = cfg.labels()
TOP_N_OPTIONS = {"all": "All", "5": "Top 5", "10": "Top 10", "20": "Top 20"}
MANY_VALUES = 15


def category_filter(col: str, label: str, key: str):
    """Empty selection means 'all'. Long lists also get a Top-N shortcut."""
    values = sorted(df_full[col].astype(str).unique().tolist())
    selected = st.multiselect(label, values, key=f"flt_{key}", placeholder=f"All {label.lower()}")
    if len(values) > MANY_VALUES and cfg.metric_col:
        top = st.segmented_control(f"{label}: show", list(TOP_N_OPTIONS), format_func=TOP_N_OPTIONS.get,
                                   key=f"top_{key}", default="all")
        if top and top != "all" and not selected:
            ranked = df_full.groupby(col)[cfg.metric_col].sum().sort_values(ascending=False)
            return tuple(ranked.index[:int(top)].astype(str))
    return tuple(selected) if selected else None


with st.sidebar:
    st.header("Filters")
    date_range = None
    granularity = "week"
    dmin = dmax = None
    if cfg.date_col and df_full[cfg.date_col].notna().any():
        dmin, dmax = df_full[cfg.date_col].min().date(), df_full[cfg.date_col].max().date()
        picked = st.date_input("Date range", value=(dmin, dmax), min_value=dmin, max_value=dmax, key="flt_dates")
        if isinstance(picked, tuple) and len(picked) == 2 and picked != (dmin, dmax):
            date_range = picked
        default_gran = auto_granularity(df_full[cfg.date_col])
        granularity = st.segmented_control(
            "Compare periods by", list(GRANULARITIES), default=default_gran, format_func=str.title,
            key="granularity", help="Incomplete last periods are left out of period-over-period comparisons.",
        ) or default_gran
    cat_filter = category_filter(cfg.category_col, labels.category, "cat") if cfg.category_col else None
    seg_filter = category_filter(cfg.segment_col, labels.segment, "seg") if cfg.segment_col else None
    if st.button("Edit column mapping", icon=":material/tune:", width="stretch"):
        state["cfg_draft"] = asdict(cfg)
        state.pop("cfg", None)
        st.rerun()

    st.header("AI assistant")
    ai_disabled_by_admin = str(get_secret("DISABLE_AI", "")).lower() in {"1", "true", "yes"}
    ai_enabled, share_values, groq_api_key, groq_model = False, False, "", groq_client.MODELS[0]
    if ai_disabled_by_admin:
        st.caption("AI features are disabled for this deployment.")
    else:
        ai_enabled = st.toggle("Enable AI features", value=True, key="ai_enabled",
                               help="When off, nothing is ever sent to the AI provider.")
        if ai_enabled:
            server_key = get_secret("GROQ_API_KEY")
            if server_key:
                # used server-side only, never rendered into the page
                groq_api_key = server_key
                st.badge("AI enabled", icon=":material/check_circle:", color="green")
            else:
                groq_api_key = st.text_input("Groq API key", type="password", key="user_groq_key",
                                             help="Free at console.groq.com. Kept only in this browser session.")
            groq_model = st.selectbox("Model", groq_client.MODELS, key="groq_model",
                                      help="20B is faster with the most generous free limit. 120B handles trickier questions.")
            share_values = st.toggle("Send sample values to AI", value=False, key="share_values",
                                     help="Off: only column names, types and ranges are sent. On: also up to 5 "
                                          "example values per text column and each answer's result table.")
        with st.expander("Privacy: what the AI sees", icon=":material/shield:"):
            st.markdown(
                "**Sent to Groq when you ask a question:** your question, column names, column types, "
                "numeric min/max, date range, number of distinct values and row count.\n\n"
                "**Only if *Send sample values* is on:** up to 5 example values per text column "
                "(truncated to 40 characters) and the computed answer table (max 20 rows), so the AI "
                "can phrase the answer.\n\n"
                "**Never sent:** your file, full rows, or any API key. All calculations run on this "
                "server with pandas; the AI only proposes a query plan, it never runs code."
            )

filters = Filters(date_range=date_range, categories=cat_filter, segments=seg_filter)
df, analysis = analyse(df_full, cfg, filters, granularity)


# --------------------------------------------------------------------------- step 3: dashboard

span_text = None
if analysis and analysis.date_span:
    span_text = f"{analysis.date_span[0]:%d %b %Y} – {analysis.date_span[1]:%d %b %Y}"
ui.brand_header(right_caption=" · ".join(x for x in [source["label"], span_text, f"{len(df):,} of {len(df_full):,} rows"] if x))

if analysis is None:
    ui.empty_state("No rows match these filters", "Widen the date range or clear a filter in the sidebar.",
                   icon="filter_alt_off")
    st.stop()

def reset_widget(key, value):
    state[key] = value


def active_filter_chips():
    chips = []
    if date_range:
        chips.append((f"{date_range[0]:%d %b %Y} – {date_range[1]:%d %b %Y}", "flt_dates", (dmin, dmax)))
    for key, col_label in (("cat", labels.category), ("seg", labels.segment)):
        picked = state.get(f"flt_{key}") or []
        if picked:
            shown = ", ".join(picked[:2]) + (f" +{len(picked) - 2}" if len(picked) > 2 else "")
            chips.append((f"{col_label}: {shown}", f"flt_{key}", []))
        elif state.get(f"top_{key}") not in (None, "all"):
            chips.append((f"{col_label}: {TOP_N_OPTIONS[state[f'top_{key}']]}", f"top_{key}", "all"))
    return chips


chips = active_filter_chips()
if chips:
    with st.container(horizontal=True, key="filter_chips", vertical_alignment="center"):
        for text, key, reset in chips:
            st.button(text, key=f"chip_{key}", icon=":material/close:", icon_position="right",
                      on_click=reset_widget, args=(key, reset), help="Remove this filter")
        if len(chips) > 1:
            st.button("Clear all", key="chip_clear_all", type="tertiary",
                      on_click=lambda: [reset_widget(k, v) for _, k, v in chips])

tab_names = [("overview", ":material/dashboard: Overview"), ("ask", ":material/forum: Ask your data")]
if cfg.category_col:
    tab_names.append(("category", f":material/bar_chart: {labels.category}"))
if cfg.segment_col:
    tab_names.append(("segment", f":material/donut_small: {labels.segment}"))
if cfg.date_col and cfg.metric_col:
    tab_names.append(("trends", ":material/show_chart: Trends & forecast"))
if cfg.secondary_col:
    tab_names.append(("secondary", f":material/inventory_2: {labels.secondary}"))
tab_names.append(("data", ":material/table_view: Data"))
tabs = dict(zip([k for k, _ in tab_names], st.tabs([v for _, v in tab_names], key="main_tabs", on_change="rerun")))


def build_pdf() -> bytes:
    from core.analysis import top_n_with_other
    ps = analysis.period_series
    fc = linear_forecast(ps.complete, periods_ahead=4) if ps is not None else None
    tags = {"opportunity": "Opportunity", "risk": "Risk", "info": "Info"}
    data = ReportData(
        title="Performance report", app_name=theme.APP_NAME, source_label=source["label"], date_span=span_text,
        filters=[text for text, _, _ in chips],
        kpis=[(k.label, k.display, k.delta_pct, k.higher_is_better) for k in analysis.kpis],
        insights=[(i.kind, tags[i.kind], i.headline, i.text) for i in analysis.insights],
        trend=ps.values if ps is not None else None, trend_label=labels.metric,
        partial_last=bool(ps and ps.partial_last), forecast=fc,
        categories=top_n_with_other(analysis.category_table, 10) if analysis.category_table is not None else None,
        category_label=labels.category.lower(),
    )
    pdf, warnings = build_report(data)
    state["pdf_warnings"] = warnings
    return pdf


# ---- overview
if tabs["overview"].open:
    with tabs["overview"]:
        ui.kpi_row(analysis.kpis)
        if (cap := comparison_caption(analysis)):
            st.caption(cap)

        ui.section_header("Findings", "Generated from the filtered data. Risks first.")
        ui.insight_grid(analysis.insights)

        left, right = st.columns([3, 2])
        with left, st.container(border=True):
            ui.section_header(f"{labels.metric} over time", f"Per {granularity}")
            ps = analysis.period_series
            if ps is not None and len(ps.values) > 1:
                ui.chart(charts.trend(ps.values, labels.metric, partial_last=ps.partial_last, height=320))
            else:
                st.caption("Confirm a date column and a metric to see the trend.")
        with right, st.container(border=True):
            ui.section_header(f"Top {labels.category.lower()}", f"by {labels.metric.lower()}")
            if analysis.category_table is not None:
                ui.chart(charts.category_bars(analysis.category_table, labels.metric, top_n=8))
            else:
                st.caption("Confirm a grouping column to compare groups.")

        st.download_button("Download PDF report", data=build_pdf, on_click="ignore",
                           file_name=f"report_{datetime.now():%Y%m%d_%H%M}.pdf", mime="application/pdf",
                           icon=":material/picture_as_pdf:")
        for w in state.pop("pdf_warnings", []):
            st.warning(w)


# ---- ask
def render_ai_turn(turn, idx):
    with st.chat_message("user", avatar=":material/person:"):
        st.text(turn["question"])
    with st.chat_message("assistant", avatar=":material/insights:"):
        answer = groq_client.safe_markdown(turn["answer"])
        with st.container(border=True, key=f"answer_{idx}"):
            st.markdown(answer)
            result = turn.get("result")
            if isinstance(result, (pd.DataFrame, pd.Series)) and len(result) <= 25:
                ui.show_table(result, hide_index=True)
            with st.container(horizontal=True):
                if result is not None:
                    with st.expander("Show calculation", icon=":material/function:"):
                        for i, step in enumerate(turn.get("steps", []), 1):
                            st.markdown(f"{i}. {step}")
                        if isinstance(result, (pd.DataFrame, pd.Series)):
                            ui.show_table(result)
                        else:
                            st.write(result)
                with st.popover("Copy", icon=":material/content_copy:"):
                    st.caption("Use the copy icon in the box below.")
                    copy_text = answer.replace("**", "")
                    if isinstance(result, (pd.DataFrame, pd.Series)):
                        copy_text += "\n\n" + groq_client.summarize_result(result, max_rows=50)
                    st.code(copy_text, language=None, wrap_lines=True)


def suggested_questions() -> list:
    m = labels.metric.lower()
    qs = []
    if cfg.category_col and cfg.metric_col:
        qs.append(f"Top 5 {labels.category.lower()} by {m}")
    if cfg.date_col and cfg.metric_col:
        qs.append(f"{labels.metric} per month this year")
    if cfg.segment_col and cfg.metric_col:
        qs.append(f"Average {m} by {labels.segment.lower()}")
    if cfg.category_col and cfg.metric_col and cfg.agg == "sum":
        qs.append(f"Share of {m} by {labels.category.lower()}")
    if cfg.category_col:
        qs.append(f"How many records per {labels.category.lower()}?")
    return qs[:4]


def queue_suggestion():
    state["pending_question"] = state.get("ask_suggestion")
    state["ask_suggestion"] = None


if tabs["ask"].open:
    with tabs["ask"]:
        ui.section_header("Ask your data", "Ask in plain language. The AI turns the question into a query plan; "
                                           "the calculation runs here with pandas.")
        if not ai_enabled:
            st.info("AI features are turned off. Enable them in the sidebar to ask questions.")
        elif not groq_api_key:
            st.warning("Add a Groq API key in the sidebar to use this feature (free at console.groq.com).")
        else:
            history = state.setdefault("chat_history", [])
            st.pills("Suggested questions", suggested_questions(), key="ask_suggestion",
                     on_change=queue_suggestion, label_visibility="collapsed")
            for i, turn in enumerate(history):
                render_ai_turn(turn, i)
            question = st.chat_input("Ask a question about your data...") or state.pop("pending_question", None)
            if question:
                with st.spinner("Analysing..."):
                    outcome = groq_client.answer_question(question, df, groq_api_key, groq_model,
                                                          share_values=share_values)
                render_ai_turn(outcome, len(history))
                history.append(outcome)
            if history and st.button("Clear conversation", icon=":material/delete_sweep:"):
                state["chat_history"] = []
                st.rerun()


# ---- category
if "category" in tabs and tabs["category"].open:
    with tabs["category"]:
        if not cfg.metric_col:
            st.warning("Confirm a metric column to compare groups.")
        else:
            left, right = st.columns([3, 2])
            with left, st.container(border=True):
                ui.section_header(f"{labels.metric} by {labels.category.lower()}")
                ui.chart(charts.category_bars(analysis.category_table, labels.metric, top_n=12))
            with right, st.container(border=True):
                ui.section_header("Share of total")
                if cfg.agg == "sum":
                    ui.chart(charts.share(analysis.category_table))
                else:
                    st.caption("Shares are only meaningful for summed metrics.")
            with st.container(border=True):
                ui.section_header("Growth: first half vs second half",
                                  "The selected date range split into two equal halves.")
                g = analysis.growth_table
                if g is not None:
                    st.dataframe(
                        g.rename(columns={"earlier_period": "First half", "later_period": "Second half",
                                          "change_pct": "Change %"}),
                        width="stretch",
                        column_config={"First half": st.column_config.NumberColumn(format="compact"),
                                       "Second half": st.column_config.NumberColumn(format="compact"),
                                       "Change %": st.column_config.NumberColumn(format="%+.1f%%")},
                    )
                else:
                    st.caption("Needs a date column with at least two distinct dates.")
            if cfg.secondary_col:
                with st.container(border=True):
                    ui.section_header(f"{labels.metric} vs {labels.secondary.lower()}")
                    sc = df.groupby(cfg.category_col)[[cfg.metric_col, cfg.secondary_col]].sum().reset_index()
                    ui.chart(charts.scatter_labeled(sc, cfg.metric_col, cfg.secondary_col, cfg.category_col,
                                                    labels.metric, labels.secondary))


# ---- segment
if "segment" in tabs and tabs["segment"].open:
    with tabs["segment"]:
        if not cfg.metric_col:
            st.warning("Confirm a metric column to analyse segments.")
        else:
            seg = df.groupby(cfg.segment_col)[cfg.metric_col].agg(["sum", "mean", "count"])
            left, right = st.columns(2)
            with left, st.container(border=True):
                ui.section_header(f"Total {labels.metric.lower()}", f"by {labels.segment.lower()}")
                ui.chart(charts.category_bars(seg["sum"], labels.metric, top_n=10))
            with right, st.container(border=True):
                ui.section_header(f"Average {labels.metric.lower()} per record", f"by {labels.segment.lower()}")
                ui.chart(charts.simple_bars(seg["mean"].head(20), f"Avg {labels.metric.lower()}"))
            if cfg.category_col:
                with st.container(border=True):
                    ui.section_header(f"{labels.category} × {labels.segment.lower()}")
                    top_cats = analysis.category_table.index[:15]
                    pivot = df[df[cfg.category_col].isin(top_cats)].pivot_table(
                        index=cfg.category_col, columns=cfg.segment_col, values=cfg.metric_col,
                        aggfunc=cfg.agg, fill_value=0)
                    ui.chart(charts.heatmap(pivot))
            with st.container(border=True):
                ui.section_header("Summary")
                st.dataframe(seg.rename(columns={"sum": "Total", "mean": "Average", "count": "Records"})
                             .sort_values("Total", ascending=False), width="stretch",
                             column_config={"Total": st.column_config.NumberColumn(format="compact"),
                                            "Average": st.column_config.NumberColumn(format="%.1f")})


# ---- trends
if "trends" in tabs and tabs["trends"].open:
    with tabs["trends"]:
        ps = analysis.period_series
        if ps is None or len(ps.values) < 2:
            st.info(f"Not enough date coverage to plot a {granularity} trend.")
        else:
            with st.container(border=True):
                ui.section_header(f"{labels.metric} per {granularity}", "With a 4-period moving average")
                ui.chart(charts.trend(ps.values, labels.metric, moving_avg=4, partial_last=ps.partial_last))
            with st.container(border=True):
                ui.section_header("Forecast: next 4 periods",
                                  "Linear trend fitted on complete periods only. Useful for direction, "
                                  "not a substitute for a full forecasting model.")
                fc = linear_forecast(ps.complete, periods_ahead=4)
                if fc is not None:
                    ui.chart(charts.trend(ps.complete, labels.metric, forecast=fc))
                    st.caption(f"Underlying trend: **{fc.direction}**. Shaded band: ±1.96 × residual spread.")
                else:
                    st.caption(f"Needs at least 4 complete {granularity} periods.")
            if cfg.category_col:
                with st.container(border=True):
                    ui.section_header(f"{labels.metric} by {labels.category.lower()} over time",
                                      "Top 7 groups; the rest are combined as Other")
                    bucket = df[cfg.date_col].dt.to_period(GRANULARITIES[granularity]).dt.start_time
                    multi = df.assign(**{cfg.date_col: bucket}).dropna(subset=[cfg.date_col])
                    ui.chart(charts.lines_by_category(multi, cfg.date_col, cfg.category_col, cfg.metric_col))


# ---- secondary
if "secondary" in tabs and tabs["secondary"].open:
    with tabs["secondary"]:
        rt = ratio_table(df, cfg)
        if rt is None:
            st.info("Pick a main metric and a grouping to compare against the secondary metric.")
        else:
            left, right = st.columns(2)
            with left, st.container(border=True):
                ui.section_header(f"{labels.secondary} by {labels.category.lower()}")
                ui.chart(charts.category_bars(rt[cfg.secondary_col], labels.secondary, top_n=12))
            with right, st.container(border=True):
                ui.section_header(f"{labels.metric} ÷ {labels.secondary.lower()}",
                                  "High values may mean the secondary metric isn't keeping pace")
                ui.chart(charts.simple_bars(rt["ratio_pct"].dropna().head(20), "Ratio %"))

            def status(p):
                if pd.isna(p):
                    return "No data"
                return "High" if p > 90 else "Low" if p < 50 else "Balanced"

            with st.container(border=True):
                ui.section_header("Ratio table")
                st.dataframe(rt.assign(Status=rt["ratio_pct"].map(status))
                             .rename(columns={cfg.metric_col: labels.metric, cfg.secondary_col: labels.secondary,
                                              "ratio_pct": "Ratio %"}),
                             width="stretch",
                             column_config={labels.metric: st.column_config.NumberColumn(format="compact"),
                                            labels.secondary: st.column_config.NumberColumn(format="compact"),
                                            "Ratio %": st.column_config.NumberColumn(format="%.1f%%")})


# ---- data
if tabs["data"].open:
    with tabs["data"]:
        with st.container(border=True):
            ui.section_header("Cleaned data", f"{len(df):,} rows after filters")
            search = st.text_input("Search any column", placeholder="Type to filter rows…",
                                   label_visibility="collapsed")
            view = df
            if search:
                mask = df.astype(str).apply(lambda c: c.str.contains(search, case=False, na=False, regex=False)).any(axis=1)
                view = df[mask]
            st.dataframe(view, width="stretch", hide_index=True)
            st.download_button("Download CSV", data=lambda: df.to_csv(index=False).encode("utf-8"), on_click="ignore",
                               file_name=f"cleaned_data_{datetime.now():%Y%m%d_%H%M}.csv", mime="text/csv",
                               icon=":material/download:")
        with st.container(border=True):
            ui.section_header("Data quality", "What the cleaning step changed")
            render_data_quality()
