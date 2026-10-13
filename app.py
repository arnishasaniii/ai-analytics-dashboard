"""
Entry point and page layout. Business logic lives in core/, AI in ai/,
presentation helpers in ui/, exports in reports/. All UI text goes through
ui.i18n.t() so the app works in English and Albanian.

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
from core import auth, profiles  # noqa: E402
from core.analysis import (ColumnConfig, Filters, apply_filters, label_for, ratio_table, run_analysis,  # noqa: E402
                           top_n_with_other)
from core.cleaning import MISSING_TEXT, clean_data  # noqa: E402
from core.detection import existing_date_columns, find_first_match, guess_category_columns, looks_like_fmcg  # noqa: E402
from core.forecast import backtest_mae, holt_winters_forecast, linear_forecast  # noqa: E402
from core.insights import fmt_num  # noqa: E402
from core.loading import SAMPLES, read_sample, read_table  # noqa: E402
from core.metrics import AGGREGATIONS, GRANULARITIES, auto_granularity  # noqa: E402
from reports.excel import build_excel  # noqa: E402
from reports.pdf import ReportData, build_report  # noqa: E402
from ui import charts  # noqa: E402
from ui import components as ui  # noqa: E402
from ui.i18n import fmt_date, insight_text, kpi_label, lang, period_label, t  # noqa: E402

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


def gran_name(g: str) -> str:
    return t(f"gran_{g}")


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
        st.markdown(f"**{t('sign_in')}**")
        st.text_input(t("password"), type="password", on_change=submit, key="password", disabled=locked_for > 0)
        if locked_for > 0:
            st.error(t("too_many", s=locked_for))
        elif state.get("auth_last") == "wrong":
            st.error(t("wrong_password"))
    return False


if not check_password():
    st.stop()


# --------------------------------------------------------------------------- step 1: source

def set_source(file_bytes: bytes, file_name: str, fmcg: bool, label: str, sample: str | None = None):
    state["source"] = {"bytes": file_bytes, "name": file_name, "label": label, "sample": sample,
                       "id": hashlib.sha1(file_bytes).hexdigest()[:12]}
    state["fmcg_mode"] = fmcg
    state.pop("cfg", None)
    state.pop("chat_history", None)


def source_label(src: dict) -> str:
    if src.get("sample"):
        return f"{t(f'sample_{src['sample']}_title')} ({t('sample_suffix')})"
    return src["label"]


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
        ui.section_header(t("upload_title"), t("upload_sub"))
        st.file_uploader(t("upload_label"), type=["csv", "xlsx"], key="uploader",
                         on_change=on_upload, label_visibility="collapsed")
    ui.section_header(t("try_sample"))
    cols = st.columns(len(SAMPLES))
    for col, sample in zip(cols, SAMPLES.values()):
        with col, st.container(border=True):
            st.markdown(f"**{t(f'sample_{sample.key}_title')}**")
            st.caption(t(f"sample_{sample.key}_desc"))
            if st.button(t("open_demo"), key=f"sample_{sample.key}", icon=":material/play_arrow:"):
                data, name = read_sample(sample.key)
                set_source(data, name, fmcg=sample.fmcg, label=sample.title, sample=sample.key)
                st.rerun()


if "source" not in state:
    landing()
    st.stop()

source = state["source"]
source_name = source_label(source)


# --------------------------------------------------------------------------- sidebar: data settings

with st.sidebar:
    st.header(t("side_data"))
    st.caption(source_name)
    fmcg_mode = st.toggle(t("fmcg_toggle"), key="fmcg_mode", help=t("fmcg_help"))
    if st.button(t("start_over"), icon=":material/restart_alt:", width="stretch"):
        for k in ("source", "cfg", "chat_history"):
            state.pop(k, None)
        st.rerun()

try:
    with st.spinner(t("reading")):
        df_full, cleaning_report = load_and_clean(source["bytes"], source["name"], fmcg_mode)
except Exception as e:
    st.error(t("read_error", err=f"{type(e).__name__}: {e}"))
    st.stop()

if df_full.empty:
    st.error(t("no_usable_rows"))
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
    fmt = lambda c: t("none_option") if c == NONE else label_for(c)  # noqa: E731

    with st.container(border=True):
        ui.section_header(t("confirm_title"), t("confirm_sub"))
        c1, c2, c3 = st.columns(3)
        date_opts = [NONE] + date_cols
        metric_opts = numeric_cols or [NONE]
        cat_opts = [NONE] + text_cols
        date_pick = c1.selectbox(t("date_col"), date_opts, index=opt_index(date_opts, current.date_col), format_func=fmt)
        metric_pick = c2.selectbox(t("main_metric"), metric_opts, index=opt_index(metric_opts, current.metric_col),
                                   format_func=fmt)
        cat_pick = c3.selectbox(t("main_group"), cat_opts, index=opt_index(cat_opts, current.category_col),
                                format_func=fmt)

        with st.expander(t("optional")):
            a1, a2, a3 = st.columns(3)
            sec_opts = [NONE] + [c for c in numeric_cols if c != metric_pick]
            seg_opts = [NONE] + [c for c in text_cols if c != cat_pick]
            sec_pick = a1.selectbox(t("secondary_metric"), sec_opts, index=opt_index(sec_opts, current.secondary_col),
                                    format_func=fmt, help=t("secondary_metric_help"))
            seg_pick = a2.selectbox(t("secondary_group"), seg_opts, index=opt_index(seg_opts, current.segment_col),
                                    format_func=fmt, help=t("secondary_group_help"))
            agg = a3.segmented_control(t("combine"), list(AGGREGATIONS), default=current.agg, required=True,
                                       format_func=lambda a: t(f"agg_{a}"), help=t("combine_help"))

        with st.expander(t("dq_expander"), icon=":material/fact_check:"):
            render_data_quality()

        with st.expander(t("import_mapping"), icon=":material/file_open:"):
            imported = st.file_uploader("JSON", type=["json"], key="profile_import", label_visibility="collapsed")
            if imported is not None:
                cfg_in = profiles.import_json(imported.getvalue().decode("utf-8", "replace"), df_full.columns)
                if cfg_in:
                    apply_config(cfg_in, remember=False)
                    st.rerun()
                st.error(t("mapping_mismatch"))

        remember = st.checkbox(t("remember"), value=True, help=t("remember_help"))
        if st.button(t("build"), type="primary", icon=":material/arrow_forward:", key="build_dashboard"):
            apply_config(asdict(ColumnConfig(date_col=none_if(date_pick), metric_col=none_if(metric_pick),
                                             category_col=none_if(cat_pick), segment_col=none_if(seg_pick),
                                             secondary_col=none_if(sec_pick), agg=agg or "sum")),
                         remember=remember)
            st.rerun()


def apply_config(config: dict, remember: bool, profile_name: str | None = None):
    state["cfg"] = config
    state["cfg_source"] = (source["id"], fmcg_mode)
    state.pop("cfg_draft", None)
    state.pop("skip_profile", None)
    state["profile_name"] = profile_name
    if remember:
        try:
            profiles.save(layout_sig, config, name=source["label"])
            state["profile_name"] = source["label"]
        except OSError:
            st.toast(t("save_failed"), icon=":material/warning:")


def render_data_quality():
    r = cleaning_report
    st.markdown(
        "- " + t("dq_rows", rin=f"{r.rows_in:,}", rout=f"{r.rows_out:,}", dups=f"{r.duplicates_removed:,}",
                 empty=f"{r.empty_rows_dropped:,}") + "\n"
        "- " + t("dq_cols", cin=r.cols_in, cout=r.cols_out)
        + (t("dq_cols_dropped", cols=", ".join(r.empty_columns_dropped)) if r.empty_columns_dropped else "")
    )
    if r.date_columns_converted:
        st.markdown("- " + t("dq_dates") + ", ".join(f"`{c}`" for c in r.date_columns_converted))
        for col, bad in r.unparseable_dates.items():
            st.caption(t("dq_bad_dates", col=col, examples=", ".join(bad)))
    if r.numeric_columns_converted:
        st.markdown("- " + t("dq_numbers") + ", ".join(f"`{c}`" for c in r.numeric_columns_converted))
    if r.alias_renames:
        st.markdown("- " + t("dq_renamed") + ", ".join(f"`{o}` → `{n}`" for o, n in r.alias_renames.items()))
    if r.missing_by_column:
        st.markdown("- " + t("dq_missing", missing=MISSING_TEXT))
        missing = pd.DataFrame({t("col_column"): list(r.missing_by_column),
                                t("col_missing"): list(r.missing_by_column.values())})
        missing[t("col_share")] = (missing[t("col_missing")] / max(r.rows_out, 1) * 100).round(1).astype(str) + "%"
        st.dataframe(missing, hide_index=True, width="content")
    else:
        st.markdown("- " + t("dq_missing_none"))


layout_sig = profiles.signature(df_full.columns, fmcg_mode)


def config_is_current() -> bool:
    c = state.get("cfg")
    return bool(c) and state.get("cfg_source") == (source["id"], fmcg_mode) and all(
        not v or v in df_full.columns for k, v in c.items() if k != "agg")


if not config_is_current() and not state.get("skip_profile"):
    saved = profiles.load(layout_sig, df_full.columns)
    if saved:
        apply_config(saved["config"], remember=False, profile_name=saved["name"] or t("saved_mapping"))
        st.toast(t("profile_applied"), icon=":material/bookmark:")

if not config_is_current():
    confirm_columns()
    st.stop()
cfg = ColumnConfig(**state["cfg"])


# --------------------------------------------------------------------------- sidebar: filters + AI

labels = cfg.labels()
TOP_N_OPTIONS = ["all", "5", "10", "20"]
MANY_VALUES = 15


def top_label(option: str) -> str:
    return t("top_all") if option == "all" else t("top_n", n=option)


def category_filter(col: str, label: str, key: str):
    """Empty selection means 'all'. Long lists also get a Top-N shortcut."""
    values = sorted(df_full[col].astype(str).unique().tolist())
    selected = st.multiselect(label, values, key=f"flt_{key}", placeholder=t("all_of", label=label.lower()))
    if len(values) > MANY_VALUES and cfg.metric_col:
        top = st.segmented_control(t("show_top", label=label), TOP_N_OPTIONS, format_func=top_label,
                                   key=f"top_{key}", default="all")
        if top and top != "all" and not selected:
            ranked = df_full.groupby(col)[cfg.metric_col].sum().sort_values(ascending=False)
            return tuple(ranked.index[:int(top)].astype(str))
    return tuple(selected) if selected else None


with st.sidebar:
    st.header(t("filters"))
    date_range = None
    granularity = "week"
    dmin = dmax = None
    if cfg.date_col and df_full[cfg.date_col].notna().any():
        dmin, dmax = df_full[cfg.date_col].min().date(), df_full[cfg.date_col].max().date()
        picked = st.date_input(t("date_range"), value=(dmin, dmax), min_value=dmin, max_value=dmax, key="flt_dates")
        if isinstance(picked, tuple) and len(picked) == 2 and picked != (dmin, dmax):
            date_range = picked
        default_gran = auto_granularity(df_full[cfg.date_col])
        granularity = st.segmented_control(
            t("compare_by"), list(GRANULARITIES), default=default_gran, required=True,
            format_func=lambda g: t(f"gran_title_{g}"), key="granularity", help=t("compare_help"),
        ) or default_gran
    cat_filter = category_filter(cfg.category_col, labels.category, "cat") if cfg.category_col else None
    seg_filter = category_filter(cfg.segment_col, labels.segment, "seg") if cfg.segment_col else None
    if st.button(t("edit_mapping"), icon=":material/tune:", width="stretch"):
        state["cfg_draft"] = asdict(cfg)
        state["skip_profile"] = True
        state.pop("cfg", None)
        st.rerun()
    if state.get("profile_name"):
        st.caption(t("mapping_in_use", name=state["profile_name"]))
        with st.container(horizontal=True):
            st.download_button(t("export"), data=profiles.export_json(asdict(cfg), df_full.columns, fmcg_mode,
                                                                      state["profile_name"]),
                               file_name="column_mapping.json", mime="application/json", on_click="ignore",
                               icon=":material/download:", type="tertiary")
            if st.button(t("forget"), icon=":material/bookmark_remove:", type="tertiary"):
                profiles.delete(layout_sig)
                state["profile_name"] = None
                st.rerun()

    st.header(t("ai_header"))
    ai_disabled_by_admin = str(get_secret("DISABLE_AI", "")).lower() in {"1", "true", "yes"}
    ai_enabled, share_values, groq_api_key, groq_model = False, False, "", groq_client.MODELS[0]
    if ai_disabled_by_admin:
        st.caption(t("ai_disabled_admin"))
    else:
        ai_enabled = st.toggle(t("ai_toggle"), value=True, key="ai_enabled", help=t("ai_toggle_help"))
        if ai_enabled:
            server_key = get_secret("GROQ_API_KEY")
            if server_key:
                # used server-side only, never rendered into the page
                groq_api_key = server_key
                st.badge(t("ai_enabled"), icon=":material/check_circle:", color="green")
            else:
                groq_api_key = st.text_input(t("groq_key"), type="password", key="user_groq_key",
                                             help=t("groq_key_help"))
            groq_model = st.selectbox(t("model"), groq_client.MODELS, key="groq_model", help=t("model_help"))
            share_values = st.toggle(t("share_values"), value=False, key="share_values", help=t("share_help"))
        with st.expander(t("privacy_title"), icon=":material/shield:"):
            st.markdown(t("privacy_body"))

filters = Filters(date_range=date_range, categories=cat_filter, segments=seg_filter)
df, analysis = analyse(df_full, cfg, filters, granularity)


# --------------------------------------------------------------------------- step 3: dashboard

span_text = None
if analysis and analysis.date_span:
    span_text = f"{fmt_date(analysis.date_span[0])} – {fmt_date(analysis.date_span[1])}"
ui.brand_header(right_caption=" · ".join(
    x for x in [source_name, span_text, t("rows_of", n=f"{len(df):,}", total=f"{len(df_full):,}")] if x))

if analysis is None:
    ui.empty_state(t("no_rows_title"), t("no_rows_body"), icon="filter_alt_off")
    st.stop()


def reset_widget(key, value):
    state[key] = value


def active_filter_chips():
    chips = []
    if date_range:
        chips.append((f"{fmt_date(date_range[0])} – {fmt_date(date_range[1])}", "flt_dates", (dmin, dmax)))
    for key, col_label in (("cat", labels.category), ("seg", labels.segment)):
        picked = state.get(f"flt_{key}") or []
        if picked:
            shown = ", ".join(picked[:2]) + (f" +{len(picked) - 2}" if len(picked) > 2 else "")
            chips.append((f"{col_label}: {shown}", f"flt_{key}", []))
        elif state.get(f"top_{key}") not in (None, "all"):
            chips.append((f"{col_label}: {top_label(state[f'top_{key}'])}", f"top_{key}", "all"))
    return chips


chips = active_filter_chips()
if chips:
    with st.container(horizontal=True, key="filter_chips", vertical_alignment="center"):
        for text, key, reset in chips:
            st.button(text, key=f"chip_{key}", icon=":material/close:", icon_position="right",
                      on_click=reset_widget, args=(key, reset), help=t("remove_filter"))
        if len(chips) > 1:
            st.button(t("clear_all"), key="chip_clear_all", type="tertiary",
                      on_click=lambda: [reset_widget(k, v) for _, k, v in chips])

tab_names = [("overview", f":material/dashboard: {t('tab_overview')}"), ("ask", f":material/forum: {t('tab_ask')}")]
if cfg.category_col:
    tab_names.append(("category", f":material/bar_chart: {labels.category}"))
if cfg.segment_col:
    tab_names.append(("segment", f":material/donut_small: {labels.segment}"))
if cfg.date_col and cfg.metric_col:
    tab_names.append(("trends", f":material/show_chart: {t('tab_trends')}"))
if cfg.secondary_col:
    tab_names.append(("secondary", f":material/inventory_2: {labels.secondary}"))
tab_names.append(("data", f":material/table_view: {t('tab_data')}"))
tabs = dict(zip([k for k, _ in tab_names], st.tabs([v for _, v in tab_names], key=f"main_tabs_{lang()}",
                                                    on_change="rerun")))


@st.cache_data(show_spinner=False, max_entries=16)
def forecasts(history: pd.Series, gran: str):
    lin = linear_forecast(history, periods_ahead=4)
    try:
        hw = holt_winters_forecast(history, gran, periods_ahead=4)
        scores = backtest_mae(history, gran)
    except Exception:          # statsmodels can fail to converge on odd series
        hw, scores = None, {}
    return lin, hw, scores


def best_forecast(lin, hw, scores):
    if hw is not None and scores.get(hw.method, float("inf")) < scores.get(lin.method if lin else "", float("inf")):
        return hw
    return lin


def comparison_caption() -> str | None:
    c = analysis.comparison
    if c is None:
        return None
    text = t("cmp_caption", current=period_label(c.current_start, granularity),
             previous=period_label(c.previous_start, granularity))
    if c.excluded_partial is not None:
        partial = period_label(c.excluded_partial, granularity)
        text += t("cmp_partial", partial=partial[:1].upper() + partial[1:])
    return text


def localized_insights() -> list:
    tags = {"opportunity": t("tag_opportunity"), "risk": t("tag_risk"), "info": t("tag_info")}
    return [(i.kind, tags[i.kind], i.headline, insight_text(i, labels, granularity)) for i in analysis.insights]


def build_pdf() -> bytes:
    ps = analysis.period_series
    fc = best_forecast(*forecasts(ps.complete, granularity)) if ps is not None else None
    data = ReportData(
        title=t("report_title"), app_name=theme.APP_NAME, source_label=source_name, date_span=span_text,
        filters=[text for text, _, _ in chips],
        kpis=[(kpi_label(k, labels, cfg.agg), k.display, k.delta_pct, k.higher_is_better) for k in analysis.kpis],
        insights=localized_insights(),
        trend=ps.values if ps is not None else None, trend_label=labels.metric,
        partial_last=bool(ps and ps.partial_last), forecast=fc,
        forecast_history=ps.complete if ps is not None else None,
        forecast_label=t("ch_forecast", method=t("m_" + fc.method)) if fc is not None else "",
        generated=f"{fmt_date(datetime.now())} {datetime.now():%H:%M}",
        categories=top_n_with_other(analysis.category_table, 10) if analysis.category_table is not None else None,
        category_label=labels.category.lower(),
        labels={"kpis": t("pdf_kpis"), "findings": t("pdf_findings"), "filters": t("pdf_filters"),
                "no_filters": t("pdf_no_filters"), "generated": t("pdf_generated"), "page": t("pdf_page"),
                "of": t("pdf_of"), "trend": t("pdf_trend"), "top": t("pdf_top"), "forecast": t("pdf_forecast"),
                "incomplete": t("ch_incomplete")},
    )
    pdf, warnings = build_report(data)
    state["pdf_warnings"] = warnings
    return pdf


def build_xlsx() -> bytes:
    r = cleaning_report
    none = t("none_word")
    quality = {
        t("dq_rows_in"): r.rows_in, t("dq_rows_kept"): r.rows_out, t("dq_dups"): r.duplicates_removed,
        t("dq_empty_rows"): r.empty_rows_dropped,
        t("dq_empty_cols"): ", ".join(r.empty_columns_dropped) or none,
        t("dq_to_dates"): ", ".join(r.date_columns_converted) or none,
        t("dq_to_numbers"): ", ".join(r.numeric_columns_converted) or none,
        t("dq_aliases"): ", ".join(f"{o} → {n}" for o, n in r.alias_renames.items()) or none,
        **{t("dq_missing_col", col=c): n for c, n in r.missing_by_column.items()},
    }
    return build_excel(
        app_name=theme.APP_NAME, title=t("report_title"), source_label=source_name, date_span=span_text,
        filters=[text for text, _, _ in chips],
        kpis=[(kpi_label(k, labels, cfg.agg), k.display, k.value, k.delta_pct) for k in analysis.kpis],
        insights=localized_insights(), data=df, quality=quality,
        generated=f"{fmt_date(datetime.now())} {datetime.now():%H:%M}",
        labels={"summary": t("xl_summary"), "findings": t("xl_findings"), "data": t("xl_data"),
                "quality": t("xl_quality"), "generated": t("pdf_generated"), "source": t("xl_source"),
                "period": t("xl_period"), "filters": t("pdf_filters"), "none": t("pdf_no_filters"),
                "metric": t("xl_metric"), "value": t("xl_value"), "change": t("xl_change"), "type": t("xl_type"),
                "key_number": t("xl_key_number"), "finding": t("xl_finding"), "item": t("xl_item")},
    )


def export_buttons(key: str):
    stamp = f"{datetime.now():%Y%m%d_%H%M}"
    with st.container(horizontal=True):
        st.download_button(t("export_pdf"), data=build_pdf, on_click="ignore", file_name=f"report_{stamp}.pdf",
                           mime="application/pdf", icon=":material/picture_as_pdf:", key=f"pdf_{key}")
        st.download_button(t("export_xlsx"), data=build_xlsx, on_click="ignore", file_name=f"report_{stamp}.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           icon=":material/table:", key=f"xlsx_{key}")
        st.download_button(t("export_csv"), data=lambda: df.to_csv(index=False).encode("utf-8"),
                           on_click="ignore", file_name=f"cleaned_data_{stamp}.csv", mime="text/csv",
                           icon=":material/download:", key=f"csv_{key}")


# ---- overview
if tabs["overview"].open:
    with tabs["overview"]:
        ui.kpi_row(analysis.kpis, labels, cfg.agg)
        if (cap := comparison_caption()):
            st.caption(cap)

        ui.section_header(t("findings"), t("findings_sub"))
        ui.insight_grid(analysis.insights, labels, granularity)

        left, right = st.columns([3, 2])
        with left, st.container(border=True):
            ui.section_header(t("over_time", metric=labels.metric), t("per_gran", gran=gran_name(granularity)))
            ps = analysis.period_series
            if ps is not None and len(ps.values) > 1:
                ui.chart(charts.trend(ps.values, labels.metric, partial_last=ps.partial_last,
                                      anomalies=analysis.anomalies, height=320))
            else:
                st.caption(t("need_trend"))
        with right, st.container(border=True):
            ui.section_header(t("top_of", category=labels.category.lower()), t("by_of", metric=labels.metric.lower()))
            if analysis.category_table is not None:
                ui.chart(charts.category_bars(analysis.category_table, labels.metric, top_n=8))
            else:
                st.caption(t("need_group"))

        export_buttons("overview")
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
                    with st.expander(t("show_calc"), icon=":material/function:"):
                        for i, step in enumerate(turn.get("steps", []), 1):
                            st.markdown(f"{i}. {step}")
                        if isinstance(result, (pd.DataFrame, pd.Series)):
                            ui.show_table(result)
                        else:
                            st.write(result)
                with st.popover(t("copy"), icon=":material/content_copy:"):
                    st.caption(t("copy_hint"))
                    copy_text = answer.replace("**", "")
                    if isinstance(result, (pd.DataFrame, pd.Series)):
                        copy_text += "\n\n" + groq_client.summarize_result(result, max_rows=50)
                    st.code(copy_text, language=None, wrap_lines=True)


def suggested_questions() -> list:
    m, c, s = labels.metric.lower(), labels.category.lower(), labels.segment.lower()
    qs = []
    if cfg.category_col and cfg.metric_col:
        qs.append(t("sugg_top5", category=c, metric=m))
    if cfg.date_col and cfg.metric_col:
        qs.append(t("sugg_month", metric=labels.metric))
    if cfg.segment_col and cfg.metric_col:
        qs.append(t("sugg_avg_seg", metric=m, segment=s))
    if cfg.category_col and cfg.metric_col and cfg.agg == "sum":
        qs.append(t("sugg_share", metric=m, category=c))
    if cfg.category_col:
        qs.append(t("sugg_count", category=c))
    return qs[:4]


def queue_suggestion():
    state["pending_question"] = state.get("ask_suggestion")
    state["ask_suggestion"] = None


if tabs["ask"].open:
    with tabs["ask"]:
        ui.section_header(t("ask_title"), t("ask_sub"))
        if not ai_enabled:
            st.info(t("ai_off"))
        elif not groq_api_key:
            st.warning(t("need_key"))
        else:
            history = state.setdefault("chat_history", [])
            st.pills("Suggestions", suggested_questions(), key="ask_suggestion",
                     on_change=queue_suggestion, label_visibility="collapsed")
            for i, turn in enumerate(history):
                render_ai_turn(turn, i)
            question = st.chat_input(t("chat_placeholder")) or state.pop("pending_question", None)
            if question:
                with st.spinner(t("analysing")):
                    outcome = groq_client.answer_question(question, df, groq_api_key, groq_model,
                                                          share_values=share_values, lang=lang())
                render_ai_turn(outcome, len(history))
                history.append(outcome)
            if history and st.button(t("clear_chat"), icon=":material/delete_sweep:"):
                state["chat_history"] = []
                st.rerun()


# ---- category
if "category" in tabs and tabs["category"].open:
    with tabs["category"]:
        if not cfg.metric_col:
            st.warning(t("need_metric"))
        else:
            left, right = st.columns([3, 2])
            with left, st.container(border=True):
                ui.section_header(t("metric_by", metric=labels.metric, category=labels.category.lower()))
                ui.chart(charts.category_bars(analysis.category_table, labels.metric, top_n=12))
            with right, st.container(border=True):
                ui.section_header(t("share_total"))
                if cfg.agg == "sum":
                    ui.chart(charts.share(analysis.category_table))
                else:
                    st.caption(t("shares_sum_only"))
            with st.container(border=True):
                ui.section_header(t("growth_title"), t("growth_sub"))
                g = analysis.growth_table
                if g is not None:
                    first, second, change = t("first_half"), t("second_half"), t("change_pct")
                    st.dataframe(
                        g.rename(columns={"earlier_period": first, "later_period": second, "change_pct": change}),
                        width="stretch",
                        column_config={first: st.column_config.NumberColumn(format="compact"),
                                       second: st.column_config.NumberColumn(format="compact"),
                                       change: st.column_config.NumberColumn(format="%+.1f%%")},
                    )
                else:
                    st.caption(t("need_two_dates"))
            if cfg.secondary_col:
                with st.container(border=True):
                    ui.section_header(t("metric_vs", metric=labels.metric, secondary=labels.secondary.lower()))
                    sc = df.groupby(cfg.category_col)[[cfg.metric_col, cfg.secondary_col]].sum().reset_index()
                    ui.chart(charts.scatter_labeled(sc, cfg.metric_col, cfg.secondary_col, cfg.category_col,
                                                    labels.metric, labels.secondary))


# ---- segment
if "segment" in tabs and tabs["segment"].open:
    with tabs["segment"]:
        if not cfg.metric_col:
            st.warning(t("need_metric_seg"))
        else:
            seg = df.groupby(cfg.segment_col)[cfg.metric_col].agg(["sum", "mean", "count"])
            left, right = st.columns(2)
            with left, st.container(border=True):
                ui.section_header(t("total_of", metric=labels.metric), t("by_of", metric=labels.segment.lower()))
                ui.chart(charts.category_bars(seg["sum"], labels.metric, top_n=10))
            with right, st.container(border=True):
                ui.section_header(t("avg_per_record", metric=labels.metric), t("by_of", metric=labels.segment.lower()))
                ui.chart(charts.simple_bars(seg["mean"].head(20), t("average")))
            if cfg.category_col:
                with st.container(border=True):
                    ui.section_header(f"{labels.category} × {labels.segment.lower()}")
                    top_cats = analysis.category_table.index[:15]
                    pivot = df[df[cfg.category_col].isin(top_cats)].pivot_table(
                        index=cfg.category_col, columns=cfg.segment_col, values=cfg.metric_col,
                        aggfunc=cfg.agg, fill_value=0)
                    ui.chart(charts.heatmap(pivot))
            with st.container(border=True):
                ui.section_header(t("summary"))
                total, average, records = t("total"), t("average"), t("records")
                st.dataframe(seg.rename(columns={"sum": total, "mean": average, "count": records})
                             .sort_values(total, ascending=False), width="stretch",
                             column_config={total: st.column_config.NumberColumn(format="compact"),
                                            average: st.column_config.NumberColumn(format="%.1f")})


# ---- trends
if "trends" in tabs and tabs["trends"].open:
    with tabs["trends"]:
        ps = analysis.period_series
        if ps is None or len(ps.values) < 2:
            st.info(t("not_enough_dates", gran=gran_name(granularity)))
        else:
            with st.container(border=True):
                n_anom = 0 if analysis.anomalies is None else len(analysis.anomalies)
                ui.section_header(t("metric_per_gran", metric=labels.metric, gran=gran_name(granularity)),
                                  t("moving_avg_sub") + (t("unusual_marked", n=n_anom) if n_anom else ""))
                ui.chart(charts.trend(ps.values, labels.metric, moving_avg=4, partial_last=ps.partial_last,
                                      anomalies=analysis.anomalies))
            with st.container(border=True):
                ui.section_header(t("fc_title"), t("fc_sub"))
                lin, hw, scores = forecasts(ps.complete, granularity)
                if lin is None:
                    st.caption(t("fc_need", gran=gran_name(granularity)))
                else:
                    options = {lin.method: lin}
                    if hw is not None:
                        options[hw.method] = hw
                    default = best_forecast(lin, hw, scores).method
                    picked = st.segmented_control(t("model"), list(options), default=default, key="fc_model",
                                                  required=True, format_func=lambda m: t("m_" + m),
                                                  label_visibility="collapsed") or default
                    fc = options.get(picked, options[default])
                    ui.chart(charts.trend(ps.complete, labels.metric, forecast=fc))
                    notes = [t("fc_direction", d=t(f"dir_{fc.direction}")),
                             t("band_hw") if fc.method.startswith("Holt") else t("band_lin")]
                    if len(scores) == 2:
                        ranked = sorted(scores.items(), key=lambda kv: kv[1])
                        notes.append(t("backtest", best=t("m_" + ranked[0][0]), a=fmt_num(ranked[0][1]),
                                       b=fmt_num(ranked[1][1])))
                    elif hw is None:
                        notes.append(t("hw_needs"))
                    notes.append(t("fc_disclaimer"))
                    st.caption(" ".join(notes))
            if cfg.category_col:
                with st.container(border=True):
                    ui.section_header(t("by_cat_time", metric=labels.metric, category=labels.category.lower()),
                                      t("top7_sub"))
                    bucket = df[cfg.date_col].dt.to_period(GRANULARITIES[granularity]).dt.start_time
                    multi = df.assign(**{cfg.date_col: bucket}).dropna(subset=[cfg.date_col])
                    ui.chart(charts.lines_by_category(multi, cfg.date_col, cfg.category_col, cfg.metric_col))


# ---- secondary
if "secondary" in tabs and tabs["secondary"].open:
    with tabs["secondary"]:
        rt = ratio_table(df, cfg)
        if rt is None:
            st.info(t("sec_need"))
        else:
            left, right = st.columns(2)
            with left, st.container(border=True):
                ui.section_header(t("sec_by", secondary=labels.secondary, category=labels.category.lower()))
                ui.chart(charts.category_bars(rt[cfg.secondary_col], labels.secondary, top_n=12))
            with right, st.container(border=True):
                ui.section_header(f"{labels.metric} ÷ {labels.secondary.lower()}", t("ratio_sub"))
                ui.chart(charts.simple_bars(rt["ratio_pct"].dropna().head(20), t("ratio_pct")))

            def status(p):
                if pd.isna(p):
                    return t("st_none")
                return t("st_high") if p > 90 else t("st_low") if p < 50 else t("st_balanced")

            with st.container(border=True):
                ui.section_header(t("ratio_table"))
                ratio_col = t("ratio_pct")
                st.dataframe(rt.assign(**{t("status"): rt["ratio_pct"].map(status)})
                             .rename(columns={cfg.metric_col: labels.metric, cfg.secondary_col: labels.secondary,
                                              "ratio_pct": ratio_col}),
                             width="stretch",
                             column_config={labels.metric: st.column_config.NumberColumn(format="compact"),
                                            labels.secondary: st.column_config.NumberColumn(format="compact"),
                                            ratio_col: st.column_config.NumberColumn(format="%.1f%%")})


# ---- data
if tabs["data"].open:
    with tabs["data"]:
        with st.container(border=True):
            ui.section_header(t("cleaned_data"), t("rows_after", n=f"{len(df):,}"))
            search = st.text_input(t("search"), placeholder=t("search_ph"), label_visibility="collapsed")
            view = df
            if search:
                mask = df.astype(str).apply(lambda c: c.str.contains(search, case=False, na=False, regex=False)).any(axis=1)
                view = df[mask]
            st.dataframe(view, width="stretch", hide_index=True)
            export_buttons("data")
        with st.container(border=True):
            ui.section_header(t("dq_title"), t("dq_sub"))
            render_data_quality()
