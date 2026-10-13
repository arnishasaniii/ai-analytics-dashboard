"""
Commercial & General Data Analytics Dashboard
------------------------------------------------
A drag-and-drop Streamlit app that works two ways:

  - FMCG / Retail mode: auto-detects commercial columns (volume, revenue,
    retail account, campaign, stock) the way the original version did.
  - General Data mode: works on ANY csv/xlsx file — you confirm which
    column is the date, which is the main metric, and which is the
    grouping/category, and the whole dashboard adapts to that.

Either way you get: cleaned data, KPIs, written analyst-style findings,
interactive charts, a natural-language "Ask Your Data" chat (free, via
Groq), a PDF export of the executive summary, and a CSV download of the
cleaned data.


"""

import io
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ai import groq_client
from core import auth
from core.cleaning import MISSING_TEXT, clean_data
from core.detection import existing_date_columns, find_first_match, guess_category_columns
from core.forecast import linear_forecast
from core.insights import Labels, category_growth_table, fmt_num, generate_insights
from core.metrics import (AGGREGATIONS, GRANULARITIES, aggregate_periods, auto_granularity,
                          period_label, period_over_period)
from reports.pdf import generate_pdf_report


st.set_page_config(page_title="Data Analytics Dashboard", page_icon="📊", layout="wide")
st.title("📊 Data Analytics Dashboard")
st.caption(
    "Drop a CSV or Excel file below. The app cleans it, builds a full "
    "dashboard, and writes up the key findings the way a senior analyst would."
)

def get_secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


def check_password():
    configured_password = get_secret("APP_PASSWORD")
    if not configured_password:
        return True

    state = st.session_state
    if state.get("auth_ok", False):
        return True

    def password_entered():
        supplied = state.pop("password", "")
        state["auth_last"] = auth.register_attempt(state, supplied, configured_password)

    locked_for = auth.seconds_remaining(state)
    st.text_input("Password", type="password", on_change=password_entered, key="password",
                  disabled=locked_for > 0)
    if locked_for > 0:
        st.error(f"Too many incorrect attempts. Try again in {locked_for} seconds.")
    elif state.get("auth_last") == "wrong":
        st.error("Incorrect password.")
    return False


if not check_password():
    st.stop()

@st.cache_data(show_spinner=False)
def load_raw_file(file_bytes: bytes, file_name: str) -> pd.DataFrame:
    buffer = io.BytesIO(file_bytes)
    if file_name.lower().endswith(".csv"):
        try:
            df = pd.read_csv(buffer)
        except UnicodeDecodeError:
            buffer.seek(0)
            df = pd.read_csv(buffer, encoding="latin1")
    else:
        df = pd.read_excel(buffer)
    return df


@st.cache_data(show_spinner=False)
def cached_clean(raw: pd.DataFrame, fmcg_mode: bool):
    return clean_data(raw, fmcg_mode=fmcg_mode)


def label_for(col):
    return col.replace("_", " ").title() if col else None


def opt_index(options, value):
   
    try:
        return options.index(value)
    except (ValueError, TypeError):
        return 0


SAMPLE_FILES = {"FMCG sales demo": "data/samples/fmcg_sales_demo.csv", "HR demo": "data/samples/hr_demo.csv"}

uploaded_file = st.file_uploader("📁 Drop your CSV or Excel file here", type=["csv", "xlsx"])
sample_cols = st.columns(len(SAMPLE_FILES))
for (sample_name, sample_path), col in zip(SAMPLE_FILES.items(), sample_cols):
    if col.button(f"Try with {sample_name}"):
        st.session_state["sample_file"] = sample_path

if uploaded_file is not None:
    st.session_state.pop("sample_file", None)
    file_bytes, file_name = uploaded_file.getvalue(), uploaded_file.name
elif st.session_state.get("sample_file"):
    with open(st.session_state["sample_file"], "rb") as fh:
        file_bytes, file_name = fh.read(), st.session_state["sample_file"]
else:
    st.info("⬆️ Waiting for a file... Upload any CSV or Excel export.")
    st.stop()

with st.spinner("Reading file..."):
    try:
        raw_df = load_raw_file(file_bytes, file_name)
    except Exception as e:
        st.error(f"Could not read the file: {e}")
        st.stop()

if raw_df.empty:
    st.error("The uploaded file appears to be empty.")
    st.stop()

st.sidebar.header("📊 Analysis Mode")
analysis_mode = st.sidebar.radio(
    "Data type", ["FMCG / Retail", "General Data"], index=0,
    help="FMCG mode auto-detects commercial columns (revenue, accounts, campaigns, "
         "stock) and renames common aliases. General mode leaves column names as they are.",
)
is_fmcg_mode = analysis_mode == "FMCG / Retail"

with st.spinner("Cleaning and standardizing data..."):
    df_full, cleaning_report = cached_clean(raw_df, is_fmcg_mode)

st.success(f"File loaded — {df_full.shape[0]:,} rows × {df_full.shape[1]} columns after cleaning.")


def render_data_quality(report):
    r = report
    with st.expander("Data quality — what cleaning changed", expanded=False):
        st.markdown(
            f"- **Rows:** {r.rows_in:,} in → {r.rows_out:,} kept "
            f"({r.duplicates_removed:,} exact duplicates removed, {r.empty_rows_dropped:,} empty rows removed)\n"
            f"- **Columns:** {r.cols_in} in → {r.cols_out} kept"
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
            st.markdown("- **Missing values** (numbers are left blank and ignored in totals/averages; "
                        f"text is shown as `{MISSING_TEXT}`):")
            st.dataframe(
                pd.DataFrame({"column": list(r.missing_by_column), "missing": list(r.missing_by_column.values())})
                .assign(share=lambda t: (t["missing"] / max(r.rows_out, 1) * 100).round(1).astype(str) + "%"),
                hide_index=True, width="content",
            )
        else:
            st.markdown("- **Missing values:** none")


render_data_quality(cleaning_report)

numeric_cols = df_full.select_dtypes(include=[np.number]).columns.tolist()
text_cols = [c for c in df_full.columns if pd.api.types.is_object_dtype(df_full[c]) or pd.api.types.is_string_dtype(df_full[c])]
date_options = existing_date_columns(df_full)

if is_fmcg_mode:
    volume_guess = find_first_match(df_full, "volume", ["volume", "unit", "qty", "quantity", "case"])
    revenue_guess = find_first_match(df_full, "revenue", ["revenue", "sales", "turnover", "value", "amount"])
    account_guess = find_first_match(df_full, "account_name", ["account", "retail", "customer", "store", "outlet", "partner"])
    date_guess = find_first_match(df_full, "date", ["date", "period", "month", "week"])
    stock_guess = find_first_match(df_full, "stock", ["stock", "inventory", "allocat"])
    campaign_guess = find_first_match(df_full, "campaign", ["campaign", "promo"])

    metric_guess = revenue_guess or volume_guess or (numeric_cols[0] if numeric_cols else None)
    secondary_metric_guess = stock_guess or (volume_guess if volume_guess != metric_guess else None)
    ranked_text = guess_category_columns(df_full, text_cols)
    category_guess = account_guess or (ranked_text[0] if ranked_text else None)
    segment_guess = campaign_guess or next((c for c in ranked_text if c != category_guess), None)
else:
    date_guess = date_options[0] if date_options else None
    metric_guess = numeric_cols[0] if numeric_cols else None
    remaining_numeric = [c for c in numeric_cols if c != metric_guess]
    secondary_metric_guess = remaining_numeric[0] if remaining_numeric else None
    ranked_text = guess_category_columns(df_full, text_cols)
    category_guess = ranked_text[0] if ranked_text else None
    remaining_text = [c for c in ranked_text if c != category_guess]
    segment_guess = remaining_text[0] if remaining_text else None

st.markdown("### ⚙️ Confirm what your columns mean")
st.caption("Auto-detected below — change anything that's wrong before the dashboard builds.")

date_choices = ["(none)"] + date_options
metric_choices = numeric_cols if numeric_cols else ["(none)"]
category_choices = ["(none)"] + text_cols

c1, c2, c3 = st.columns(3)
with c1:
    date_pick = st.selectbox("📅 Date / time column", date_choices, index=opt_index(date_choices, date_guess))
with c2:
    metric_pick = st.selectbox("🔢 Main metric to analyze", metric_choices, index=opt_index(metric_choices, metric_guess))
with c3:
    category_pick = st.selectbox("🏷️ Main grouping / category column", category_choices, index=opt_index(category_choices, category_guess))

date_col = None if date_pick == "(none)" else date_pick
metric_col = None if metric_pick == "(none)" else metric_pick
category_col = None if category_pick == "(none)" else category_pick

with st.expander("Advanced (optional): secondary metric & secondary grouping"):
    ac1, ac2 = st.columns(2)
    secondary_choices = ["(none)"] + [c for c in numeric_cols if c != metric_col]
    segment_choices = ["(none)"] + [c for c in text_cols if c != category_col]
    with ac1:
        secondary_pick = st.selectbox(
            "Secondary metric (e.g. stock, cost, headcount)", secondary_choices,
            index=opt_index(secondary_choices, secondary_metric_guess),
        )
    with ac2:
        segment_pick = st.selectbox(
            "Secondary grouping (e.g. campaign, channel, region)", segment_choices,
            index=opt_index(segment_choices, segment_guess),
        )
    secondary_metric_col = None if secondary_pick == "(none)" else secondary_pick
    segment_col = None if segment_pick == "(none)" else segment_pick
    metric_agg = st.radio(
        "Combine the main metric per period/group as", list(AGGREGATIONS), horizontal=True,
        format_func=AGGREGATIONS.get,
        help="Use Sum for amounts like revenue or units; Average for rates, scores or salaries.",
    )

metric_label = label_for(metric_col) or "Metric"
category_label = label_for(category_col) or "Category"
segment_label = label_for(segment_col) or "Segment"
secondary_metric_label = label_for(secondary_metric_col) or "Secondary Metric"

st.divider()

st.sidebar.header("🔎 Filters")
df = df_full.copy()

if date_col and df[date_col].notna().any():
    min_date, max_date = df[date_col].min().date(), df[date_col].max().date()
    date_range = st.sidebar.date_input("Date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start, end = date_range
        df = df[(df[date_col].dt.date >= start) & (df[date_col].dt.date <= end)]

granularity = "week"
if date_col and df_full[date_col].notna().any():
    default_gran = auto_granularity(df_full[date_col])
    granularity = st.sidebar.selectbox(
        "Compare periods by", list(GRANULARITIES), index=list(GRANULARITIES).index(default_gran),
        format_func=str.title,
        help=f"Auto-selected '{default_gran}' from the span of your dates. Incomplete last periods "
             "are excluded from period-over-period comparisons.",
    )

if category_col:
    all_categories = sorted(df_full[category_col].unique().tolist())
    selected_categories = st.sidebar.multiselect(f"{category_label}", all_categories, default=all_categories)
    df = df[df[category_col].isin(selected_categories)]

if segment_col:
    all_segments = sorted(df_full[segment_col].unique().tolist())
    selected_segments = st.sidebar.multiselect(f"{segment_label}", all_segments, default=all_segments)
    df = df[df[segment_col].isin(selected_segments)]

if df.empty:
    st.warning("No rows match the current filters — widen your selection in the sidebar.")
    st.stop()

st.sidebar.caption(f"Showing {len(df):,} of {len(df_full):,} rows after filters.")

st.sidebar.header("AI assistant")
ai_disabled_by_admin = str(get_secret("DISABLE_AI", "")).lower() in {"1", "true", "yes"}
ai_enabled = False
share_values = False
groq_api_key = ""
groq_model = groq_client.MODELS[0]

if ai_disabled_by_admin:
    st.sidebar.caption("AI features are disabled for this deployment.")
else:
    ai_enabled = st.sidebar.toggle(
        "Enable AI features", value=True,
        help="When off, nothing is ever sent to the AI provider.",
    )
    if ai_enabled:
        # The server-side key is used directly and never rendered into the page.
        server_key = get_secret("GROQ_API_KEY")
        if server_key:
            groq_api_key = server_key
            st.sidebar.success("AI enabled", icon=":material/check_circle:")
        else:
            groq_api_key = st.sidebar.text_input(
                "Groq API key", type="password",
                help="Get a free key at console.groq.com. Kept only in this browser session.",
            )
        groq_model = st.sidebar.selectbox(
            "Model", groq_client.MODELS, index=0,
            help="20B is faster with the most generous free limit. 120B handles trickier questions.",
        )
        share_values = st.sidebar.toggle(
            "Send sample values to AI", value=False,
            help="Off: only column names, types and ranges are sent. "
                 "On: also up to 5 example values per text column and the result table of each question.",
        )
    with st.sidebar.expander("Privacy: what the AI sees"):
        st.markdown(
            "**Sent to Groq when you ask a question:** your question, column names, column types, "
            "numeric min/max, date range, number of distinct values and row count.\n\n"
            "**Only if *Send sample values* is on:** up to 5 example values per text column "
            "(truncated to 40 characters) and the computed answer table (max 20 rows), so the AI "
            "can phrase the answer.\n\n"
            "**Never sent:** your file, full rows, or any API key. All calculations run on this "
            "server with pandas; the AI only proposes a query plan, it never runs code."
        )

# ---- computed once, reused by every tab and the PDF ----
labels = Labels(metric=metric_label, category=category_label, segment=segment_label,
                secondary=secondary_metric_label)
period_series = aggregate_periods(df, date_col, metric_col, granularity, metric_agg) if metric_col else None
comparison = period_over_period(period_series)
insights = generate_insights(
    df, metric_col=metric_col, category_col=category_col, date_col=date_col, segment_col=segment_col,
    secondary_col=secondary_metric_col, comparison=comparison, granularity=granularity,
    agg=metric_agg, labels=labels,
)
metric_total = (df[metric_col].sum() if metric_agg == "sum" else df[metric_col].mean()) if metric_col else None
kpi_values = [
    (f"{'Total' if metric_agg == 'sum' else 'Average'} {metric_label}", fmt_num(metric_total)),
    (f"Total {secondary_metric_label}" if secondary_metric_col else "Records",
     fmt_num(df[secondary_metric_col].sum()) if secondary_metric_col else f"{len(df):,}"),
    (f"Active {category_label}s" if category_col else "Rows",
     f"{df[category_col].nunique():,}" if category_col else f"{len(df):,}"),
    (f"{granularity.title()}-over-{granularity} change",
     f"{comparison.pct_change:+.1f}%" if comparison and comparison.pct_change is not None else "N/A"),
]


def render_ai_turn(turn):
    with st.chat_message("user"):
        st.text(turn["question"])
    with st.chat_message("assistant"):
        st.markdown(groq_client.safe_markdown(turn["answer"]))
        result = turn.get("result")
        if result is not None:
            with st.expander("Show calculation"):
                for i, step in enumerate(turn.get("steps", []), 1):
                    st.markdown(f"{i}. {step}")
                if isinstance(result, (pd.DataFrame, pd.Series)):
                    st.dataframe(result, width="stretch")
                else:
                    st.write(result)


tab_labels = ["📋 Executive Summary", "🤖 Ask Your Data"]
if category_col:
    tab_labels.append(f"📊 {category_label} Performance")
if segment_col:
    tab_labels.append(f"🎯 {segment_label} Analysis")
if date_col:
    tab_labels.append("📈 Trends & Forecast")
if secondary_metric_col:
    tab_labels.append(f"📦 {secondary_metric_label} Analysis")
tab_labels.append("🔍 Data Explorer")

tabs = st.tabs(tab_labels)
_iter = iter(tabs)
tab_summary = next(_iter)
tab_ask = next(_iter)
tab_category = next(_iter) if category_col else None
tab_segment = next(_iter) if segment_col else None
tab_trends = next(_iter) if date_col else None
tab_secondary = next(_iter) if secondary_metric_col else None
tab_explorer = next(_iter)

with tab_summary:
    st.markdown("### Key Performance Indicators")
    for kpi_col, (label, value) in zip(st.columns(len(kpi_values)), kpi_values):
        kpi_col.metric(label, value)
    if comparison is not None:
        caption = (f"Change compares {period_label(comparison.current_start, granularity)} with "
                   f"{period_label(comparison.previous_start, granularity)}.")
        if comparison.excluded_partial is not None:
            caption += (f" {period_label(comparison.excluded_partial, granularity).capitalize()} is incomplete "
                        "and is not used for the comparison.")
        st.caption(caption)

    st.divider()
    st.markdown("### 🧠 Analyst Findings")
    st.caption("Auto-generated directly from the filtered data above — not templated text.")
    for item in insights:
        st.markdown(f"- {item.text}")

    st.divider()
    st.markdown("### Overview")
    ts = period_series.values if period_series is not None else None
    if ts is not None and len(ts) > 0:
        fig = px.area(x=ts.index, y=ts.values, title=f"{metric_label} Trend ({granularity.title()})",
                      labels={"x": "Date", "y": metric_label})
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("No date column confirmed — trend overview unavailable.")

    st.divider()
    try:
        pdf_bytes, pdf_warnings = generate_pdf_report(kpi_values, [i.text for i in insights], ts, metric_label)
        for w in pdf_warnings:
            st.warning(w)
        st.download_button(
            "📄 Download Executive Summary (PDF)", data=pdf_bytes,
            file_name=f"executive_summary_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
            mime="application/pdf",
        )
    except Exception as e:
        st.warning(f"PDF export failed ({type(e).__name__}: {e}).")


with tab_ask:
    st.markdown("### Ask a question")
    st.caption(
        "Ask in plain language, e.g. \"Top 5 accounts by revenue last month\". The AI turns the "
        "question into a query plan; the calculation itself runs here with pandas."
    )

    if not ai_enabled:
        st.info("AI features are turned off. Enable them in the sidebar to ask questions.")
    elif not groq_api_key:
        st.warning("Add a Groq API key in the sidebar to use this feature (free at console.groq.com).")
    else:
        if "chat_history" not in st.session_state:
            st.session_state.chat_history = []

        for turn in st.session_state.chat_history:
            render_ai_turn(turn)

        question = st.chat_input("Ask a question about your data...")
        if question:
            with st.spinner("Analyzing..."):
                outcome = groq_client.answer_question(question, df, groq_api_key, groq_model,
                                                      share_values=share_values)
            render_ai_turn(outcome)
            st.session_state.chat_history.append(outcome)

        if st.session_state.chat_history:
            if st.button("Clear conversation"):
                st.session_state.chat_history = []
                st.rerun()

if tab_category:
    with tab_category:
        if not metric_col:
            st.warning("No metric column confirmed — this tab needs one.")
        else:
            st.markdown(f"### Performance by {category_label}")
            col1, col2 = st.columns([2, 1])
            cat_df = df.groupby(category_col)[metric_col].sum().sort_values(ascending=False).reset_index()

            with col1:
                fig_bar = px.bar(cat_df, x=category_col, y=metric_col, title=f"{metric_label} by {category_label}",
                                  text_auto=".2s", color=metric_col, color_continuous_scale="Teal")
                fig_bar.update_layout(xaxis_title=category_label, yaxis_title=metric_label, showlegend=False)
                st.plotly_chart(fig_bar, width="stretch")
            with col2:
                fig_pie = px.pie(cat_df, names=category_col, values=metric_col, title="Share of Total", hole=0.45)
                st.plotly_chart(fig_pie, width="stretch")

            st.markdown("### Growth: Earlier Period vs. Later Period")
            growth_table = category_growth_table(df, category_col, metric_col, date_col)
            if growth_table is not None:
                display_table = growth_table.copy()
                display_table.columns = ["Earlier Period", "Later Period", "Change %"]
                st.dataframe(
                    display_table.style.format({
                        "Earlier Period": "{:,.0f}", "Later Period": "{:,.0f}", "Change %": "{:+.1f}%"
                    }).background_gradient(subset=["Change %"], cmap="RdYlGn"),
                    width="stretch",
                )
            else:
                st.info("Not enough date coverage to split into earlier/later periods.")

            if secondary_metric_col:
                st.markdown(f"### {metric_label} vs. {secondary_metric_label} by {category_label}")
                scatter_df = df.groupby(category_col)[[metric_col, secondary_metric_col]].sum().reset_index()
                fig_scatter = px.scatter(
                    scatter_df, x=metric_col, y=secondary_metric_col, text=category_col,
                    size=metric_col, color=category_col,
                    title=f"{metric_label} vs. {secondary_metric_label} (bubble = {metric_label.lower()} size)",
                )
                fig_scatter.update_traces(textposition="top center")
                st.plotly_chart(fig_scatter, width="stretch")


if tab_segment:
    with tab_segment:
        if not metric_col:
            st.warning("No metric column confirmed — segment analysis needs one.")
        else:
            st.markdown(f"### {segment_label} Performance")
            seg_totals = df.groupby(segment_col)[metric_col].agg(["sum", "mean", "count"]).reset_index()
            seg_totals.columns = [segment_col, "total", "average", "records"]
            seg_totals = seg_totals.sort_values("total", ascending=False)

            col1, col2 = st.columns(2)
            with col1:
                fig1 = px.bar(seg_totals, x=segment_col, y="total", title=f"Total {metric_label} by {segment_label}", text_auto=".2s")
                fig1.update_layout(xaxis_title=segment_label, yaxis_title=metric_label)
                st.plotly_chart(fig1, width="stretch")
            with col2:
                fig2 = px.bar(seg_totals, x=segment_col, y="average", title=f"Average {metric_label} per Record",
                               text_auto=".2s", color_discrete_sequence=["#EF553B"])
                fig2.update_layout(xaxis_title=segment_label, yaxis_title=f"Avg {metric_label}")
                st.plotly_chart(fig2, width="stretch")

            if category_col:
                st.markdown(f"### {metric_label} Heatmap — {category_label} × {segment_label}")
                pivot = df.pivot_table(index=category_col, columns=segment_col, values=metric_col, aggfunc="sum", fill_value=0)
                fig_heat = px.imshow(pivot, text_auto=".2s", aspect="auto", color_continuous_scale="Blues")
                st.plotly_chart(fig_heat, width="stretch")

            st.markdown("### Summary Table")
            st.dataframe(seg_totals.rename(columns={"total": "Total", "average": "Average", "records": "Records"}), width="stretch")

if tab_trends:
    with tab_trends:
        if not metric_col:
            st.warning("No metric column confirmed — trend analysis needs one.")
        else:
            st.markdown("### Trend with Moving Average")
            ts = period_series.values if period_series is not None else None
            if ts is not None and len(ts) >= 2:
                ma_window = min(4, len(ts))
                moving_avg = ts.rolling(window=ma_window, min_periods=1).mean()
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=ts.index, y=ts.values, mode="lines+markers", name=metric_label))
                fig.add_trace(go.Scatter(x=moving_avg.index, y=moving_avg.values, mode="lines",
                                         name=f"{ma_window}-period moving avg", line=dict(dash="dash")))
                if period_series.partial_last:
                    fig.add_trace(go.Scatter(x=[ts.index[-1]], y=[ts.values[-1]], mode="markers",
                                             name="Incomplete period", marker=dict(symbol="circle-open", size=12)))
                fig.update_layout(title=f"{metric_label} — {granularity.title()} trend & moving average",
                                  xaxis_title="Date", yaxis_title=metric_label)
                st.plotly_chart(fig, width="stretch")

                st.markdown("### Simple Trend Forecast (Next 4 Periods)")
                st.caption("A linear trend fitted on complete periods only — useful for direction, "
                           "not a substitute for a full forecasting model.")
                fc = linear_forecast(period_series.complete, periods_ahead=4)
                if fc is not None:
                    hist = period_series.complete
                    fig_fc = go.Figure()
                    fig_fc.add_trace(go.Scatter(x=hist.index, y=hist.values, mode="lines+markers", name="Actual"))
                    fig_fc.add_trace(go.Scatter(x=fc.values.index, y=fc.values.values, mode="lines+markers",
                                                name="Forecast", line=dict(dash="dot")))
                    fig_fc.update_layout(title=f"{metric_label} forecast — trend is {fc.direction}",
                                         xaxis_title="Date", yaxis_title=metric_label)
                    st.plotly_chart(fig_fc, width="stretch")
                else:
                    st.info(f"Not enough complete {granularity} periods to build a forecast (need at least 4).")
            else:
                st.info(f"Not enough date coverage to plot a {granularity} trend.")

            if category_col:
                st.markdown(f"### Trend by {category_label}")
                multi_ts = df.dropna(subset=[date_col]).groupby(
                    [df[date_col].dt.to_period(GRANULARITIES[granularity]).dt.start_time.rename(date_col), category_col]
                )[metric_col].agg(metric_agg).reset_index()
                fig_multi = px.line(multi_ts, x=date_col, y=metric_col, color=category_col,
                                    title=f"{metric_label} over time by {category_label}", markers=True)
                st.plotly_chart(fig_multi, width="stretch")

if tab_secondary:
    with tab_secondary:
        st.markdown(f"### {secondary_metric_label} Overview")
        col1, col2 = st.columns(2)
        with col1:
            st.metric(f"Total {secondary_metric_label}", fmt_num(df[secondary_metric_col].sum()))
        with col2:
            if metric_col:
                total_secondary = df[secondary_metric_col].sum()
                ratio = df[metric_col].sum() / total_secondary * 100 if total_secondary else np.nan
                st.metric(f"Overall {metric_label} ÷ {secondary_metric_label} Ratio", f"{ratio:.1f}%" if not np.isnan(ratio) else "N/A")

        if category_col:
            st.markdown(f"### {secondary_metric_label} by {category_label}")
            sec_df = df.groupby(category_col)[secondary_metric_col].sum().sort_values(ascending=False).reset_index()
            fig_sec = px.bar(sec_df, x=category_col, y=secondary_metric_col, title=f"{secondary_metric_label} by {category_label}",
                              color=secondary_metric_col, color_continuous_scale="Purples")
            st.plotly_chart(fig_sec, width="stretch")

            if metric_col:
                st.markdown("### Ratio & Outliers")
                st.caption(
                    f"Ratio = {metric_label} ÷ {secondary_metric_label}. Unusually high values may mean "
                    f"{secondary_metric_label.lower()} isn't keeping pace; unusually low values may mean a surplus."
                )
                risk_df = df.groupby(category_col)[[metric_col, secondary_metric_col]].sum()
                risk_df["ratio_pct"] = np.where(risk_df[secondary_metric_col] > 0,
                                                 risk_df[metric_col] / risk_df[secondary_metric_col] * 100, np.nan)
                risk_df = risk_df.sort_values("ratio_pct", ascending=False)

                def flag(pct):
                    if pd.isna(pct):
                        return "No data"
                    if pct > 90:
                        return "⚠️ High"
                    if pct < 50:
                        return "📦 Low"
                    return "✅ Balanced"

                risk_df["status"] = risk_df["ratio_pct"].apply(flag)
                display_risk = risk_df.reset_index().rename(columns={
                    metric_col: metric_label, secondary_metric_col: secondary_metric_label,
                    "ratio_pct": "Ratio %", "status": "Status",
                })
                st.dataframe(
                    display_risk.style.format({metric_label: "{:,.0f}", secondary_metric_label: "{:,.0f}", "Ratio %": "{:.1f}%"}),
                    width="stretch",
                )

# ---------------------- TAB: DATA EXPLORER ----------------------
with tab_explorer:
    st.markdown("### Filtered, Cleaned Dataset")
    st.caption(f"{len(df):,} rows shown after sidebar filters are applied.")
    search_term = st.text_input("Search (matches any column, case-insensitive)")
    display_df = df.copy()
    if search_term:
        mask = display_df.astype(str).apply(lambda col: col.str.contains(search_term, case=False, na=False)).any(axis=1)
        display_df = display_df[mask]
    st.dataframe(display_df, width="stretch")

    st.markdown("### Download")
    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)
    st.download_button(
        label="⬇️ Download Filtered, Cleaned Dataset (CSV)", data=csv_buffer.getvalue(),
        file_name=f"cleaned_data_{datetime.now().strftime('%Y%m%d_%H%M')}.csv", mime="text/csv",
    )