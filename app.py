"""
TesseraAnalysis: entry point and page layout.

Business logic lives in core/, AI in ai/, presentation in ui/, exports in
reports/. All UI text goes through ui.i18n.t() (English; Albanian strings are kept but switched off).

    streamlit run app.py
"""

from __future__ import annotations

import hashlib
import hmac
import uuid
from dataclasses import asdict
from pathlib import Path
from datetime import datetime

import pandas as pd
import streamlit as st

from ui import theme

st.set_page_config(page_title=f"{theme.APP_NAME} · free data analysis", page_icon=":material/grid_view:",
                   layout="wide", initial_sidebar_state="auto")

from ai import groq_client  # noqa: E402
from core import alerts, commerce, privacy, profiles, saved, share  # noqa: E402
from core.monitoring import init_monitoring  # noqa: E402
from core.operations import looks_like_stock  # noqa: E402
from core.saas import detect_subscription_columns  # noqa: E402
from core.advanced import detect_marketing_columns, guess_order_column, looks_like_budget  # noqa: E402
from core.analysis import (ColumnConfig, Filters, apply_filters, label_for, ratio_table, run_analysis,  # noqa: E402
                           top_n_with_other)
from core.cleaning import MISSING_TEXT, clean_data  # noqa: E402
from core.detection import (existing_date_columns, find_first_match, guess_category_columns,  # noqa: E402
                            guess_entity_column, guess_quantity_column, looks_like_fmcg)
from core.forecast import choose_forecast  # noqa: E402
from core.insights import fmt_num  # noqa: E402
from core.loading import (ALL_SHEETS, SAMPLES, LoadError, fetch_google_sheet, is_excel, list_sheets, read_sample,  # noqa: E402
                          read_table)
from core.metrics import AGGREGATIONS, GRANULARITIES, auto_granularity  # noqa: E402
from core.templates import match_template, prepare_export_report  # noqa: E402
from core.transform import TransformError, apply_ops, rename_map  # noqa: E402
from core.analytics import GoatCounter  # noqa: E402
from core.health import check as health_check  # noqa: E402
from core.insights import by_importance  # noqa: E402
from core.usage import UsageTracker, visitor_id  # noqa: E402
from reports.excel import build_excel, safe_csv_bytes  # noqa: E402
from reports.pdf import ReportData, build_report  # noqa: E402
from reports.slides import build_deck  # noqa: E402
from ui import charts, commands, recent, views, views_biz, views_plus  # noqa: E402
from ui import reconcile as reconcile_ui  # noqa: E402
from core.business import goal_status, holiday_outlook, holidays_between  # noqa: E402
from ui import components as ui  # noqa: E402
from ui.i18n import (alert_message, alert_rule_text, brief_sentences, fmt_date, insight_text,  # noqa: E402
                     kpi_label, lang, period_label, sample_questions, t)

theme.register_plotly_template()
theme.inject_css()
state = st.session_state
NONE = "(none)"
REPO_URL = "https://github.com/arnishasaniii/ai-analytics-dashboard"
GUIDE_URL = "https://arnishasaniii.github.io/ai-analytics-dashboard/guide.html"
DIGEST_DOCS = f"{REPO_URL}#weekly-email-digest"


# --------------------------------------------------------------------------- helpers

def get_secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


@st.cache_resource
def usage_tracker() -> UsageTracker:
    goat = GoatCounter.from_secrets(get_secret("GOATCOUNTER_CODE"), get_secret("GOATCOUNTER_TOKEN"))
    return UsageTracker(per_visitor=int(get_secret("AI_DAILY_LIMIT_PER_VISITOR", 20)),
                        global_cap=int(get_secret("AI_DAILY_LIMIT_TOTAL", 600)),
                        on_event=goat.send if goat else None)


def current_visitor() -> str:
    if "visitor" not in state:
        try:
            headers, ip = dict(st.context.headers), st.context.ip_address
        except Exception:
            headers, ip = {}, None
        state["visitor"] = visitor_id(headers, ip, uuid.uuid4().hex,
                                      salt=str(get_secret("USAGE_SALT", "tessera")))
        usage_tracker().event("visit", state["visitor"])
    return state["visitor"]


@st.cache_data(show_spinner=False, max_entries=4, ttl="1h")
def load_and_clean(file_bytes: bytes, file_name: str, fmcg_mode: bool, sheet: str | None):
    raw = read_table(file_bytes, file_name, sheet=sheet)
    df, report = clean_data(raw, fmcg_mode=fmcg_mode)
    df, prep = prepare_export_report(df)
    return df, report, prep


@st.cache_data(show_spinner=False, max_entries=16, ttl="30m")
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


def load_error_message(e: Exception) -> str:
    if isinstance(e, LoadError):
        params = {k: (f"{v:,}" if isinstance(v, int) else v) for k, v in e.params.items()}
        return t(f"err_{e.code}", **params)
    return t("read_error", err=type(e).__name__)


def page_footer():
    ui.footer(get_secret("FEEDBACK_URL") or f"{REPO_URL}/issues/new", REPO_URL, GUIDE_URL)
    admin_view()


def admin_view():
    """Usage numbers for the owner: open the app with ?admin=<ADMIN_TOKEN secret>."""
    token = get_secret("ADMIN_TOKEN")
    given = st.query_params.get("admin")
    if token and given and hmac.compare_digest(str(given), str(token)):
        with st.expander(t("admin_title"), icon=":material/monitoring:"):
            st.dataframe(pd.DataFrame(usage_tracker().stats()).fillna(0), hide_index=True, width="stretch")


init_monitoring(get_secret("SENTRY_DSN"))
current_visitor()


def app_url() -> str:
    configured = get_secret("APP_URL")
    if configured:
        return str(configured).rstrip("/")
    try:
        return str(st.context.url).split("?")[0].rstrip("/")
    except Exception:
        return ""


@st.cache_resource(ttl="1h")
def share_owner(token: str) -> str | None:
    return share.token_owner(token)


@st.cache_data(ttl="10m", max_entries=64, show_spinner=False)
def load_shared(gist_id: str) -> dict:
    token = get_secret("GIST_TOKEN")
    return share.load_snapshot(gist_id, token, share_owner(token) if token else None)


def start_over():
    for k in ("source", "cfg", "chat_history", "cfg_draft", "skip_profile", "pending_view"):
        state.pop(k, None)
    st.query_params.pop("view", None)


commands.apply_pending(start_over=start_over)
commands.install()


# --------------------------------------------------------------------------- shared report links (?report=<id>)

if st.query_params.get("report"):
    part = st.query_params.get("only")
    if part in views.EMBED_PARTS:
        # an embedded piece: no header, sidebar or footer, just the one chart or the key figures
        st.html('<style>[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], header '
                '{ display: none !important; } [data-testid="stMainBlockContainer"] { padding: 12px 16px !important; }'
                '</style>')
        try:
            views.shared_part(load_shared(str(st.query_params["report"])), part, app_url() or ".")
        except share.ShareError as e:
            st.error(t(f"share_err_{e.code}"), icon=":material/link_off:")
        st.stop()
    ui.brand_header()
    try:
        views.shared_report(load_shared(str(st.query_params["report"])), app_url() or ".")
        usage_tracker().event("shared_view", current_visitor())
    except share.ShareError as e:
        st.error(t(f"share_err_{e.code}"), icon=":material/link_off:")
        st.link_button(t("shared_cta"), app_url() or ".", icon=":material/arrow_forward:")
    page_footer()
    st.stop()


# --------------------------------------------------------------------------- step 1: source

def set_source(file_bytes: bytes, file_name: str, fmcg: bool, label: str, sample: str | None = None,
               kind: str = "file"):
    sheets = list_sheets(file_bytes, file_name) if is_excel(file_name) else []
    state["source"] = {"bytes": file_bytes, "name": file_name, "label": label, "sample": sample,
                       "id": hashlib.sha1(file_bytes).hexdigest()[:12], "sheets": sheets,
                       "sheet": sheets[0] if len(sheets) == 1 else None}
    state["fmcg_mode"] = fmcg
    for k in ("cfg", "chat_history", "load_error", "ops", "join_files", "sv_show", "alerts"):
        state.pop(k, None)
    usage_tracker().event(kind, current_visitor())


def on_upload():
    f = state.get("uploader")
    if f is None:
        return
    data = f.getvalue()
    try:
        sheets = list_sheets(data, f.name)
        header = read_table(data, f.name, sheet=sheets[0] if sheets else None).columns
    except Exception as e:
        state["load_error"] = load_error_message(e)
        return
    pending = state.get("pending_view")
    set_source(data, f.name, fmcg=pending["fmcg"] if pending else looks_like_fmcg(header), label=f.name)


def load_google_sheet():
    url = state.get("gsheet_url", "")
    try:
        with st.spinner(t("gsheet_loading")):
            data = fetch_google_sheet(url)
            header = read_table(data, "sheet.csv").columns
    except Exception as e:
        state["load_error"] = load_error_message(e)
        return
    state.pop("pending_view", None)
    set_source(data, "google_sheet.csv", fmcg=looks_like_fmcg(header), label="Google Sheet", kind="gsheet")
    state["source"]["url"] = url.strip()


def open_saved_view():
    """?view=<token>: load the view's source now; the rest is applied once the data is read."""
    token = st.query_params.get("view")
    if not token or state.get("view_token") == token:
        return
    state["view_token"] = token
    try:
        view = saved.decode_view(str(token))
    except saved.ViewError:
        state["load_error"] = t("sv_bad")
        return
    if "lang" not in st.query_params:
        state["lang"] = view["lang"]
        if view["lang"] != "en":
            st.query_params["lang"] = view["lang"]
    src = view["src"]
    try:
        if src["kind"] == "sample" and src.get("sample") in SAMPLES:
            data, name = read_sample(src["sample"])
            set_source(data, name, fmcg=view["fmcg"], label=src["sample"], sample=src["sample"], kind="saved_view")
        elif src["kind"] == "gsheet":
            with st.spinner(t("gsheet_loading")):
                data = fetch_google_sheet(src["url"])
            set_source(data, "google_sheet.csv", fmcg=view["fmcg"], label=src.get("name") or "Google Sheet",
                       kind="saved_view")
            state["source"]["url"] = src["url"]
        else:
            state.pop("source", None)                # the landing page asks for the file
    except Exception as e:
        state["load_error"] = load_error_message(e)
        return
    state["pending_view"] = view


def open_sample_link():
    """?sample=<key> (from the examples page on the website): open that demo straight away."""
    key = st.query_params.get("sample")
    if not key:
        return
    st.query_params.pop("sample", None)
    if key in SAMPLES and not state.get("source"):
        sample = SAMPLES[key]
        data, name = read_sample(key)
        set_source(data, name, fmcg=sample.fmcg, label=key, sample=key, kind="sample")


def landing():
    ui.brand_header()
    if state.get("load_error"):
        st.error(state.pop("load_error"), icon=":material/error:")
    pending = state.get("pending_view")
    if pending and pending["src"]["kind"] == "file":
        with st.container(border=True):
            st.markdown(t("sv_need_file", name=pending["src"]["name"] or "?"))
            if st.button(t("sv_cancel"), type="tertiary", icon=":material/close:", key="sv_cancel"):
                state.pop("pending_view", None)
                st.rerun()

    # above the fold: the promise on the left, the action on the right
    hero_col, start_col = st.columns([3, 2], gap="medium")
    with hero_col:
        ui.hero()
    with start_col, st.container(border=True, key="hero_start"):
        ui.section_header(t("start_title"), t("upload_sub"))
        up, gs = st.tabs([f":material/upload_file: {t('src_upload')}", f":material/table: {t('src_gsheet')}"])
        with up:
            st.file_uploader(t("upload_label"), type=["csv", "tsv", "txt", "xlsx", "xls"], key="uploader",
                             on_change=on_upload, label_visibility="collapsed")
        with gs:
            with st.form("gsheet_form", border=False):
                st.text_input(t("gsheet_label"), key="gsheet_url",
                              placeholder="https://docs.google.com/spreadsheets/d/…", help=t("gsheet_help"))
                if st.form_submit_button(t("gsheet_button"), icon=":material/download:"):
                    load_google_sheet()
                    st.rerun()

    recent.landing_list()
    ui.section_header(t("samples_title"))
    with st.container(key="sample_grid"):
        for sample in SAMPLES.values():
            with st.container(border=True):
                st.markdown(f"**{t(f'sample_{sample.key}_title')}**")
                st.caption(t(f"sample_{sample.key}_desc"))
                if st.button(t("open_demo"), key=f"sample_{sample.key}", icon=":material/play_arrow:",
                             width="stretch"):
                    state.pop("pending_view", None)
                    data, name = read_sample(sample.key)
                    set_source(data, name, fmcg=sample.fmcg, label=sample.key, sample=sample.key, kind="sample")
                    st.rerun()

    ui.section_header(t("how_title"))
    ui.how_it_works()
    shot = Path(__file__).with_name("docs") / "img" / f"preview_{theme.mode()}.webp"
    if not shot.exists():
        shot = shot.with_name("preview_light.webp")
    if shot.exists():
        st.image(str(shot), caption=t("landing_shot"), width="stretch")
    ui.section_header(t("features_title"))
    ui.feature_grid()
    page_footer()


open_saved_view()
open_sample_link()
if "source" not in state:
    state.pop("_cmd_tabs", None)
    landing()
    st.stop()

source = state["source"]


def source_label(src: dict) -> str:
    if src.get("sample"):
        return f"{t(f'sample_{src['sample']}_title')} ({t('sample_suffix')})"
    sheet = t("sheet_all_short") if src.get("sheet") == ALL_SHEETS else src.get("sheet")
    return src["label"] + (f" · {sheet}" if sheet and len(src.get("sheets", [])) > 1 else "")


# sheet picker for workbooks with several sheets
if source.get("sheets") and source.get("sheet") is None:
    ui.brand_header()
    ui.step_indicator(1)
    with st.container(border=True, width=520):
        picked = st.radio(t("sheet_pick"), source["sheets"] + [ALL_SHEETS], key="sheet_choice",
                          format_func=lambda s: t("sheet_all", n=len(source["sheets"])) if s == ALL_SHEETS else s)
        if st.button(t("continue"), type="primary", icon=":material/arrow_forward:"):
            source["sheet"] = picked
            st.rerun()
    st.stop()

source_name = source_label(source)


# --------------------------------------------------------------------------- sidebar: data settings

with st.sidebar:
    st.header(t("side_data"))
    st.caption(source_name)
    fmcg_mode = st.toggle(t("fmcg_toggle"), key="fmcg_mode", help=t("fmcg_help"))
    st.button(t("start_over"), icon=":material/restart_alt:", width="stretch", on_click=start_over)

try:
    with st.spinner(t("reading")):
        df_full, cleaning_report, prep_report = load_and_clean(source["bytes"], source["name"], fmcg_mode,
                                                               source.get("sheet"))
except Exception as e:
    state["load_error"] = load_error_message(e)
    start_over()
    st.rerun()

if df_full.empty:
    state["load_error"] = t("no_usable_rows")
    start_over()
    st.rerun()

def join_frames() -> dict:
    return {fid: load_and_clean(f["bytes"], f["name"], False, None)[0]
            for fid, f in state.get("join_files", {}).items()}


df_base = df_full
if state.get("pending_view"):
    state["ops"] = list(state["pending_view"]["ops"])
if state.get("ops"):
    try:
        df_full = apply_ops(df_base, state["ops"], join_frames())
    except TransformError:
        state["ops"] = []
        st.toast(t("ops_dropped"), icon=":material/info:")
        df_full = df_base

numeric_cols = [c for c in df_full.columns if pd.api.types.is_numeric_dtype(df_full[c])]
text_cols = [c for c in df_full.columns
             if pd.api.types.is_object_dtype(df_full[c]) or pd.api.types.is_string_dtype(df_full[c])]
date_cols = existing_date_columns(df_full)


# --------------------------------------------------------------------------- step 2: confirm columns

def guess_config() -> ColumnConfig:
    """Auto-guess, then let a recognised export layout (Shopify, Stripe, ads platforms) override it."""
    base = _guess_auto()
    found = match_template(df_full.columns)
    if not found:
        return base
    template, overrides = found
    state["template_name"] = template.name
    state["template_note"] = template.note
    return ColumnConfig(**{**asdict(base), **overrides})


def _guess_auto() -> ColumnConfig:
    ranked = guess_category_columns(df_full, text_cols)
    entity = guess_entity_column(df_full, text_cols)
    order = guess_order_column(df_full, text_cols)
    ranked = [c for c in ranked if c not in (entity, order)]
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
            metric_col=metric, category_col=category,
            segment_col=campaign or next((c for c in ranked if c != category), None),
            secondary_col=stock or (volume if volume != metric else None),
            entity_col=entity, quantity_col=volume if volume and volume != metric else None, order_col=order,
        )
    def first_match(keywords, exclude=()):
        # keyword order is the priority order (revenue beats spend)
        for k in keywords:
            for c in numeric_cols:
                if k in c and c not in exclude:
                    return c
        return None

    metric = first_match(("revenue", "sales", "amount", "actual", "value", "salary", "spend")) \
        or (numeric_cols[0] if numeric_cols else None)
    quantity = guess_quantity_column(df_full, numeric_cols, exclude=(metric,))
    # a secondary metric only makes sense when it's something to compare against
    # a cost per unit is for the profit view, not a total to compare against
    unit_costs = tuple(c for c in numeric_cols if "cost" in c.lower() and ("unit" in c.lower() or "each" in c.lower()))
    secondary = first_match(("budget", "target", "plan", "stock", "inventory", "on_hand", "cost", "spend"),
                            exclude=(metric,) + unit_costs)
    # with a quantity column, the product is the most useful grouping (price/volume/mix works per item)
    product = next((c for k in ("product", "item", "article", "sku") for c in ranked if k in c.lower()), None)
    category = (product if quantity and product else None) or (ranked[0] if ranked else None)

    def mirrors(a, b):
        # one-to-one columns (an SKU code next to its product name) make a useless second breakdown
        pair = df_full[[a, b]].dropna().drop_duplicates()
        return len(pair) == pair[a].nunique() == pair[b].nunique()

    def text_len(c):
        return df_full[c].dropna().astype(str).str.len().mean()
    if category:
        # of two one-to-one columns, group by the readable one ("Espresso Beans 1kg", not "SKU-101")
        twins = [c for c in ranked if c != category and mirrors(category, c)]
        category = max([category, *twins], key=text_len)
    return ColumnConfig(
        date_col=date_cols[0] if date_cols else None,
        metric_col=metric, category_col=category,
        segment_col=next((c for c in ranked if c != category and not (category and mirrors(category, c))), None),
        secondary_col=secondary, entity_col=entity, quantity_col=quantity, order_col=order,
    )


def confirm_columns():
    ui.brand_header()
    ui.step_indicator(2)
    state.pop("template_name", None)
    state.pop("template_note", None)
    current = ColumnConfig(**state["cfg_draft"]) if state.get("cfg_draft") else guess_config()
    fmt = lambda c: t("none_option") if c == NONE else label_for(c)  # noqa: E731
    if state.get("template_name"):
        st.info(t("template_detected", name=state["template_name"])
                + (" " + state["template_note"] if state.get("template_note") else ""),
                icon=":material/auto_awesome:")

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
            b1, b2, b3 = st.columns(3)
            ent_opts = [NONE] + text_cols
            qty_opts = [NONE] + [c for c in numeric_cols if c != metric_pick]
            ent_pick = b1.selectbox(t("entity_col"), ent_opts, index=opt_index(ent_opts, current.entity_col),
                                    format_func=fmt, help=t("entity_help"))
            qty_pick = b2.selectbox(t("quantity_col"), qty_opts, index=opt_index(qty_opts, current.quantity_col),
                                    format_func=fmt, help=t("quantity_help"))
            ord_pick = b3.selectbox(t("order_col"), ent_opts, index=opt_index(ent_opts, current.order_col),
                                    format_func=fmt, help=t("order_help"))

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
                                             secondary_col=none_if(sec_pick), agg=agg or "sum",
                                             entity_col=none_if(ent_pick), quantity_col=none_if(qty_pick),
                                             order_col=none_if(ord_pick))),
                         remember=remember)
            st.rerun()
    page_footer()


def apply_config(config: dict, remember: bool, profile_name: str | None = None):
    state["cfg"] = {k: config.get(k) for k in ColumnConfig.__dataclass_fields__}
    state["cfg"]["agg"] = state["cfg"]["agg"] or "sum"
    state["cfg_source"] = (source["id"], fmcg_mode)
    state.pop("cfg_draft", None)
    state.pop("skip_profile", None)
    state["profile_name"] = profile_name
    if remember:
        try:
            profiles.save(layout_sig, state["cfg"], name=source_name)
            state["profile_name"] = source_name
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
file_sig = profiles.signature(df_base.columns, fmcg_mode)


def apply_saved_view(view: dict) -> bool:
    """Put a saved view's mapping, filters, period, target and alerts into the session."""
    vcfg = view["cfg"]
    if (view["src"]["kind"] == "file" and view["src"]["sig"] and view["src"]["sig"] != file_sig) or any(
            v and v not in df_full.columns for k, v in vcfg.items() if k != "agg"):
        return False
    apply_config(vcfg, remember=False)
    if view["gran"]:
        state["granularity"] = view["gran"]
    date_col = vcfg.get("date_col")
    if view["dates"] and date_col and df_full[date_col].notna().any():
        lo, hi = df_full[date_col].min().date(), df_full[date_col].max().date()
        start = max(lo, pd.Timestamp(view["dates"][0]).date())
        end = hi if view["to_latest"] else min(hi, pd.Timestamp(view["dates"][1]).date())
        if start <= end:
            state["flt_dates"] = (start, end)
    for key, col in (("cat", vcfg.get("category_col")), ("seg", vcfg.get("segment_col"))):
        if col and view[key]:
            present = set(df_full[col].astype(str))
            state[f"flt_{key}"] = [v for v in view[key] if v in present]
        state[f"top_{key}"] = view[f"top_{key}"]
    if view["target"]:
        state[f"target_{view['gran'] or 'week'}"] = view["target"]
    state["alerts"] = view["alerts"]
    if view.get("goal"):
        state["goal_period"], state["goal_amount"] = view["goal"]["period"], view["goal"]["amount"]
    state["notes"] = list(view.get("notes") or [])
    if view.get("hol") in views_biz.HOLIDAY_COUNTRIES:
        state["hol_country"] = view["hol"]
    return True


if state.get("pending_view"):
    if apply_saved_view(state.pop("pending_view")):
        st.toast(t("sv_opened"), icon=":material/bookmark:")
    else:
        state["ops"] = []
        st.toast(t("sv_mismatch"), icon=":material/warning:")
        st.rerun()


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

# Contact details that no analysis uses (names, phone numbers, street addresses...) are dropped now, so they
# are never shown, exported, shared or sent anywhere. Columns mapped to a role (e.g. the customer) are kept.
df_full, dropped_personal = privacy.drop_unused_personal(df_full, cfg)

# Amounts in different currencies must never be added together: analyse one currency at a time.
currency_col = commerce.currency_column(df_full, prep_report.template)
currency_codes = commerce.currencies(df_full, currency_col) if cfg.metric_col else []
currency = currency_codes[0] if len(currency_codes) == 1 else None
if len(currency_codes) > 1:
    with st.sidebar:
        currency = st.selectbox(t("cur_label"), currency_codes, key="currency_pick", help=t("cur_help"))
    df_full = commerce.only_currency(df_full, currency_col, currency)


def store_template() -> str | None:
    """The export layout, when the dashboard still uses that layout's own amount (so its definitions hold)."""
    found = match_template(df_full.columns)
    if found and found[0].config.get("metric_col") == cfg.metric_col:
        return found[0].key
    return None


# --------------------------------------------------------------------------- sidebar: filters + AI

labels = cfg.labels()
TOP_N_OPTIONS = ["all", "5", "10", "20"]
MANY_VALUES = 15


def top_label(option: str) -> str:
    return t("top_all") if option == "all" else t("top_n", n=option)


def seeded(key: str, **defaults) -> dict:
    """Widget defaults only when the session doesn't already hold a value (e.g. from a saved view)."""
    return {} if key in state else defaults


def category_filter(col: str, label: str, key: str):
    """Empty selection means 'all'. Long lists also get a Top-N shortcut."""
    values = sorted(df_full[col].astype(str).unique().tolist())
    selected = st.multiselect(label, values, key=f"flt_{key}", placeholder=t("all_of", label=label.lower()))
    if len(values) > MANY_VALUES and cfg.metric_col:
        top = st.segmented_control(t("show_top", label=label), TOP_N_OPTIONS, format_func=top_label,
                                   key=f"top_{key}", **seeded(f"top_{key}", default="all"))
        if top and top != "all" and not selected:
            ranked = df_full.groupby(col)[cfg.metric_col].sum().sort_values(ascending=False)
            return tuple(ranked.index[:int(top)].astype(str))
    return tuple(selected) if selected else None


def clicked_value(chart_key: str) -> str | None:
    """The bar or slice clicked in a chart drawn with on_select (horizontal bars carry it in y, pies in label)."""
    try:
        points = state[chart_key]["selection"]["points"]
    except (KeyError, TypeError):
        return None
    if not points:
        return None
    p = points[0]
    value = p.get("label") if p.get("label") is not None else (p.get("y") if isinstance(p.get("y"), str) else p.get("x"))
    return None if value is None else str(value)


def filter_by_click(chart_key: str, filter_key: str, col: str):
    """Clicking a bar filters the dashboard to that value (shown as a filter chip); clicking it again clears it."""
    def run():
        value = clicked_value(chart_key)
        if value is None or not col or value not in set(df_full[col].astype(str)):
            return                                     # e.g. the folded "Other" bar
        current = list(state.get(f"flt_{filter_key}") or [])
        state[f"flt_{filter_key}"] = [] if current == [value] else [value]
        state[f"top_{filter_key}"] = "all"
    return run


def edit_mapping():
    state["cfg_draft"] = asdict(cfg)
    state["skip_profile"] = True
    state.pop("cfg", None)


def add_alert():
    rule = {"kind": state.get("al_kind"), "value": state.get("al_value")}
    state["alerts"] = alerts.clean_rules(state.get("alerts", []) + [rule])


def remove_alert(i: int):
    rules = list(state.get("alerts", []))
    if 0 <= i < len(rules):
        rules.pop(i)
    state["alerts"] = rules


def alerts_panel():
    rules = state.get("alerts", [])
    with st.expander(t("al_title"), icon=":material/notifications:"):
        if not (cfg.date_col and cfg.metric_col):
            st.caption(t("al_needs_time"))
            return
        st.caption(t("al_sub", gran=t(f"gran_{state.get('granularity') or 'week'}")))
        for i, rule in enumerate(rules):                    # each rule is a chip; click to remove it
            st.button(alert_rule_text(rule), key=f"al_rm_{i}", icon=":material/close:", icon_position="right",
                      help=t("al_remove"), on_click=remove_alert, args=(i,))
        st.selectbox(t("al_when", metric=labels.metric.lower()), alerts.KINDS, key="al_kind",
                     format_func=lambda k: t(f"al_kind_{k}"))
        st.number_input(t("al_value"), min_value=0.0, value=10.0, step=1.0, key="al_value")
        st.button(t("al_add"), icon=":material/add_alert:", on_click=add_alert, key="al_add", width="stretch")


with st.sidebar:
    st.header(t("filters"))
    date_range = None
    granularity = "week"
    target_value = 0.0
    goal = None
    hol_country = ""
    dmin = dmax = None
    if cfg.date_col and df_full[cfg.date_col].notna().any():
        dmin, dmax = df_full[cfg.date_col].min().date(), df_full[cfg.date_col].max().date()
        picked = st.date_input(t("date_range"), min_value=dmin, max_value=dmax, key="flt_dates",
                               **seeded("flt_dates", value=(dmin, dmax)))
        if isinstance(picked, tuple) and len(picked) == 2 and picked != (dmin, dmax):
            date_range = picked
        default_gran = auto_granularity(df_full[cfg.date_col])
        granularity = st.segmented_control(
            t("compare_by"), list(GRANULARITIES), required=True, **seeded("granularity", default=default_gran),
            format_func=lambda g: t(f"gran_title_{g}"), key="granularity", help=t("compare_help"),
        ) or default_gran
        target_value = 0.0
        if cfg.metric_col:
            target_value = st.number_input(t("target_input", gran=t(f"gran_{granularity}")), min_value=0.0,
                                           step=None, placeholder="—", key=f"target_{granularity}",
                                           help=t("target_help"), **seeded(f"target_{granularity}", value=None)) or 0.0
        if cfg.metric_col and cfg.agg == "sum":
            goal = views_biz.goal_inputs(state)
        views_biz.notes_panel(state, dmin, dmax)
        hol_country = st.selectbox(t("holidays_country"), list(views_biz.HOLIDAY_COUNTRIES), key="hol_country",
                                   format_func=lambda c: views_biz.HOLIDAY_COUNTRIES[c], placeholder=t("holidays_none"),
                                   **seeded("hol_country", index=None)) or ""
    cat_filter = category_filter(cfg.category_col, labels.category, "cat") if cfg.category_col else None
    seg_filter = category_filter(cfg.segment_col, labels.segment, "seg") if cfg.segment_col else None
    mapping_box = st.expander(t("mapping_section"), icon=":material/tune:")
    mapping_box.button(t("edit_mapping"), icon=":material/edit:", width="stretch", on_click=edit_mapping)
    if state.get("profile_name"):
        mapping_box.caption(t("mapping_in_use", name=state["profile_name"]))
        with mapping_box, st.container(horizontal=True):
            st.download_button(t("export"), data=profiles.export_json(asdict(cfg), df_full.columns, fmcg_mode,
                                                                      state["profile_name"]),
                               file_name="column_mapping.json", mime="application/json", on_click="ignore",
                               icon=":material/download:", type="tertiary")
            if st.button(t("forget"), icon=":material/bookmark_remove:", type="tertiary"):
                profiles.delete(layout_sig)
                state["profile_name"] = None
                st.rerun()

    alerts_panel()

    st.header(t("ai_header"))
    ai_disabled_by_admin = str(get_secret("DISABLE_AI", "")).lower() in {"1", "true", "yes"}
    ai_enabled, share_values, groq_api_key, groq_model = False, False, "", groq_client.MODELS[0]
    server_key = get_secret("GROQ_API_KEY")
    if ai_disabled_by_admin:
        st.caption(t("ai_disabled_admin"))
    else:
        ai_enabled = st.toggle(t("ai_toggle"), value=True, key="ai_enabled", help=t("ai_toggle_help"))
        if ai_enabled:
            if server_key:
                # used server-side only, never rendered into the page
                groq_api_key = server_key
                left, _ = usage_tracker().remaining(current_visitor())
                st.badge(t("ai_left", n=left), icon=":material/check_circle:", color="green" if left else "gray")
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
    page_footer()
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

has_time = bool(cfg.date_col and df[cfg.date_col].notna().any())
tab_names = [("overview", f":material/dashboard: {t('tab_overview')}"), ("ask", f":material/forum: {t('tab_ask')}")]
if cfg.category_col:
    tab_names.append(("category", f":material/bar_chart: {labels.category}"))
if cfg.segment_col:
    tab_names.append(("segment", f":material/donut_small: {labels.segment}"))
if has_time and cfg.metric_col:
    tab_names.append(("trends", f":material/show_chart: {t('tab_trends')}"))
if has_time:
    tab_names.append(("compare", f":material/compare_arrows: {t('tab_compare')}"))
if has_time and cfg.entity_col:
    tab_names.append(("retention", f":material/group: {t('tab_retention')}"))
marketing_cols = detect_marketing_columns(numeric_cols)
is_budget = bool(cfg.metric_col and looks_like_budget(cfg.secondary_col))
if is_budget:
    tab_names.append(("budget", f":material/account_balance: {t('tab_budget')}"))
if marketing_cols:
    tab_names.append(("marketing", f":material/campaign: {t('tab_marketing')}"))
subs_cols = detect_subscription_columns(date_cols, numeric_cols)
if subs_cols:
    tab_names.append(("subs", f":material/autorenew: {t('tab_subs')}"))
if cfg.order_col and cfg.category_col:
    tab_names.append(("basket", f":material/shopping_basket: {t('tab_basket')}"))
if cfg.secondary_col and not is_budget and cfg.secondary_col not in (marketing_cols or {}).values():
    tab_names.append(("secondary", f":material/inventory_2: {labels.secondary}"))
if cfg.metric_col and cfg.agg == "sum":
    tab_names.append(("whatif", f":material/tune: {t('tab_whatif')}"))
tab_names.append(("explore", f":material/insights: {t('tab_explore')}"))
tab_names.append(("data", f":material/table_view: {t('tab_data')}"))
@st.cache_data(show_spinner=False, max_entries=8, ttl="30m")
def cached_health(data: pd.DataFrame, cfg_dict: dict, text: tuple) -> list:
    return health_check(data, ColumnConfig(**cfg_dict), list(text))


health_issues = cached_health(df_full, asdict(cfg), tuple(text_cols))

commands.register_tabs([v for _, v in tab_names], f"main_tabs_{lang()}")
tabs = dict(zip([k for k, _ in tab_names], st.tabs([v for _, v in tab_names], key=f"main_tabs_{lang()}",
                                                    on_change="rerun")))


@st.cache_data(show_spinner=False, max_entries=16, ttl="30m")
@st.cache_data(show_spinner=False, max_entries=20)
def forecast_choice(history: pd.Series, gran: str):
    return choose_forecast(history, gran, periods_ahead=4)


def forecast_notes(choice, fc) -> list:
    """Plain sentences on how the forecast was chosen and how far to trust it."""
    gran = gran_name(granularity)
    name = lambda f: t("m_" + f.method)                       # noqa: E731
    bench = choice.options.get(choice.benchmark) if choice.benchmark else None
    notes = []
    if choice.status == "ok":
        notes.append(t("fc_tested_ok", method=name(choice.chosen), n=choice.tested_periods, gran=gran,
                       err=fmt_num(choice.error), gain=f"{(choice.gain_vs_benchmark or 0) * 100:.0f}",
                       bench=name(bench) if bench else ""))
    elif choice.status == "no_better":
        notes.append(t("fc_no_better", bench=name(choice.chosen), n=choice.tested_periods, gran=gran))
    else:
        notes.append(t("fc_short", gran=gran))
    if fc is not choice.chosen:
        err = choice.scores.get(fc.key)
        notes.append(t("fc_picked_err", err=fmt_num(err)) if err is not None else t("fc_picked_untested"))
    notes.append({"holt": t("band_hw"), "linear": t("band_lin")}.get(fc.key, t("band_none")))
    notes.append(t("fc_disclaimer"))
    return notes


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


def report_data() -> ReportData:
    ps = analysis.period_series
    choice = forecast_choice(ps.complete, granularity) if ps is not None else None
    fc = choice.chosen if choice is not None and choice.reliable else None   # reports only show tested forecasts
    return ReportData(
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
                "incomplete": t("ch_incomplete"), "notes": t("notes_section"), "goal": t("goal_section")},
        notes=[(n["date"], n["text"]) for n in state.get("notes") or []],
        goal=goal_line(),
        **reconciliation_for_reports(),
    )


def reconciliation_for_reports() -> dict:
    rec, whole = current_reconciliation()
    if rec is None or (len(rec.lines) == 1 and not rec.excluded):
        return {}
    return {"reconciliation": reconcile_ui.rows(rec, labels.metric),
            "reconciliation_note": " ".join(reconcile_ui.notes(rec, whole))}


def current_reconciliation():
    whole = not (cat_filter or seg_filter)
    excluded = [e for e in prep_report.excluded if e.currency in (None, currency)]
    rec = commerce.reconcile(df, cfg, store_template(), excluded, whole_orders=whole)
    if rec is not None and rec.currency is None:
        rec.currency = currency
    return rec, whole


def reconciliation_panel() -> None:
    rec, whole = current_reconciliation()
    if rec is None or (len(rec.lines) == 1 and not rec.excluded):
        return      # nothing to add up beyond the total already on the card
    with st.expander(t("rc_title"), icon=":material/receipt_long:"):
        rows_text = reconcile_ui.count(rec.rows, "rows")
        if not rec.orders:
            st.caption(t("rc_sub_rows", rows=rows_text))
        else:
            st.caption(t("rc_sub" if len(rec.lines) > 1 else "rc_sub_plain", rows=rows_text,
                         orders=reconcile_ui.count(rec.orders, "orders")))
        table = pd.DataFrame(reconcile_ui.rows(rec, labels.metric), columns=["item", "amount", "kind"])
        st.dataframe(table[["item", "amount"]], hide_index=True, width="stretch",
                     column_config={"item": st.column_config.TextColumn(""),
                                    "amount": st.column_config.TextColumn(t("xl_value"))})
        for line in reconcile_ui.notes(rec, whole):
            st.caption(line)


def goal_line() -> str | None:
    """One line on the goal for reports and the copy-to-Slack text."""
    if not goal:
        return None
    gs = goal_status(df, cfg.date_col, cfg.metric_col, goal["period"], goal["amount"])
    return views_biz.goal_text(gs) if gs else None


def build_pdf() -> bytes:
    pdf, warnings = build_report(report_data())
    state["pdf_warnings"] = warnings
    usage_tracker().event("export_pdf", current_visitor())
    return pdf


def build_slides() -> bytes:
    deck, warnings = build_deck(report_data(), summary=brief_sentences(analysis, labels, granularity, cfg.agg))
    state["pdf_warnings"] = warnings
    usage_tracker().event("export_pptx", current_visitor())
    return deck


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
    rec_part = reconciliation_for_reports()
    if rec_part:
        quality.update({label: amount for label, amount, _ in rec_part["reconciliation"]})
        quality[t("rc_title")] = rec_part["reconciliation_note"] or none
    usage_tracker().event("export_xlsx", current_visitor())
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


def create_share_link():
    ps = analysis.period_series
    snap = share.build_snapshot(
        title=t("report_title"), source=source_name, date_span=span_text, filters=[c for c, _, _ in chips],
        kpis=[(kpi_label(k, labels, cfg.agg), k.display, k.delta_pct) for k in analysis.kpis],
        insights=localized_insights(), trend=ps.values if ps is not None else None, trend_label=labels.metric,
        top=analysis.category_table, top_label=labels.category.lower(), language=lang(), app_name=theme.APP_NAME)
    try:
        gist_id = share.save_snapshot(snap, get_secret("GIST_TOKEN"))
    except share.ShareError as e:
        state["share_error"] = t(f"share_err_{e.code}")
        return
    base = app_url()
    state["share_link"] = f"{base}/?report={gist_id}" + (f"&lang={lang()}" if lang() != "en" else "")
    usage_tracker().event("share", current_visitor())


def source_kind() -> str:
    return "sample" if source.get("sample") else ("gsheet" if source.get("url") else "file")


def current_view(to_latest: bool) -> dict:
    return {
        "v": saved.VERSION,
        "src": {"kind": source_kind(), "sample": source.get("sample"), "url": source.get("url"),
                "name": source["label"] if source_kind() != "sample" else "", "sig": file_sig},
        "fmcg": fmcg_mode, "cfg": asdict(cfg),
        "ops": [o for o in state.get("ops", []) if o.get("op") != "join"],      # joined files aren't kept
        "gran": granularity if cfg.date_col else None,
        "dates": [str(d) for d in date_range] if date_range else None, "to_latest": bool(to_latest),
        "cat": list(state.get("flt_cat") or []) or None, "seg": list(state.get("flt_seg") or []) or None,
        "top_cat": state.get("top_cat") or "all", "top_seg": state.get("top_seg") or "all",
        "target": target_value or 0.0, "alerts": state.get("alerts", []), "lang": lang(),
        "goal": goal, "notes": list(state.get("notes") or []), "hol": hol_country or None,
    }


@st.cache_data(show_spinner=False, max_entries=16, ttl="12h")
def cached_holidays(country: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    return holidays_between(country, start, end)


def chart_marks() -> tuple:
    """
    (date -> text, label, note dates) for the user's notes and, if chosen, public holidays;
    (None, "", None) when there are none. Note dates always get a line on the chart.
    """
    parts = []
    notes = views_biz.notes_series(state)
    if len(notes):
        parts.append(notes)
    if hol_country and analysis.date_span:
        hol = cached_holidays(hol_country, pd.Timestamp(analysis.date_span[0]), pd.Timestamp(analysis.date_span[1]))
        if len(hol):
            parts.append(hol)
    if not parts:
        return None, "", None
    marks = pd.concat(parts)
    note_dates = pd.DatetimeIndex(notes.index if len(notes) else [])
    if granularity != "day":
        note_dates = note_dates.to_period(GRANULARITIES[granularity]).start_time
        # one marker per week / month (with the dates in its text), not a crowd of lines inside one period
        marks = pd.Series([f"{v} ({d:%d %b})" for d, v in marks.items()],
                          index=marks.index.to_period(GRANULARITIES[granularity]).start_time)
    marks = marks.groupby(level=0).agg(lambda v: " · ".join(map(str, v)))
    label = t("notes_marks") if len(parts) == 1 and len(notes) else (
        t("holidays_marks") if not len(notes) else t("notes_marks") + " / " + t("holidays_marks").lower())
    return marks, label, note_dates


def save_view_popover():
    with st.popover(t("sv_button"), icon=":material/bookmark_add:"):
        st.caption(t("sv_confirm"))
        if source_kind() == "file":
            st.caption(t("sv_file_note"))
        latest = False
        if date_range:
            latest = st.checkbox(t("sv_latest"), value=date_range[1] == dmax, key="sv_latest",
                                 help=t("sv_latest_help"))
        if st.button(t("sv_create"), type="primary", key="sv_create", icon=":material/link:"):
            state["sv_show"] = True
        if state.get("sv_show"):                                   # always reflects the current set-up
            try:
                link = f"{app_url()}/?view={saved.encode_view(current_view(latest))}"
            except saved.ViewError:
                st.error(t("sv_err_too_big"))
                return
            st.success(t("sv_done"))
            st.code(link, language=None, wrap_lines=True)
            if source_kind() != "file":
                st.caption(t("sv_digest", url=DIGEST_DOCS))


def export_buttons(key: str):
    stamp = f"{datetime.now():%Y%m%d_%H%M}"
    with st.container(horizontal=True):
        st.download_button(t("export_pdf"), data=build_pdf, on_click="ignore", file_name=f"report_{stamp}.pdf",
                           mime="application/pdf", icon=":material/picture_as_pdf:", key=f"pdf_{key}")
        st.download_button(t("export_xlsx"), data=build_xlsx, on_click="ignore", file_name=f"report_{stamp}.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           icon=":material/table:", key=f"xlsx_{key}")
        st.download_button(t("export_pptx"), data=build_slides, on_click="ignore", file_name=f"report_{stamp}.pptx",
                           mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                           icon=":material/slideshow:", key=f"pptx_{key}")
        st.download_button(t("export_csv"), data=lambda: safe_csv_bytes(df),
                           on_click="ignore", file_name=f"cleaned_data_{stamp}.csv", mime="text/csv",
                           icon=":material/download:", key=f"csv_{key}")
        if key == "overview":
            save_view_popover()
        if get_secret("GIST_TOKEN") and key == "overview":
            with st.popover(t("share"), icon=":material/share:"):
                st.caption(t("share_confirm"))
                if st.button(t("share_create"), type="primary", key="share_create", icon=":material/link:"):
                    create_share_link()
                if state.get("share_link"):
                    st.success(t("share_done"))
                    st.code(state["share_link"], language=None, wrap_lines=True)
                    st.markdown(f"**{t('embed_title')}**")
                    st.caption(t("embed_help"))
                    part = st.segmented_control(t("embed_part"), views.EMBED_PARTS, default="trend", required=True,
                                                format_func=lambda p: t(f"embed_{p}"), key="embed_part")
                    src = f"{state['share_link']}&only={part}&embed=true"
                    st.code(f'<iframe src="{src}" width="100%" height="{180 if part == "kpis" else 420}" '
                            f'style="border:0" loading="lazy"></iframe>', language="html", wrap_lines=True)
                if state.get("share_error"):
                    st.error(state.pop("share_error"))


def read_other_version(data: bytes, name: str) -> pd.DataFrame:
    """Another version of the current file, cleaned and fixed the same way so the columns line up."""
    other = load_and_clean(data, name, fmcg_mode, None)[0]
    if state.get("ops"):
        try:
            other = apply_ops(other, state["ops"], join_frames())
        except TransformError:
            pass
    return apply_filters(other, cfg, Filters(categories=cat_filter, segments=seg_filter))


# ---- data fixes (callbacks used by the Data tab)
def _store_op(op: dict):
    try:
        apply_ops(df_full, [op], join_frames())                    # validate on the current data
    except TransformError as e:
        state["fix_error"] = t(f"tx_{e.code}", **{k: v for k, v in e.params.items()})
        return
    state.setdefault("ops", []).append(op)
    renamed = rename_map([op])
    if renamed and state.get("cfg"):                               # keep the column mapping in step
        state["cfg"] = {k: renamed.get(v, v) if isinstance(v, str) else v for k, v in state["cfg"].items()}


def add_fix(op: dict):
    _store_op(op)
    st.rerun()


def undo_fix():
    ops = state.get("ops", [])
    if ops:
        last = ops.pop()
        if last.get("op") == "rename" and state.get("cfg"):
            new = rename_map([last]).get(last["col"])
            state["cfg"] = {k: last["col"] if v == new else v for k, v in state["cfg"].items()}


def reset_fixes():
    while state.get("ops"):
        undo_fix()
    state.pop("join_files", None)


def add_join(data: bytes, name: str, left_on: str, right_on: str):
    fid = hashlib.sha1(data).hexdigest()[:12]
    state.setdefault("join_files", {})[fid] = {"bytes": data, "name": name}
    _store_op({"op": "join", "file": fid, "left_on": left_on, "right_on": right_on, "label": name})
    st.rerun()


# ---- overview
if tabs["overview"].open:
    with tabs["overview"]:
        ui.tour_card()
        if health_issues:
            with st.expander(t("health_title", n=len(health_issues)), icon=":material/health_and_safety:"):
                views_plus.health_list(health_issues, labels)
        if analysis.comparison is not None:
            for rule, actual in alerts.check(state.get("alerts", []), analysis.comparison):
                st.warning(alert_message(rule, actual, labels.metric,
                                         period_label(analysis.comparison.current_start, granularity)),
                           icon=":material/notifications_active:")
        if len(currency_codes) > 1:
            st.info(t("cur_banner", n=len(currency_codes), codes=", ".join(currency_codes), code=currency),
                    icon=":material/currency_exchange:")
        ui.kpi_row(analysis.kpis, labels, cfg.agg)
        if (cap := comparison_caption()):
            st.caption(cap)
        reconciliation_panel()
        views_plus.drivers_block(df, cfg, labels, analysis.comparison, granularity)
        ui.brief_card(brief_sentences(analysis, labels, granularity, cfg.agg), share={
            "title": f"{source_name}: summary", "span": span_text,
            "kpis": [(kpi_label(k, labels, cfg.agg), k.display, k.delta_pct) for k in analysis.kpis],
            "findings": [insight_text(i, labels, granularity) for i in by_importance(analysis.insights)
                         if i.key != "none"]})
        if target_value and cfg.agg == "sum":
            views.target_block(analysis.period_series, target_value, labels, granularity,
                               analysis.date_span[1] if analysis.date_span else None)
        if goal:
            views_biz.goal_card(goal_status(df, cfg.date_col, cfg.metric_col, goal["period"], goal["amount"]), labels)

        ui.section_header(t("findings"), t("findings_sub"))
        ui.insight_grid(analysis.insights, labels, granularity)

        left, right = st.columns([3, 2])
        with left, st.container(border=True):
            ui.section_header(t("over_time", metric=labels.metric), t("per_gran", gran=gran_name(granularity)))
            ps = analysis.period_series
            if ps is not None and len(ps.values) > 1:
                marks, marks_label, note_dates = chart_marks()
                ui.chart(charts.trend(ps.values, labels.metric, partial_last=ps.partial_last,
                                      anomalies=analysis.anomalies, height=320, marks=marks, marks_label=marks_label,
                                      mark_lines=note_dates))
            else:
                st.caption(t("need_trend"))
        with right, st.container(border=True):
            ui.section_header(t("top_of", category=labels.category.lower()), t("by_of", metric=labels.metric.lower()))
            if analysis.category_table is not None:
                ui.chart(charts.category_bars(analysis.category_table, labels.metric, top_n=8), key="click_over_cat",
                         on_select=filter_by_click("click_over_cat", "cat", cfg.category_col))
                st.caption(t("click_to_filter"))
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
            fig = charts.auto_result_chart(result) if isinstance(result, pd.DataFrame) else None
            if fig is not None:
                ui.chart(fig, key=f"answer_chart_{idx}")
            elif isinstance(result, (pd.DataFrame, pd.Series)) and len(result) <= 25:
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
    tailored = sample_questions(source.get("sample"))
    if tailored:
        return tailored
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


@st.fragment
def ask_panel():
    ui.section_header(t("ask_title"), t("ask_sub"))
    if not ai_enabled:
        st.info(t("ai_off"))
        return
    if not groq_api_key:
        st.warning(t("need_key"))
        return
    using_server_key = bool(server_key) and groq_api_key == server_key
    history = state.setdefault("chat_history", [])
    st.pills("Suggestions", suggested_questions(), key="ask_suggestion",
             on_change=queue_suggestion, label_visibility="collapsed")
    for i, turn in enumerate(history):
        render_ai_turn(turn, i)
    question = st.chat_input(t("chat_placeholder")) or state.pop("pending_question", None)
    if question:
        if using_server_key:
            left, reason = usage_tracker().remaining(current_visitor())
            if left <= 0:
                st.warning(t("ai_limit_global" if reason == "global" else "ai_limit_visitor"),
                           icon=":material/hourglass:")
                return
            usage_tracker().record_question(current_visitor())
        with st.spinner(t("analysing")):
            outcome = groq_client.answer_question(question, df, groq_api_key, groq_model,
                                                  share_values=share_values, lang=lang())
        render_ai_turn(outcome, len(history))
        history.append(outcome)
    if history and st.button(t("clear_chat"), icon=":material/delete_sweep:"):
        state["chat_history"] = []
        st.rerun(scope="fragment")
    if using_server_key:
        st.caption(t("ai_left", n=usage_tracker().remaining(current_visitor())[0]))


if tabs["ask"].open:
    with tabs["ask"]:
        ask_panel()


# ---- category
if "category" in tabs and tabs["category"].open:
    with tabs["category"]:
        if not cfg.metric_col:
            st.warning(t("need_metric"))
        else:
            left, right = st.columns([3, 2])
            with left, st.container(border=True):
                ui.section_header(t("metric_by", metric=labels.metric, category=labels.category.lower()))
                ui.chart(charts.category_bars(analysis.category_table, labels.metric, top_n=12), key="click_cat_bars",
                         on_select=filter_by_click("click_cat_bars", "cat", cfg.category_col))
                st.caption(t("click_to_filter"))
            with right, st.container(border=True):
                ui.section_header(t("share_total"))
                if cfg.agg == "sum":
                    ui.chart(charts.share(analysis.category_table))
                else:
                    st.caption(t("shares_sum_only"))
            if cfg.agg == "sum":
                views.pareto_block(analysis.category_table, labels)
            views_biz.profit_block(df, cfg, labels, numeric_cols)
            with st.container(border=True):
                ui.section_header(t("growth_title"), t("growth_sub"))
                g = analysis.growth_table
                if g is not None:
                    first, second, change = t("first_half"), t("second_half"), t("change_pct")
                    st.dataframe(
                        g.rename(columns={"earlier_period": first, "later_period": second, "change_pct": change})
                        .rename_axis(labels.category),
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
                marks, marks_label, note_dates = chart_marks()
                ui.chart(charts.trend(ps.values, labels.metric, moving_avg=4, partial_last=ps.partial_last,
                                      anomalies=analysis.anomalies, marks=marks, marks_label=marks_label,
                                      mark_lines=note_dates))
            with st.container(border=True):
                ui.section_header(t("fc_title"), t("fc_sub"))
                choice = forecast_choice(ps.complete, granularity)
                if choice.chosen is None:
                    st.caption(t("fc_need", gran=gran_name(granularity)))
                else:
                    options = choice.options
                    order = [choice.chosen.key] + [k for k in ("holt", "linear", "seasonal_naive", "naive")
                                                   if k in options and k != choice.chosen.key]
                    picked = st.segmented_control(t("model"), order, default=order[0], key="fc_model_v2",
                                                  required=True, format_func=lambda k: t("m_" + options[k].method),
                                                  label_visibility="collapsed") or order[0]
                    fc = options.get(picked, choice.chosen)
                    if not choice.reliable:
                        st.warning(t("fc_not_reliable"), icon=":material/info:")
                    ui.chart(charts.trend(ps.complete, labels.metric, forecast=fc))
                    st.caption(" ".join(forecast_notes(choice, fc)))
                    if hol_country:
                        coming = holiday_outlook(ps.complete, fc.values.index, hol_country, GRANULARITIES[granularity])
                        if coming:
                            items = [f"{h['name']} ({h['date']:%d %b}" + (
                                f", {t('hol_usually', pct=f'{h['effect']:+.0f}', gran=gran_name(granularity))}"
                                if h["effect"] is not None and abs(h["effect"]) >= 3 else "") + ")" for h in coming]
                            st.info(t("hol_in_forecast", items="; ".join(items)), icon=":material/event:")
            if cfg.category_col:
                with st.container(border=True):
                    line_gran = "month" if granularity in ("day", "week") else granularity   # weekly x 8 lines is unreadable
                    ui.section_header(t("by_cat_time", metric=labels.metric, category=labels.category.lower()),
                                      t("top7_sub") + " · " + t("per_gran", gran=gran_name(line_gran)))
                    bucket = df[cfg.date_col].dt.to_period(GRANULARITIES[line_gran]).dt.start_time
                    multi = df.assign(**{cfg.date_col: bucket}).dropna(subset=[cfg.date_col])
                    ui.chart(charts.lines_by_category(multi, cfg.date_col, cfg.category_col, cfg.metric_col))
            views_biz.seasonality_block(df, cfg, labels)
            views_plus.busy_hours_block(df, cfg, labels)


# ---- compare
if "compare" in tabs and tabs["compare"].open:
    with tabs["compare"]:
        views.compare_tab(df, cfg, labels)


# ---- retention
if "retention" in tabs and tabs["retention"].open:
    with tabs["retention"]:
        views_biz.customers_block(df, cfg, labels)
        views.retention_tab(df, cfg)


# ---- budget / marketing / basket
if "budget" in tabs and tabs["budget"].open:
    with tabs["budget"]:
        views.budget_tab(df, cfg, labels)

if "marketing" in tabs and tabs["marketing"].open:
    with tabs["marketing"]:
        views.marketing_tab(df, marketing_cols, views.marketing_group_column(cfg, text_cols))

if "basket" in tabs and tabs["basket"].open:
    with tabs["basket"]:
        views.basket_tab(df, cfg, labels)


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

            if looks_like_stock(cfg.secondary_col) and cfg.date_col and cfg.category_col:
                views_plus.stock_cover_block(df, cfg, labels)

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


# ---- subscriptions
if "subs" in tabs and tabs["subs"].open:
    with tabs["subs"]:
        views_plus.subscriptions_tab(df, subs_cols, cfg.category_col, labels.category)


# ---- what if
if "whatif" in tabs and tabs["whatif"].open:
    with tabs["whatif"]:
        views_biz.discount_block(df, cfg, labels, numeric_cols)
        views_plus.whatif_tab(df, cfg, labels, span_text)


# ---- explore
if tabs["explore"].open:
    with tabs["explore"]:
        views.explore_tab(df, numeric_cols, text_cols, date_cols)


# ---- data
if tabs["data"].open:
    with tabs["data"]:
        with st.container(border=True):
            ui.section_header(t("cleaned_data"), t("rows_after", n=f"{len(df):,}"))
            if dropped_personal:
                st.caption(t("pd_dropped", cols=", ".join(label_for(c) for c in dropped_personal)))
            search = st.text_input(t("search"), placeholder=t("search_ph"), label_visibility="collapsed")
            view = df
            if search:
                mask = df.astype(str).apply(lambda c: c.str.contains(search, case=False, na=False, regex=False)).any(axis=1)
                view = df[mask]
            st.dataframe(view, width="stretch", hide_index=True,
                         column_config={c: st.column_config.DateColumn(format="YYYY-MM-DD")
                                        for c in view.columns if pd.api.types.is_datetime64_any_dtype(view[c])})
            export_buttons("data")
        left, right = st.columns(2)
        with left:
            views.fix_data_panel(df_full, state.get("ops", []), add_fix, undo_fix, reset_fixes)
            if state.get("fix_error"):
                st.error(state.pop("fix_error"))
        with right:
            views.join_panel(df_full, lambda b, n: load_and_clean(b, n, False, None)[0], add_join)
        # whole files (group filters only): a date filter would make the two versions look different
        views_plus.file_compare_panel(apply_filters(df_full, cfg, Filters(categories=cat_filter, segments=seg_filter)),
                                      cfg, labels, read_other_version)
        with st.container(border=True):
            ui.section_header(t("dq_title"), t("dq_sub"))
            render_data_quality()
            if health_issues:
                st.markdown(f"**{t('health_title', n=len(health_issues))}**")
                views_plus.health_list(health_issues, labels)

# remember this dashboard on the device (a saved-view link only; the data never leaves the session)
try:
    with st.sidebar, st.container(key="recent_js"):
        recent.remember(source_name, f"{app_url()}/?view={saved.encode_view(current_view(False))}", span_text or "")
except Exception:
    pass
page_footer()
