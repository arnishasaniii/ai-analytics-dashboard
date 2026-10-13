"""
UI strings in English and Albanian (Shqip).

English is the source; a missing Albanian key falls back to English. Insight
sentences are rebuilt from each insight's key + params so they translate too.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

LANGUAGES = {"en": "EN", "sq": "SQ"}

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        # brand / steps
        "tagline": "Drop in a spreadsheet. Get the analyst's read.",
        "step_upload": "Upload", "step_confirm": "Confirm columns", "step_dashboard": "Dashboard",
        "language": "Language",
        # auth
        "sign_in": "Sign in", "password": "Password",
        "too_many": "Too many incorrect attempts. Try again in {s} seconds.",
        "wrong_password": "Incorrect password.",
        # landing
        "upload_title": "Upload a file",
        "upload_sub": "CSV or Excel. Your data is processed in this session only.",
        "upload_label": "Upload a CSV or Excel file",
        "try_sample": "Or try it with sample data", "open_demo": "Open demo", "sample_suffix": "sample",
        "sample_fmcg_title": "FMCG sales",
        "sample_fmcg_desc": "Two years of daily sell-in across 10 retail accounts, 5 products and seasonal campaigns.",
        "sample_hr_title": "HR workforce",
        "sample_hr_desc": "420 employees with departments, salaries, performance scores and hire/exit dates.",
        # sidebar: data
        "side_data": "Data", "fmcg_toggle": "FMCG / retail mode",
        "fmcg_help": "Recognises commercial columns (revenue, accounts, campaigns, stock) and renames common "
                     "aliases. Turn off for any other kind of data.",
        "start_over": "Start over with a new file",
        "reading": "Reading and cleaning your file...",
        "read_error": "Could not read the file ({err}).",
        "no_usable_rows": "The file has no usable rows after cleaning.",
        # confirm
        "confirm_title": "Confirm what your columns mean",
        "confirm_sub": "We guessed from the data. Change anything that's wrong, then build the dashboard.",
        "date_col": "Date column", "main_metric": "Main metric", "main_group": "Main grouping",
        "optional": "Optional: secondary metric, secondary grouping, aggregation",
        "secondary_metric": "Secondary metric", "secondary_metric_help": "e.g. stock, cost, headcount",
        "secondary_group": "Secondary grouping", "secondary_group_help": "e.g. campaign, channel, region",
        "combine": "Combine the metric as",
        "combine_help": "Sum for amounts (revenue, units). Average for rates, scores, salaries.",
        "agg_sum": "Sum", "agg_mean": "Average", "none_option": "(none)",
        "dq_expander": "Data quality: what cleaning changed",
        "import_mapping": "Import a saved mapping (JSON)",
        "mapping_mismatch": "That mapping doesn't match the columns in this file.",
        "remember": "Remember this mapping for files with the same columns",
        "remember_help": "Saves only column names and choices (no data), so next time the dashboard opens straight away.",
        "build": "Build dashboard",
        "save_failed": "Couldn't save the mapping on this server.",
        "profile_applied": "Applied your saved column mapping. Use “Edit column mapping” to change it.",
        "saved_mapping": "saved mapping",
        # data quality
        "dq_rows": "**Rows:** {rin} in, {rout} kept ({dups} exact duplicates removed, {empty} empty rows removed)",
        "dq_cols": "**Columns:** {cin} in, {cout} kept", "dq_cols_dropped": " (empty columns dropped: {cols})",
        "dq_dates": "**Converted to dates:** ",
        "dq_bad_dates": "`{col}`: some values could not be read as dates and are now blank, e.g. {examples}",
        "dq_numbers": "**Text converted to numbers:** ", "dq_renamed": "**Renamed (FMCG aliases):** ",
        "dq_missing": "**Missing values.** Numbers stay blank and are ignored in totals and averages; text is shown as `{missing}`.",
        "dq_missing_none": "**Missing values:** none",
        "col_column": "Column", "col_missing": "Missing", "col_share": "Share",
        "dq_rows_in": "Rows in file", "dq_rows_kept": "Rows kept", "dq_dups": "Exact duplicates removed",
        "dq_empty_rows": "Empty rows removed", "dq_empty_cols": "Empty columns dropped",
        "dq_to_dates": "Converted to dates", "dq_to_numbers": "Text converted to numbers",
        "dq_aliases": "Renamed (FMCG aliases)", "dq_missing_col": "Missing values: {col}", "none_word": "none",
        # filters
        "filters": "Filters", "date_range": "Date range", "compare_by": "Compare periods by",
        "compare_help": "Incomplete last periods are left out of period-over-period comparisons.",
        "all_of": "All: {label}", "show_top": "{label}: show", "top_all": "All", "top_n": "Top {n}",
        "edit_mapping": "Edit column mapping", "mapping_in_use": "Saved mapping in use: {name}",
        "export": "Export", "forget": "Forget",
        "remove_filter": "Remove this filter", "clear_all": "Clear all",
        # AI sidebar
        "ai_header": "AI assistant", "ai_disabled_admin": "AI features are disabled for this deployment.",
        "ai_toggle": "Enable AI features", "ai_toggle_help": "When off, nothing is ever sent to the AI provider.",
        "ai_enabled": "AI enabled", "groq_key": "Groq API key",
        "groq_key_help": "Free at console.groq.com. Kept only in this browser session.",
        "model": "Model",
        "model_help": "20B is faster with the most generous free limit. 120B handles trickier questions.",
        "share_values": "Send sample values to AI",
        "share_help": "Off: only column names, types and ranges are sent. On: also up to 5 example values per "
                      "text column and each answer's result table.",
        "privacy_title": "Privacy: what the AI sees",
        "privacy_body": "**Sent to Groq when you ask a question:** your question, column names, column types, "
                        "numeric min/max, date range, number of distinct values and row count.\n\n"
                        "**Only if *Send sample values* is on:** up to 5 example values per text column "
                        "(truncated to 40 characters) and the computed answer table (max 20 rows), so the AI "
                        "can phrase the answer.\n\n"
                        "**Never sent:** your file, full rows, or any API key. All calculations run on this "
                        "server with pandas; the AI only proposes a query plan, it never runs code.",
        # dashboard frame
        "rows_of": "{n} of {total} rows",
        "no_rows_title": "No rows match these filters",
        "no_rows_body": "Widen the date range or clear a filter in the sidebar.",
        "tab_overview": "Overview", "tab_ask": "Ask your data", "tab_trends": "Trends & forecast", "tab_data": "Data",
        "export_pdf": "PDF report", "export_xlsx": "Excel workbook", "export_csv": "Cleaned data (CSV)",
        "report_title": "Performance report",
        # overview
        "findings": "Findings", "findings_sub": "Generated from the filtered data. Risks first.",
        "over_time": "{metric} over time", "per_gran": "Per {gran}",
        "need_trend": "Confirm a date column and a metric to see the trend.",
        "top_of": "Top {category}", "by_of": "by {metric}",
        "need_group": "Confirm a grouping column to compare groups.",
        "cmp_caption": "Changes compare {current} with {previous}.",
        "cmp_partial": " {partial} is incomplete and not used.",
        # ask
        "ask_title": "Ask your data",
        "ask_sub": "Ask in plain language. The AI turns the question into a query plan; the calculation runs here with pandas.",
        "ai_off": "AI features are turned off. Enable them in the sidebar to ask questions.",
        "need_key": "Add a Groq API key in the sidebar to use this feature (free at console.groq.com).",
        "chat_placeholder": "Ask a question about your data...", "analysing": "Analysing...",
        "clear_chat": "Clear conversation", "show_calc": "Show calculation", "copy": "Copy",
        "copy_hint": "Use the copy icon in the box below.",
        "sugg_top5": "Top 5 {category} by {metric}", "sugg_month": "{metric} per month this year",
        "sugg_avg_seg": "Average {metric} by {segment}", "sugg_share": "Share of {metric} by {category}",
        "sugg_count": "How many records per {category}?",
        # category / segment
        "need_metric": "Confirm a metric column to compare groups.",
        "metric_by": "{metric} by {category}", "share_total": "Share of total",
        "shares_sum_only": "Shares are only meaningful for summed metrics.",
        "growth_title": "Growth: first half vs second half",
        "growth_sub": "The selected date range split into two equal halves.",
        "first_half": "First half", "second_half": "Second half", "change_pct": "Change %",
        "need_two_dates": "Needs a date column with at least two distinct dates.",
        "metric_vs": "{metric} vs {secondary}",
        "need_metric_seg": "Confirm a metric column to analyse segments.",
        "total_of": "Total {metric}", "avg_per_record": "Average {metric} per record",
        "summary": "Summary", "total": "Total", "average": "Average", "records": "Records",
        # trends
        "not_enough_dates": "Not enough date coverage to plot a {gran} trend.",
        "metric_per_gran": "{metric} per {gran}", "moving_avg_sub": "4-period moving average",
        "unusual_marked": " · {n} unusual period(s) marked",
        "fc_title": "Forecast: next 4 periods", "fc_sub": "Fitted on complete periods only",
        "fc_need": "Needs at least 4 complete {gran} periods.",
        "fc_direction": "Direction: **{d}**.",
        "dir_upward": "upward", "dir_downward": "downward", "dir_flat": "flat",
        "band_hw": "Shaded band: 90% of 400 simulated paths fall inside it.",
        "band_lin": "Shaded band: ±1.96 × the spread of past residuals (approximate).",
        "backtest": "On the last periods held out as a test, **{best}** was closer (mean error {a} vs {b}).",
        "hw_needs": "Holt-Winters needs at least 10 complete periods; showing the linear baseline.",
        "fc_disclaimer": "Forecasts extend past patterns; they can't anticipate promotions, price changes or one-off events.",
        "by_cat_time": "{metric} by {category} over time",
        "top7_sub": "Top 7 groups; the rest are combined as Other",
        "m_Linear trend": "Linear trend", "m_Holt-Winters (seasonal)": "Holt-Winters (seasonal)",
        "m_Holt (trend)": "Holt (trend)",
        # secondary
        "sec_need": "Pick a main metric and a grouping to compare against the secondary metric.",
        "sec_by": "{secondary} by {category}",
        "ratio_sub": "High values may mean the secondary metric isn't keeping pace",
        "ratio_table": "Ratio table", "status": "Status", "st_high": "High", "st_low": "Low",
        "st_balanced": "Balanced", "st_none": "No data", "ratio_pct": "Ratio %",
        # data tab
        "cleaned_data": "Cleaned data", "rows_after": "{n} rows after filters",
        "search": "Search any column", "search_ph": "Type to filter rows…",
        "dq_title": "Data quality", "dq_sub": "What the cleaning step changed",
        # charts
        "ch_incomplete": "Incomplete period", "ch_anomaly": "Anomaly", "ch_band": "Forecast range",
        "ch_forecast": "Forecast ({method})", "ch_ma": "{n}-period average", "ch_actual": "Actual",
        "ch_expected": "Expected", "ch_other": "Other",
        # KPIs
        "kpi_metric_sum": "Total {metric}", "kpi_metric_mean": "Average {metric}",
        "kpi_secondary": "Total {secondary}", "kpi_records": "Records", "kpi_categories": "{category} count",
        "kpi_avg_per_record": "Average {metric} per record",
        "vs_previous": "Compared with the previous complete {period}",
        "gran_day": "day", "gran_week": "week", "gran_month": "month", "gran_quarter": "quarter",
        "gran_title_day": "Day", "gran_title_week": "Week", "gran_title_month": "Month", "gran_title_quarter": "Quarter",
        # insights
        "tag_opportunity": "Opportunity", "tag_risk": "Risk", "tag_info": "Info", "show_data": "Show data",
        # PDF / Excel
        "pdf_kpis": "Key figures", "pdf_findings": "Findings", "pdf_filters": "Filters", "pdf_no_filters": "None (all data)",
        "pdf_generated": "Generated", "pdf_page": "Page", "pdf_of": "of", "pdf_trend": "{metric} over time",
        "pdf_top": "Top {category}", "pdf_forecast": "Forecast",
        "xl_summary": "Summary", "xl_findings": "Findings", "xl_data": "Data", "xl_quality": "Data quality",
        "xl_source": "Source", "xl_period": "Period", "xl_metric": "Metric", "xl_value": "Value",
        "xl_change": "Change vs previous", "xl_type": "Type", "xl_key_number": "Key number",
        "xl_finding": "Finding", "xl_item": "Item",
    },
    "sq": {
        "tagline": "Ngarko një tabelë. Merr leximin e analistit.",
        "step_upload": "Ngarko", "step_confirm": "Konfirmo kolonat", "step_dashboard": "Paneli",
        "language": "Gjuha",
        "sign_in": "Hyr", "password": "Fjalëkalimi",
        "too_many": "Shumë përpjekje të gabuara. Provo përsëri pas {s} sekondash.",
        "wrong_password": "Fjalëkalim i pasaktë.",
        "upload_title": "Ngarko një skedar",
        "upload_sub": "CSV ose Excel. Të dhënat përpunohen vetëm në këtë sesion.",
        "upload_label": "Ngarko një skedar CSV ose Excel",
        "try_sample": "Ose provoje me të dhëna shembull", "open_demo": "Hap demon", "sample_suffix": "shembull",
        "sample_fmcg_title": "Shitjet FMCG",
        "sample_fmcg_desc": "Dy vjet shitje ditore në 10 llogari tregtare, 5 produkte dhe fushata sezonale.",
        "sample_hr_title": "Burimet njerëzore",
        "sample_hr_desc": "420 punonjës me departamente, paga, vlerësime performance dhe data punësimi e largimi.",
        "side_data": "Të dhënat", "fmcg_toggle": "Modaliteti FMCG / shitje me pakicë",
        "fmcg_help": "Njeh kolonat tregtare (të ardhurat, llogaritë, fushatat, stokun) dhe riemërton sinonimet "
                     "e zakonshme. Çaktivizoje për çdo lloj tjetër të dhënash.",
        "start_over": "Fillo me një skedar të ri",
        "reading": "Po lexohet dhe pastrohet skedari...",
        "read_error": "Skedari nuk u lexua dot ({err}).",
        "no_usable_rows": "Skedari nuk ka rreshta të përdorshëm pas pastrimit.",
        "confirm_title": "Konfirmo çfarë përfaqëson secila kolonë",
        "confirm_sub": "I hamendësuam nga të dhënat. Ndrysho çfarëdo që nuk është e saktë, pastaj ndërto panelin.",
        "date_col": "Kolona e datës", "main_metric": "Metrika kryesore", "main_group": "Grupimi kryesor",
        "optional": "Opsionale: metrikë dytësore, grupim dytësor, mënyra e agregimit",
        "secondary_metric": "Metrika dytësore", "secondary_metric_help": "p.sh. stoku, kostoja, numri i punonjësve",
        "secondary_group": "Grupimi dytësor", "secondary_group_help": "p.sh. fushata, kanali, rajoni",
        "combine": "Kombino metrikën si",
        "combine_help": "Shuma për vlera (të ardhura, njësi). Mesatarja për norma, vlerësime, paga.",
        "agg_sum": "Shuma", "agg_mean": "Mesatarja", "none_option": "(asnjë)",
        "dq_expander": "Cilësia e të dhënave: çfarë ndryshoi pastrimi",
        "import_mapping": "Importo një hartëzim të ruajtur (JSON)",
        "mapping_mismatch": "Ky hartëzim nuk përputhet me kolonat e këtij skedari.",
        "remember": "Mbaje mend këtë hartëzim për skedarë me të njëjtat kolona",
        "remember_help": "Ruhen vetëm emrat e kolonave dhe zgjedhjet (asnjë e dhënë), që herën tjetër paneli të hapet menjëherë.",
        "build": "Ndërto panelin",
        "save_failed": "Hartëzimi nuk u ruajt dot në këtë server.",
        "profile_applied": "U aplikua hartëzimi yt i ruajtur. Përdor “Ndrysho hartëzimin e kolonave” për ta ndryshuar.",
        "saved_mapping": "hartëzim i ruajtur",
        "dq_rows": "**Rreshta:** {rin} në hyrje, {rout} të mbajtur ({dups} dublikata të sakta u hoqën, {empty} rreshta bosh u hoqën)",
        "dq_cols": "**Kolona:** {cin} në hyrje, {cout} të mbajtura", "dq_cols_dropped": " (kolona bosh të hequra: {cols})",
        "dq_dates": "**U kthyen në data:** ",
        "dq_bad_dates": "`{col}`: disa vlera nuk u lexuan si data dhe tani janë bosh, p.sh. {examples}",
        "dq_numbers": "**Tekst i kthyer në numra:** ", "dq_renamed": "**Riemërtuar (sinonime FMCG):** ",
        "dq_missing": "**Vlera që mungojnë.** Numrat mbeten bosh dhe nuk llogariten në totale e mesatare; teksti shfaqet si `{missing}`.",
        "dq_missing_none": "**Vlera që mungojnë:** asnjë",
        "col_column": "Kolona", "col_missing": "Mungojnë", "col_share": "Përqindja",
        "dq_rows_in": "Rreshta në skedar", "dq_rows_kept": "Rreshta të mbajtur", "dq_dups": "Dublikata të sakta të hequra",
        "dq_empty_rows": "Rreshta bosh të hequr", "dq_empty_cols": "Kolona bosh të hequra",
        "dq_to_dates": "U kthyen në data", "dq_to_numbers": "Tekst i kthyer në numra",
        "dq_aliases": "Riemërtuar (sinonime FMCG)", "dq_missing_col": "Vlera që mungojnë: {col}", "none_word": "asnjë",
        "filters": "Filtrat", "date_range": "Periudha", "compare_by": "Krahaso periudhat sipas",
        "compare_help": "Periudhat e fundit të paplota nuk përfshihen në krahasimet periudhë pas periudhe.",
        "all_of": "Të gjitha: {label}", "show_top": "{label}: shfaq", "top_all": "Të gjitha", "top_n": "Top {n}",
        "edit_mapping": "Ndrysho hartëzimin e kolonave", "mapping_in_use": "Hartëzim i ruajtur në përdorim: {name}",
        "export": "Eksporto", "forget": "Harroje",
        "remove_filter": "Hiqe këtë filtër", "clear_all": "Hiqi të gjitha",
        "ai_header": "Asistenti AI", "ai_disabled_admin": "Funksionet AI janë çaktivizuar për këtë instalim.",
        "ai_toggle": "Aktivizo funksionet AI", "ai_toggle_help": "Kur janë joaktive, asgjë nuk i dërgohet ofruesit të AI.",
        "ai_enabled": "AI aktive", "groq_key": "Çelësi API i Groq",
        "groq_key_help": "Falas në console.groq.com. Ruhet vetëm në këtë sesion të shfletuesit.",
        "model": "Modeli",
        "model_help": "20B është më i shpejtë dhe ka kufirin falas më bujar. 120B përballon pyetje më të vështira.",
        "share_values": "Dërgo vlera shembull te AI",
        "share_help": "Joaktive: dërgohen vetëm emrat, llojet dhe intervalet e kolonave. Aktive: edhe deri në 5 "
                      "vlera shembull për çdo kolonë teksti dhe tabela e rezultatit të çdo përgjigjeje.",
        "privacy_title": "Privatësia: çfarë sheh AI",
        "privacy_body": "**I dërgohet Groq kur bën një pyetje:** pyetja, emrat dhe llojet e kolonave, minimumi dhe "
                        "maksimumi numerik, periudha e datave, numri i vlerave të ndryshme dhe numri i rreshtave.\n\n"
                        "**Vetëm nëse *Dërgo vlera shembull* është aktive:** deri në 5 vlera shembull për çdo kolonë "
                        "teksti (të shkurtuara në 40 karaktere) dhe tabela e llogaritur e përgjigjes (maksimumi 20 "
                        "rreshta), që AI ta formulojë përgjigjen.\n\n"
                        "**Nuk dërgohet kurrë:** skedari yt, rreshta të plotë ose ndonjë çelës API. Të gjitha "
                        "llogaritjet bëhen në këtë server me pandas; AI vetëm propozon një plan pyetjeje, nuk "
                        "ekzekuton kurrë kod.",
        "rows_of": "{n} nga {total} rreshta",
        "no_rows_title": "Asnjë rresht nuk përputhet me këta filtra",
        "no_rows_body": "Zgjero periudhën ose hiq një filtër në shiritin anësor.",
        "tab_overview": "Përmbledhje", "tab_ask": "Pyet të dhënat", "tab_trends": "Trendet dhe parashikimi",
        "tab_data": "Të dhënat",
        "export_pdf": "Raport PDF", "export_xlsx": "Skedar Excel", "export_csv": "Të dhënat e pastruara (CSV)",
        "report_title": "Raport performance",
        "findings": "Gjetjet", "findings_sub": "Të nxjerra nga të dhënat e filtruara. Rreziqet së pari.",
        "over_time": "{metric} në kohë", "per_gran": "Për çdo {gran}",
        "need_trend": "Konfirmo një kolonë date dhe një metrikë për të parë trendin.",
        "top_of": "Kryesorët: {category}", "by_of": "sipas: {metric}",
        "need_group": "Konfirmo një kolonë grupimi për të krahasuar grupet.",
        "cmp_caption": "Krahasimi: {current} kundrejt {previous}.",
        "cmp_partial": " {partial} është e paplotë dhe nuk përdoret.",
        "ask_title": "Pyet të dhënat",
        "ask_sub": "Pyet në gjuhë të zakonshme. AI e kthen pyetjen në një plan pyetjeje; llogaritja bëhet këtu me pandas.",
        "ai_off": "Funksionet AI janë joaktive. Aktivizoji në shiritin anësor për të bërë pyetje.",
        "need_key": "Shto një çelës API të Groq në shiritin anësor për ta përdorur (falas në console.groq.com).",
        "chat_placeholder": "Bëj një pyetje për të dhënat e tua...", "analysing": "Duke analizuar...",
        "clear_chat": "Pastro bisedën", "show_calc": "Shfaq llogaritjen", "copy": "Kopjo",
        "copy_hint": "Përdor ikonën e kopjimit në kutinë më poshtë.",
        "sugg_top5": "Top 5 sipas {metric} për {category}", "sugg_month": "{metric} për çdo muaj këtë vit",
        "sugg_avg_seg": "{metric} mesatare sipas {segment}", "sugg_share": "Pjesa e {metric} sipas {category}",
        "sugg_count": "Sa regjistrime ka për çdo {category}?",
        "need_metric": "Konfirmo një kolonë metrike për të krahasuar grupet.",
        "metric_by": "{metric} sipas {category}", "share_total": "Pjesa nga totali",
        "shares_sum_only": "Pjesët kanë kuptim vetëm për metrika që mblidhen.",
        "growth_title": "Rritja: gjysma e parë kundrejt gjysmës së dytë",
        "growth_sub": "Periudha e zgjedhur e ndarë në dy gjysma të barabarta.",
        "first_half": "Gjysma e parë", "second_half": "Gjysma e dytë", "change_pct": "Ndryshimi %",
        "need_two_dates": "Kërkon një kolonë date me të paktën dy data të ndryshme.",
        "metric_vs": "{metric} kundrejt {secondary}",
        "need_metric_seg": "Konfirmo një kolonë metrike për të analizuar segmentet.",
        "total_of": "{metric} gjithsej", "avg_per_record": "{metric} mesatare për regjistrim",
        "summary": "Përmbledhje", "total": "Gjithsej", "average": "Mesatarja", "records": "Regjistrime",
        "not_enough_dates": "Nuk ka mjaft data për të shfaqur trendin (për {gran}).",
        "metric_per_gran": "{metric} për çdo {gran}", "moving_avg_sub": "Mesatare lëvizëse me 4 periudha",
        "unusual_marked": " · {n} periudha të pazakonta të shënuara",
        "fc_title": "Parashikimi: 4 periudhat e ardhshme", "fc_sub": "I llogaritur vetëm mbi periudha të plota",
        "fc_need": "Kërkon të paktën 4 periudha të plota (për {gran}).",
        "fc_direction": "Drejtimi: **{d}**.",
        "dir_upward": "në rritje", "dir_downward": "në rënie", "dir_flat": "i qëndrueshëm",
        "band_hw": "Brezi i hijezuar: 90% e 400 rrugëve të simuluara bien brenda tij.",
        "band_lin": "Brezi i hijezuar: ±1.96 × shpërndarja e mbetjeve të kaluara (përafërsisht).",
        "backtest": "Në periudhat e fundit të lëna mënjanë si test, **{best}** doli më i saktë (gabimi mesatar {a} kundrejt {b}).",
        "hw_needs": "Holt-Winters kërkon të paktën 10 periudha të plota; po shfaqet baza lineare.",
        "fc_disclaimer": "Parashikimet zgjatin modelet e së kaluarës; nuk mund të parashikojnë promocione, ndryshime çmimesh ose ngjarje të njëhershme.",
        "by_cat_time": "{metric} sipas {category} në kohë",
        "top7_sub": "7 grupet kryesore; të tjerat bashkohen si “Të tjera”",
        "m_Linear trend": "Trend linear", "m_Holt-Winters (seasonal)": "Holt-Winters (sezonal)",
        "m_Holt (trend)": "Holt (trend)",
        "sec_need": "Zgjidh një metrikë kryesore dhe një grupim për t'i krahasuar me metrikën dytësore.",
        "sec_by": "{secondary} sipas {category}",
        "ratio_sub": "Vlerat e larta mund të tregojnë se metrika dytësore nuk po e mban ritmin",
        "ratio_table": "Tabela e raporteve", "status": "Statusi", "st_high": "I lartë", "st_low": "I ulët",
        "st_balanced": "I balancuar", "st_none": "Pa të dhëna", "ratio_pct": "Raporti %",
        "cleaned_data": "Të dhënat e pastruara", "rows_after": "{n} rreshta pas filtrave",
        "search": "Kërko në çdo kolonë", "search_ph": "Shkruaj për të filtruar rreshtat…",
        "dq_title": "Cilësia e të dhënave", "dq_sub": "Çfarë ndryshoi hapi i pastrimit",
        "ch_incomplete": "Periudhë e paplotë", "ch_anomaly": "Anomali", "ch_band": "Intervali i parashikimit",
        "ch_forecast": "Parashikimi ({method})", "ch_ma": "Mesatare me {n} periudha", "ch_actual": "Aktuale",
        "ch_expected": "E pritur", "ch_other": "Të tjera",
        "kpi_metric_sum": "{metric} gjithsej", "kpi_metric_mean": "{metric} mesatare",
        "kpi_secondary": "{secondary} gjithsej", "kpi_records": "Regjistrime", "kpi_categories": "Numri: {category}",
        "kpi_avg_per_record": "{metric} mesatare për regjistrim",
        "vs_previous": "Krahasuar me periudhën e plotë të mëparshme ({period})",
        "gran_day": "ditë", "gran_week": "javë", "gran_month": "muaj", "gran_quarter": "tremujor",
        "gran_title_day": "Ditë", "gran_title_week": "Javë", "gran_title_month": "Muaj", "gran_title_quarter": "Tremujor",
        "tag_opportunity": "Mundësi", "tag_risk": "Rrezik", "tag_info": "Info", "show_data": "Shfaq të dhënat",
        "pdf_kpis": "Shifrat kryesore", "pdf_findings": "Gjetjet", "pdf_filters": "Filtrat",
        "pdf_no_filters": "Asnjë (të gjitha të dhënat)", "pdf_generated": "Gjeneruar", "pdf_page": "Faqja",
        "pdf_of": "nga", "pdf_trend": "{metric} në kohë", "pdf_top": "Kryesorët: {category}", "pdf_forecast": "Parashikimi",
        "xl_summary": "Përmbledhje", "xl_findings": "Gjetjet", "xl_data": "Të dhënat", "xl_quality": "Cilësia",
        "xl_source": "Burimi", "xl_period": "Periudha", "xl_metric": "Metrika", "xl_value": "Vlera",
        "xl_change": "Ndryshimi nga periudha e mëparshme", "xl_type": "Lloji", "xl_key_number": "Shifra kyçe",
        "xl_finding": "Gjetja", "xl_item": "Elementi",
    },
}

# Insight sentences, rebuilt from Insight.key + params.
INSIGHTS = {
    "en": {
        "top_category": "**{name}** leads with {value} in {metric_l}, {share}% of the total across {n} {category_l} groups.",
        "bottom_category": "**{name}** is the weakest at {value}, {ratio}x below the top performer.",
        "period_change_up": "{metric} grew {pct}% from {previous} to {current} ({prev_val} → {cur_val}).",
        "period_change_down": "{metric} declined {pct}% from {previous} to {current} ({prev_val} → {cur_val}).",
        "period_partial": " {partial} is incomplete and excluded.",
        "best_grower": "**{name}** grew fastest between the first and second half of the period.",
        "worst_decliner": "**{name}** declined the most between the first and second half of the period.",
        "top_segment": "**{name}** has the highest average {metric_l} per record among {segment_l} groups, "
                       "a candidate to prioritise or extend.",
        "high_ratio": "**{names}** show an unusually high {metric_l}-to-{secondary_l} ratio; "
                      "check whether {secondary_l} is keeping pace.",
        "anomaly_spike": "{metric} spiked unusually in {period}: {value} against roughly {expected} expected "
                         "from the surrounding periods.",
        "anomaly_drop": "{metric} dropped unusually in {period}: {value} against roughly {expected} expected "
                        "from the surrounding periods.",
        "none": "Not enough recognisable columns were confirmed to generate detailed findings.",
    },
    "sq": {
        "top_category": "**{name}** prin me {value} në {metric_l}, {share}% e totalit ndër {n} grupe ({category_l}).",
        "bottom_category": "**{name}** është më i dobëti me {value}, {ratio}x më poshtë se më i miri.",
        "period_change_up": "{metric} u rrit me {pct}%: {previous} → {current} ({prev_val} → {cur_val}).",
        "period_change_down": "{metric} ra me {pct}%: {previous} → {current} ({prev_val} → {cur_val}).",
        "period_partial": " {partial} është e paplotë dhe përjashtohet.",
        "best_grower": "**{name}** u rrit më shpejt mes gjysmës së parë dhe të dytë të periudhës.",
        "worst_decliner": "**{name}** pati rënien më të madhe mes gjysmës së parë dhe të dytë të periudhës.",
        "top_segment": "**{name}** ka mesataren më të lartë të {metric_l} për regjistrim ndër grupet ({segment_l}); "
                       "kandidat për t'u prioritizuar ose zgjeruar.",
        "high_ratio": "**{names}** kanë raport të pazakontë të lartë {metric_l} ndaj {secondary_l}; "
                      "kontrollo nëse {secondary_l} po e mban ritmin.",
        "anomaly_spike": "{metric}: rritje e pazakontë ({period}). {value} kundrejt rreth {expected} "
                         "që priteshin nga periudhat përreth.",
        "anomaly_drop": "{metric}: rënie e pazakontë ({period}). {value} kundrejt rreth {expected} "
                        "që priteshin nga periudhat përreth.",
        "none": "Nuk u konfirmuan mjaft kolona të njohura për të nxjerrë gjetje të detajuara.",
    },
}

MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "sq": ["Jan", "Shk", "Mar", "Pri", "Maj", "Qer", "Kor", "Gus", "Sht", "Tet", "Nën", "Dhj"],
}


def lang() -> str:
    return st.session_state.get("lang") or "en"


def t(key: str, **kwargs) -> str:
    text = STRINGS.get(lang(), {}).get(key) or STRINGS["en"].get(key, key)
    return text.format(**kwargs) if kwargs else text


def fmt_date(ts, language: str | None = None) -> str:
    ts = pd.Timestamp(ts)
    return f"{ts.day:02d} {MONTHS[language or lang()][ts.month - 1]} {ts.year}"


def period_label(ts, granularity: str, language: str | None = None) -> str:
    language = language or lang()
    ts = pd.Timestamp(ts)
    if granularity == "day":
        return fmt_date(ts, language)
    if granularity == "week":
        return ("week of " if language == "en" else "java e ") + fmt_date(ts, language)
    if granularity == "month":
        return f"{MONTHS[language][ts.month - 1]} {ts.year}"
    return f"Q{ts.quarter} {ts.year}" if language == "en" else f"T{ts.quarter} {ts.year}"


def insight_text(item, labels, granularity: str) -> str:
    """Localised sentence for an Insight (falls back to the English text from core)."""
    templates = INSIGHTS.get(lang(), INSIGHTS["en"])
    p = dict(item.params or {})
    p.update(metric=labels.metric, metric_l=labels.metric.lower(), category_l=labels.category.lower(),
             segment_l=labels.segment.lower(), secondary_l=labels.secondary.lower())
    key = item.key
    for ts_key, out_key in (("current_ts", "current"), ("previous_ts", "previous"),
                            ("partial_ts", "partial"), ("period_ts", "period")):
        if p.get(ts_key) is not None:
            p[out_key] = period_label(p[ts_key], granularity)
    if key == "period_change":
        text = templates[f"period_change_{p.get('direction', 'up')}"].format(**p)
        if p.get("partial_ts") is not None:
            text += templates["period_partial"].format(partial=p["partial"][:1].upper() + p["partial"][1:])
        return text
    template = templates.get(key)
    if not template:
        return item.text
    try:
        return template.format(**p)
    except (KeyError, IndexError):
        return item.text


def kpi_label(kpi, labels, agg: str) -> str:
    text = _kpi_label(kpi, labels, agg)
    return text[:1].upper() + text[1:]


def _kpi_label(kpi, labels, agg: str) -> str:
    if kpi.key == "metric":
        return t("kpi_metric_sum" if agg == "sum" else "kpi_metric_mean", metric=labels.metric.lower())
    if kpi.key == "secondary":
        return t("kpi_secondary", secondary=labels.secondary.lower())
    if kpi.key == "records":
        return t("kpi_records")
    if kpi.key == "categories":
        return t("kpi_categories", category=labels.category)
    if kpi.key == "avg_per_record":
        return t("kpi_avg_per_record", metric=labels.metric.lower())
    return kpi.label
