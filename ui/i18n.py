"""
UI strings in English and Albanian (Shqip).

English is the source; a missing Albanian key falls back to English. Insight
sentences are rebuilt from each insight's key + params so they translate too.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

# The app is English only. The Albanian strings below are kept but switched off; add
# "sq": "SQ" here to bring back the language switch.
LANGUAGES = {"en": "EN"}

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        # brand / steps
        "tagline": "Drop in a spreadsheet. Get the analyst's read.",
        "step_upload": "Upload", "step_confirm": "Confirm columns", "step_dashboard": "Dashboard",
        "language": "Language",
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
                        "can phrase the answer. Columns with names, emails, phone numbers or addresses are never "
                        "sampled.\n\n"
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
        "fc_tested_ok": "**{method}** was the most accurate when tested on the last {n} {gran} periods it had "
                        "not seen: a typical miss of {err} per {gran}, {gain}% smaller than {bench}.",
        "fc_no_better": "Tested on the last {n} {gran} periods, no trend model did better than **{bench}**, so "
                        "that simple projection is shown. Treat it as a rough guide, not a prediction.",
        "fc_short": "There are fewer than 12 complete {gran} periods, too few to test any forecast, so this is "
                    "a simple projection of recent values, not a prediction.",
        "fc_not_reliable": "No forecast here has proved more accurate than a simple projection on your data. "
                           "Reports and emails leave the forecast out until one does.",
        "fc_picked_err": "This method's typical miss in the same test: {err}.",
        "fc_picked_untested": "This method could not be tested on this much history.",
        "band_none": "No band: a simple projection has no model behind it to estimate one.",
        "fc_disclaimer": "Forecasts extend past patterns; they can't anticipate promotions, price changes or one-off events.",
        "by_cat_time": "{metric} by {category} over time",
        "top7_sub": "Top 7 groups; the rest are combined as Other",
        "m_Linear trend": "Linear trend", "m_Holt-Winters (seasonal)": "Holt-Winters (seasonal)",
        "m_Holt (trend)": "Holt (trend)", "m_Naive (last value)": "Same as last period",
        "m_Seasonal naive": "Same as last season",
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
        "kpi_avg_per_record": "{metric} per record",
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
        "kpi_avg_per_record": "{metric} për regjistrim",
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
        "noise_early": " With only {n} complete periods, it is too early to tell a real change from normal ups and downs.",
        "noise_within": " That is within the usual movement from one period to the next (typically ±{band}%).",
        "noise_beyond": " That is more than the usual movement (typically ±{band}%).",
        "best_grower": "**{name}** grew fastest between the first and second half of the period.",
        "worst_decliner": "**{name}** declined the most between the first and second half of the period.",
        "top_segment": "**{name}** has the highest average {metric_l} per record among {segment_l} groups.",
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
        "noise_early": " Me vetëm {n} periudha të plota, është herët për të dalluar një ndryshim të vërtetë nga "
                       "luhatjet e zakonshme.",
        "noise_within": " Kjo është brenda lëvizjes së zakonshme nga një periudhë në tjetrën (zakonisht ±{band}%).",
        "noise_beyond": " Kjo është më shumë se lëvizja e zakonshme (zakonisht ±{band}%).",
        "best_grower": "**{name}** u rrit më shpejt mes gjysmës së parë dhe të dytë të periudhës.",
        "worst_decliner": "**{name}** pati rënien më të madhe mes gjysmës së parë dhe të dytë të periudhës.",
        "top_segment": "**{name}** ka mesataren më të lartë të {metric_l} për regjistrim ndër grupet ({segment_l}).",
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
    wanted = st.session_state.get("lang")
    return wanted if wanted in LANGUAGES else "en"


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
        en = INSIGHTS["en"]
        if "n_complete" in p:
            if p.get("noise_band") is None:
                note = templates.get("noise_early", en["noise_early"]).format(n=p["n_complete"])
            elif p.get("noise_within"):
                note = templates.get("noise_within", en["noise_within"]).format(band=p["noise_band"])
            else:
                note = templates.get("noise_beyond", en["noise_beyond"]).format(band=p["noise_band"])
            text += note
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
    if kpi.key == "mrr_now":
        return t("subs_mrr")
    if kpi.key in ("subs_active", "subs_churn", "items_low"):
        return t("kpi_" + kpi.key)
    if kpi.key == "secondary_latest":
        return t("kpi_secondary_latest", secondary=labels.secondary)
    if kpi.key == "records":
        return t("kpi_records")
    if kpi.key == "categories":
        return t("kpi_categories", category=labels.category)
    if kpi.key == "avg_per_record":
        return t("kpi_avg_per_record", metric=labels.metric.lower())
    return kpi.label


# ---------------------------------------------------------------- public-beta additions

_EN_NEW = {
    # landing
    "hero_badge": "Free · no sign-up",
    "hero_title": "Drop in a spreadsheet. Get the analyst's read in seconds.",
    "hero_sub": "TesseraAnalysis cleans your data, builds the dashboard, writes up the findings and answers "
                "questions in plain language. Files stay in your session and are never stored.",
    "start_title": "Start with your data", "src_upload": "Upload a file", "src_gsheet": "Google Sheets link",
    "gsheet_label": "Paste a Google Sheets link",
    "gsheet_help": "The sheet must be shared as “Anyone with the link can view”.",
    "gsheet_button": "Load sheet", "gsheet_loading": "Loading the sheet…",
    "samples_title": "Or explore a sample dataset",
    "sample_ecommerce_title": "E-commerce orders",
    "sample_ecommerce_desc": "5,500 orders from 2,200 customers, up to mid-November 2026: products, countries, channels and a mid-2026 price rise.",
    "sample_marketing_title": "Marketing campaigns",
    "sample_marketing_desc": "Daily spend, clicks, conversions and revenue across five channels.",
    "sample_finance_title": "Budget vs actual",
    "sample_finance_desc": "Monthly budget and actual cost by department and cost category (a real-looking ERP export).",
    "features_title": "What you get",
    "feat_clean_t": "Honest cleaning",
    "feat_clean_d": "Duplicates, dates, numbers and missing values handled, and every change listed.",
    "feat_find_t": "Written findings",
    "feat_find_d": "Risks and opportunities in plain sentences, with the numbers behind them.",
    "feat_ask_t": "Ask in plain language",
    "feat_ask_d": "Questions become checked calculations. Your rows are never sent to the AI.",
    "feat_export_t": "Ready to share",
    "feat_export_d": "Branded PDF, formatted Excel and clean CSV in one click.",
    "how_title": "How it works", "how_1": "Upload a CSV, Excel file or Google Sheet",
    "how_2": "Confirm what the columns mean", "how_3": "Read the dashboard, ask questions, export",
    "sheet_pick": "This workbook has several sheets. Which one should we analyse?", "continue": "Continue",
    # load errors
    "err_too_big": "This file is {mb} MB; the limit is {limit} MB. Remove unused columns or split it.",
    "err_empty": "The file looks empty.",
    "err_too_many_rows": "This file has {rows} rows; the limit is {limit}. Filter or aggregate it first.",
    "err_too_many_cols": "This file has {cols} columns; the limit is {limit}.",
    "err_bad_sheet_url": "That doesn't look like a Google Sheets link (https://docs.google.com/spreadsheets/…).",
    "err_sheet_not_shared": "This sheet isn't public. In Google Sheets choose Share → General access → Anyone with the link.",
    "err_sheet_failed": "Couldn't download the sheet. Try again in a moment.",
    # confirm
    "entity_col": "Customer / ID column", "entity_help": "Used for the retention view (who comes back).",
    "quantity_col": "Quantity column", "quantity_help": "Used to split revenue changes into price, volume and mix.",
    # AI quota
    "ai_left": "{n} free AI questions left today",
    "ai_limit_visitor": "You've used today's free AI questions. They reset tomorrow; everything else keeps working.",
    "ai_limit_global": "Today's free AI quota is used up. It resets tomorrow; everything else keeps working.",
    "ai_unavailable_public": "The AI assistant isn't configured on this server. Everything else works.",
    # footer / legal
    "privacy": "Privacy", "terms": "Terms", "feedback": "Send feedback", "source": "Source code",
    "footer_note": "Free to use. No sign-up, no tracking cookies.",
    "privacy_text": (
        "**Your files.** Files and Google Sheets you load are processed in memory for your session only. "
        "They are not saved to disk, not shared and not used for anything else. Closing the tab ends the session.\n\n"
        "**The AI assistant (optional).** When you ask a question, the app sends the question and a description "
        "of your columns (names, types, minimum/maximum, date range, row count) to Groq, the AI provider, to turn "
        "it into a calculation. Your rows are not sent. Only if you switch on *Send sample values to AI* are up to "
        "5 example values per text column and the answer table (max 20 rows) sent. You can switch AI off in the sidebar.\n\n"
        "**Saved column mappings.** If you tick *Remember this mapping*, the app stores your column names and "
        "choices (never data) so the same layout opens faster next time.\n\n"
        "**Recent dashboards.** The start page lists dashboards you opened. The list is kept only in your own "
        "browser (local storage), holds settings links and never data, and *Clear list* removes it.\n\n"
        "**Usage counts.** The app counts anonymous events (visits, files loaded, questions asked) in memory to "
        "keep the free AI quota fair. Visitors are identified by a one-way hash, never by name or raw IP address. "
        "No cookies are used for tracking and nothing is sold or shared."
    ),
    "terms_text": (
        "TesseraAnalysis is provided free of charge, as is, without warranty. Results are generated automatically "
        "and can be wrong: check important numbers before you rely on them. Don't upload data you aren't allowed "
        "to process, or highly sensitive personal data. Free AI questions are limited per day so everyone gets a "
        "fair share; the service may change or pause at any time."
    ),
    # summary / tour
    "brief_title": "Summary",
    "brief_rows": "This file has {rows} rows{span}.", "brief_span": " from {start} to {end}",
    "brief_total": "{metric} totals {value}.", "brief_avg": "Average {metric} is {value}.",
    "brief_change": "In the latest complete {gran} it {direction} {pct}% compared with the one before.",
    "went_up": "went up", "went_down": "went down",
    "brief_risk": "Watch: {text}", "brief_opp": "Opportunity: {text}",
    "tour_title": "Quick tour",
    "tour_1": "Tabs across the top: overview, questions, breakdowns, trends, comparisons and a free chart builder.",
    "tour_2": "Filters are in the sidebar; active filters show as chips you can remove.",
    "tour_3": "Ask questions in plain language in “Ask your data”.",
    "tour_4": "Download a PDF, Excel or CSV at the bottom of the overview.",
    "tour_dismiss": "Got it",
    # new tabs
    "tab_compare": "Compare", "tab_explore": "Explore", "tab_retention": "Customers",
    "cmp_title": "Compare two periods", "cmp_preset": "Periods",
    "cmp_last_30": "Last 30 days vs previous 30", "cmp_last_90": "Last 90 days vs previous 90",
    "cmp_last_month_yoy": "Last full month vs same month last year",
    "cmp_ytd_yoy": "Year to date vs same period last year", "cmp_custom": "Custom dates",
    "cmp_period_a": "Earlier period", "cmp_period_b": "Later period",
    "cmp_no_prior": "There is no data in the earlier period ({a}). Pick other dates.",
    "cmp_movers": "Biggest movers by {category}", "cmp_detail": "Detail",
    "col_a": "Earlier", "col_b": "Later", "col_change": "Change", "col_contrib": "Share of change",
    "pvm_title": "What drove the change in {metric}",
    "pvm_sub": "Price, volume and mix effects for items sold in both periods",
    "pvm_start": "Earlier period", "pvm_volume": "Volume", "pvm_mix": "Mix", "pvm_price": "Price",
    "pvm_new": "New items", "pvm_lost": "Discontinued", "pvm_end": "Later period",
    "pvm_need": "Pick a quantity column in “Edit column mapping” to split the change into price, volume and mix.",
    "pvm_explain": "Volume: more or fewer units overall. Mix: a shift between cheaper and pricier items. "
                   "Price: the same items sold at different prices.",
    "pareto_title": "80/20 view",
    "pareto_sub": "{n} of {total} groups ({pct}%) make up 80% of {metric}.",
    "cumulative_share": "Cumulative share", "share_of_total_pct": "Share of total",
    "ret_title": "Customer retention",
    "ret_sub": "Share of each monthly cohort active again N months after their first activity",
    "ret_customers": "Customers", "ret_repeat": "Came back at least once", "ret_month1": "Back the next month (avg)",
    "ret_need": "Pick a customer / ID column in “Edit column mapping” to see retention.",
    "ret_too_few": "Retention needs at least 10 different customers with dates.",
    "months_after": "Months after first activity",
    "exp_title": "Explore", "exp_sub": "Build any chart from your columns.",
    "exp_x": "X axis", "exp_y": "Value", "exp_count": "Row count", "exp_agg": "Combine as",
    "exp_kind": "Chart", "kind_bar": "Bar", "kind_line": "Line", "kind_area": "Area", "kind_scatter": "Scatter",
    "kind_box": "Box", "exp_color": "Split by", "exp_bucket": "Time bucket",
    "exp_need_numeric": "Scatter and box charts need a numeric value.",
    "agg_median": "Median", "agg_max": "Max", "agg_min": "Min",
    "admin_title": "Usage since the last restart",
    "sample_view": "Sample",
}

_SQ_NEW = {
    "hero_badge": "Falas · pa regjistrim",
    "hero_title": "Ngarko një tabelë. Merr leximin e analistit për pak sekonda.",
    "hero_sub": "TesseraAnalysis i pastron të dhënat, ndërton panelin, shkruan gjetjet dhe u përgjigjet pyetjeve "
                "në gjuhë të thjeshtë. Skedarët mbeten në sesionin tënd dhe nuk ruhen kurrë.",
    "start_title": "Fillo me të dhënat e tua", "src_upload": "Ngarko skedar", "src_gsheet": "Lidhje Google Sheets",
    "gsheet_label": "Ngjit një lidhje Google Sheets",
    "gsheet_help": "Fleta duhet të ndahet si “Kushdo që ka lidhjen mund ta shohë”.",
    "gsheet_button": "Ngarko fletën", "gsheet_loading": "Po ngarkohet fleta…",
    "samples_title": "Ose eksploro një set të dhënash shembull",
    "sample_ecommerce_title": "Porosi online",
    "sample_ecommerce_desc": "9.000 porosi nga 2.200 klientë: produkte, shtete, kanale dhe një rritje çmimesh në mes të 2026.",
    "sample_marketing_title": "Fushata marketingu",
    "sample_marketing_desc": "Shpenzime, klikime, konvertime dhe të ardhura ditore në pesë kanale.",
    "sample_finance_title": "Buxheti kundrejt realizimit",
    "sample_finance_desc": "Buxheti dhe kostoja reale mujore sipas departamentit dhe kategorisë së kostos (eksport si nga ERP).",
    "features_title": "Çfarë merr",
    "feat_clean_t": "Pastrim i ndershëm",
    "feat_clean_d": "Dublikatat, datat, numrat dhe vlerat që mungojnë trajtohen, dhe çdo ndryshim listohet.",
    "feat_find_t": "Gjetje të shkruara",
    "feat_find_d": "Rreziqe dhe mundësi në fjali të thjeshta, me numrat pas tyre.",
    "feat_ask_t": "Pyet në gjuhë të thjeshtë",
    "feat_ask_d": "Pyetjet kthehen në llogaritje të kontrolluara. Rreshtat e tu nuk i dërgohen kurrë AI-së.",
    "feat_export_t": "Gati për t'u ndarë",
    "feat_export_d": "PDF me markë, Excel i formatuar dhe CSV i pastër me një klikim.",
    "how_title": "Si funksionon", "how_1": "Ngarko një CSV, Excel ose Google Sheet",
    "how_2": "Konfirmo çfarë përfaqësojnë kolonat", "how_3": "Lexo panelin, bëj pyetje, eksporto",
    "sheet_pick": "Ky skedar ka disa fletë. Cilën ta analizojmë?", "continue": "Vazhdo",
    "err_too_big": "Ky skedar është {mb} MB; kufiri është {limit} MB. Hiq kolonat e panevojshme ose ndaje.",
    "err_empty": "Skedari duket bosh.",
    "err_too_many_rows": "Ky skedar ka {rows} rreshta; kufiri është {limit}. Filtroje ose përmblidhe më parë.",
    "err_too_many_cols": "Ky skedar ka {cols} kolona; kufiri është {limit}.",
    "err_bad_sheet_url": "Kjo nuk duket si lidhje Google Sheets (https://docs.google.com/spreadsheets/…).",
    "err_sheet_not_shared": "Kjo fletë nuk është publike. Në Google Sheets zgjidh Share → General access → Anyone with the link.",
    "err_sheet_failed": "Fleta nuk u shkarkua dot. Provo përsëri pas pak.",
    "entity_col": "Kolona e klientit / ID", "entity_help": "Përdoret për pamjen e mbajtjes së klientëve (kush kthehet).",
    "quantity_col": "Kolona e sasisë", "quantity_help": "Përdoret për ta ndarë ndryshimin e të ardhurave në çmim, vëllim dhe miks.",
    "ai_left": "{n} pyetje AI falas të mbetura sot",
    "ai_limit_visitor": "I ke përdorur pyetjet falas të AI për sot. Rinisen nesër; gjithçka tjetër vazhdon të funksionojë.",
    "ai_limit_global": "Kuota falas e AI për sot u mbarua. Rinis nesër; gjithçka tjetër vazhdon të funksionojë.",
    "ai_unavailable_public": "Asistenti AI nuk është konfiguruar në këtë server. Gjithçka tjetër funksionon.",
    "privacy": "Privatësia", "terms": "Kushtet", "feedback": "Dërgo koment", "source": "Kodi burimor",
    "footer_note": "Falas. Pa regjistrim, pa cookies gjurmimi.",
    "privacy_text": (
        "**Skedarët e tu.** Skedarët dhe Google Sheets që ngarkon përpunohen në memorie vetëm për sesionin tënd. "
        "Nuk ruhen në disk, nuk ndahen dhe nuk përdoren për asgjë tjetër. Mbyllja e skedës e përfundon sesionin.\n\n"
        "**Asistenti AI (opsional).** Kur bën një pyetje, aplikacioni i dërgon Groq-ut, ofruesit të AI, pyetjen dhe "
        "një përshkrim të kolonave (emrat, llojet, minimumin/maksimumin, periudhën, numrin e rreshtave) për ta kthyer "
        "në llogaritje. Rreshtat e tu nuk dërgohen. Vetëm nëse aktivizon *Dërgo vlera shembull te AI* dërgohen deri në "
        "5 vlera shembull për kolonë teksti dhe tabela e përgjigjes (maksimumi 20 rreshta). AI mund ta çaktivizosh "
        "në shiritin anësor.\n\n"
        "**Hartëzimet e ruajtura.** Nëse zgjedh *Mbaje mend këtë hartëzim*, ruhen emrat e kolonave dhe zgjedhjet e tua "
        "(asnjëherë të dhëna), që i njëjti format të hapet më shpejt herën tjetër.\n\n"
        "**Numërime përdorimi.** Aplikacioni numëron ngjarje anonime (vizita, skedarë të ngarkuar, pyetje) në memorie "
        "që kuota falas e AI të jetë e drejtë. Vizitorët identifikohen me një hash të njëanshëm, kurrë me emër ose "
        "adresë IP. Nuk përdoren cookies gjurmimi dhe asgjë nuk shitet apo ndahet."
    ),
    "terms_text": (
        "TesseraAnalysis ofrohet falas, ashtu siç është, pa garanci. Rezultatet gjenerohen automatikisht dhe mund të "
        "jenë të gabuara: kontrollo numrat e rëndësishëm para se të mbështetesh tek ata. Mos ngarko të dhëna që nuk ke "
        "të drejtë t'i përpunosh, ose të dhëna personale shumë të ndjeshme. Pyetjet falas të AI kufizohen çdo ditë që "
        "secili të ketë pjesën e vet; shërbimi mund të ndryshojë ose të ndalet në çdo kohë."
    ),
    "brief_title": "Përmbledhje",
    "brief_rows": "Ky skedar ka {rows} rreshta{span}.", "brief_span": " nga {start} deri më {end}",
    "brief_total": "{metric} gjithsej: {value}.", "brief_avg": "{metric} mesatare: {value}.",
    "brief_change": "Në periudhën e fundit të plotë ({gran}) {direction} {pct}% krahasuar me të mëparshmen.",
    "went_up": "u rrit me", "went_down": "ra me",
    "brief_risk": "Kujdes: {text}", "brief_opp": "Mundësi: {text}",
    "tour_title": "Udhëzim i shpejtë",
    "tour_1": "Skedat lart: përmbledhje, pyetje, ndarje, trende, krahasime dhe ndërtues grafikësh.",
    "tour_2": "Filtrat janë në shiritin anësor; filtrat aktivë shfaqen si etiketa që mund t'i heqësh.",
    "tour_3": "Bëj pyetje në gjuhë të thjeshtë te “Pyet të dhënat”.",
    "tour_4": "Shkarko PDF, Excel ose CSV në fund të përmbledhjes.",
    "tour_dismiss": "Në rregull",
    "tab_compare": "Krahaso", "tab_explore": "Eksploro", "tab_retention": "Mbajtja e klientëve",
    "cmp_title": "Krahaso dy periudha", "cmp_preset": "Periudhat",
    "cmp_last_30": "30 ditët e fundit kundrejt 30 të mëparshmeve", "cmp_last_90": "90 ditët e fundit kundrejt 90 të mëparshmeve",
    "cmp_last_month_yoy": "Muaji i fundit i plotë kundrejt të njëjtit muaj vitin e kaluar",
    "cmp_ytd_yoy": "Nga fillimi i vitit kundrejt së njëjtës periudhë vitin e kaluar", "cmp_custom": "Data të zgjedhura",
    "cmp_period_a": "Periudha e hershme", "cmp_period_b": "Periudha e mëvonshme",
    "cmp_no_prior": "Nuk ka të dhëna në periudhën e hershme ({a}). Zgjidh data të tjera.",
    "cmp_movers": "Ndryshimet më të mëdha sipas {category}", "cmp_detail": "Detajet",
    "col_a": "Më herët", "col_b": "Më vonë", "col_change": "Ndryshimi", "col_contrib": "Pjesa e ndryshimit",
    "pvm_title": "Çfarë e shtyu ndryshimin e {metric}",
    "pvm_sub": "Efektet e çmimit, vëllimit dhe miksit për artikujt e shitur në të dy periudhat",
    "pvm_start": "Periudha e hershme", "pvm_volume": "Vëllimi", "pvm_mix": "Miksi", "pvm_price": "Çmimi",
    "pvm_new": "Artikuj të rinj", "pvm_lost": "Të ndërprerë", "pvm_end": "Periudha e mëvonshme",
    "pvm_need": "Zgjidh një kolonë sasie te “Ndrysho hartëzimin e kolonave” për ta ndarë ndryshimin në çmim, vëllim dhe miks.",
    "pvm_explain": "Vëllimi: më shumë ose më pak njësi gjithsej. Miksi: zhvendosje mes artikujve më të lirë dhe më të shtrenjtë. "
                   "Çmimi: të njëjtët artikuj të shitur me çmime të ndryshme.",
    "pareto_title": "Pamja 80/20",
    "pareto_sub": "{n} nga {total} grupe ({pct}%) përbëjnë 80% të {metric}.",
    "cumulative_share": "Pjesa kumulative", "share_of_total_pct": "Pjesa nga totali",
    "ret_title": "Mbajtja e klientëve",
    "ret_sub": "Pjesa e çdo kohorte mujore që u kthye N muaj pas aktivitetit të parë",
    "ret_customers": "Klientë", "ret_repeat": "U kthyen të paktën një herë", "ret_month1": "Kthehen muajin pasues (mesatarisht)",
    "ret_need": "Zgjidh një kolonë klienti / ID te “Ndrysho hartëzimin e kolonave” për të parë mbajtjen e klientëve.",
    "ret_too_few": "Mbajtja kërkon të paktën 10 klientë të ndryshëm me data.",
    "months_after": "Muaj pas aktivitetit të parë",
    "exp_title": "Eksploro", "exp_sub": "Ndërto çdo grafik nga kolonat e tua.",
    "exp_x": "Boshti X", "exp_y": "Vlera", "exp_count": "Numri i rreshtave", "exp_agg": "Kombino si",
    "exp_kind": "Grafiku", "kind_bar": "Shtylla", "kind_line": "Vijë", "kind_area": "Sipërfaqe", "kind_scatter": "Pika",
    "kind_box": "Kuti", "exp_color": "Ndaj sipas", "exp_bucket": "Grupimi në kohë",
    "exp_need_numeric": "Grafikët me pika dhe kuti kërkojnë një vlerë numerike.",
    "agg_median": "Mediana", "agg_max": "Maksimumi", "agg_min": "Minimumi",
    "admin_title": "Përdorimi që nga rinisja e fundit",
    "sample_view": "Shembull",
}

STRINGS["en"].update(_EN_NEW)
STRINGS["sq"].update(_SQ_NEW)
STRINGS["en"]["tagline"] = "Your data, read like an analyst would."
STRINGS["sq"]["tagline"] = "Të dhënat e tua, të lexuara si nga një analist."


def brief_sentences(analysis, labels, granularity: str, agg: str) -> list:
    """A short summary built from the computed analysis (no AI, so it is free and private)."""
    out = []
    span = ""
    if analysis.date_span:
        span = t("brief_span", start=fmt_date(analysis.date_span[0]), end=fmt_date(analysis.date_span[1]))
    out.append(t("brief_rows", rows=f"{analysis.rows:,}", span=span))
    metric_kpi = next((k for k in analysis.kpis if k.key == "metric"), None)
    if metric_kpi is not None:
        out.append(t("brief_total" if agg == "sum" else "brief_avg", metric=labels.metric, value=metric_kpi.display))
    cmp = analysis.comparison
    if cmp is not None and cmp.pct_change is not None and abs(cmp.pct_change) >= 0.05:
        out.append(t("brief_change", gran=t(f"gran_{granularity}"),
                     direction=t("went_up" if cmp.pct_change > 0 else "went_down"), pct=f"{abs(cmp.pct_change):.1f}"))
        change = next((i for i in analysis.insights if i.key == "period_change"), None)
        p = (change.params or {}) if change is not None else {}
        if p.get("noise_within"):
            out[-1] += INSIGHTS.get(lang(), INSIGHTS["en"])["noise_within"].format(band=p["noise_band"])
    risks =[i for i in analysis.insights if i.kind == "risk" and i.key != "period_change"]
    opps = [i for i in analysis.insights if i.kind == "opportunity" and i.key != "period_change"]
    if risks:
        out.append(t("brief_risk", text=insight_text(risks[0], labels, granularity)))
    if opps:
        out.append(t("brief_opp", text=insight_text(opps[0], labels, granularity)))
    return out


# Example questions tailored to each demo dataset (all answerable by the query-plan language).
SAMPLE_QUESTIONS = {
    "en": {
        "fmcg": ["Top 5 accounts by revenue", "Revenue per month this year", "Units by region",
                 "Average revenue by campaign"],
        "ecommerce": ["Top 5 products by revenue", "Revenue per month by channel this year",
                      "How many orders per country?", "Average discount by category"],
        "marketing": ["Total spend by channel", "Conversions per month this year",
                      "Which campaign brought the most revenue?", "Clicks by channel last 90 days"],
        "finance": ["Actual cost by department", "Budget vs actual by cost category",
                    "Actual cost per month this year", "Which department spent the most on travel?"],
        "hr": ["Average monthly salary by department", "How many employees per location?",
               "Average performance score by level", "How many people left per department?"],
        "inventory": ["Units sold by category", "Stock on hand by warehouse", "Top 5 products by units sold",
                      "Units sold per month this year"],
        "saas": ["MRR by plan", "How many customers per country?", "Signups per month this year",
                 "Average MRR by acquisition channel"],
        "restaurant": ["Top 5 items by net sales", "Net sales by location", "Net sales per month by category",
                       "How many tickets per dining option?"],
    },
    "sq": {
        "fmcg": ["Top 5 llogaritë sipas të ardhurave", "Të ardhurat për çdo muaj këtë vit", "Njësitë sipas rajonit",
                 "Të ardhurat mesatare sipas fushatës"],
        "ecommerce": ["Top 5 produktet sipas të ardhurave", "Të ardhurat për muaj sipas kanalit këtë vit",
                      "Sa porosi ka për çdo shtet?", "Zbritja mesatare sipas kategorisë"],
        "marketing": ["Shpenzimet totale sipas kanalit", "Konvertimet për çdo muaj këtë vit",
                      "Cila fushatë solli më shumë të ardhura?", "Klikimet sipas kanalit në 90 ditët e fundit"],
        "finance": ["Kostoja reale sipas departamentit", "Buxheti kundrejt realizimit sipas kategorisë",
                    "Kostoja reale për çdo muaj këtë vit", "Cili departament shpenzoi më shumë për udhëtime?"],
        "hr": ["Paga mesatare mujore sipas departamentit", "Sa punonjës ka në çdo lokacion?",
               "Vlerësimi mesatar i performancës sipas nivelit", "Sa persona u larguan nga çdo departament?"],
        "inventory": ["Njësitë e shitura sipas kategorisë", "Stoku sipas magazinës", "Top 5 produktet sipas njësive",
                      "Njësitë e shitura për çdo muaj këtë vit"],
        "saas": ["MRR sipas planit", "Sa klientë ka në çdo shtet?", "Regjistrimet për çdo muaj këtë vit",
                 "MRR mesatar sipas kanalit të blerjes"],
        "restaurant": ["Top 5 artikujt sipas shitjeve neto", "Shitjet neto sipas lokacionit",
                       "Shitjet neto për muaj sipas kategorisë", "Sa fatura ka për çdo mënyrë shërbimi?"],
    },
}


def sample_questions(sample: str | None) -> list:
    if not sample:
        return []
    return SAMPLE_QUESTIONS.get(lang(), SAMPLE_QUESTIONS["en"]).get(sample, [])


_EN_C2 = {
    "tab_budget": "Budget vs actual", "tab_marketing": "Marketing", "tab_basket": "Bought together",
    "bud_budget": "Budget", "bud_actual": "Actual", "bud_variance": "Variance", "bud_variance_pct": "Variance %",
    "bud_variance_help": "Actual minus budget. Positive means over budget.",
    "bud_over_time": "Budget and actual per month", "bud_over_time_sub": "Dotted line: budget",
    "bud_by": "Variance by {category}", "bud_by_sub": "Red: over budget · green: under budget",
    "mkt_spend": "Spend", "mkt_revenue": "Revenue", "mkt_roas": "Return on ad spend", "mkt_cpa": "Cost per conversion",
    "mkt_conversions": "Conversions", "mkt_clicks": "Clicks", "mkt_cpc": "Cost per click", "mkt_ctr": "Click-through rate",
    "mkt_cvr": "Conversion rate",
    "mkt_roas_help": "Revenue earned for every 1 spent. Above 1 means the channel pays for itself.",
    "mkt_cpa_help": "Spend divided by conversions. Lower is better.",
    "mkt_by": "{metric} by {group}",
    "bsk_title": "{category} bought together", "bsk_sub": "Pairs that appear in the same order more often than chance",
    "bsk_explain": "Lift 2× means the pair is bought together twice as often as if purchases were random. "
                   "Use strong pairs for bundles, cross-selling and shelf placement.",
    "bsk_a": "Item", "bsk_b": "Bought with", "bsk_orders": "Orders", "bsk_support": "Share of orders",
    "bsk_confidence": "Chance of B given A", "bsk_lift": "Lift",
    "bsk_too_few": "Basket analysis needs at least 20 orders, some with more than one item.",
    "order_col": "Order / invoice ID column", "order_help": "Used to find items bought together.",
    "target_input": "Target per {gran}", "target_help": "Optional. Shows each period against this target.",
    "tgt_title": "{metric} vs target per {gran}", "tgt_sub": "Target {target} · met in {hit}% of complete periods",
    "tgt_on_track": "On track: {period} is heading for {projected} ({pct}% of target) at the current pace.",
    "tgt_off_track": "Off track: {period} is heading for {projected} ({pct}% of target) at the current pace.",
    "tgt_line": "Target", "tgt_projected": "Projected",
}
_SQ_C2 = {
    "tab_budget": "Buxheti kundrejt realizimit", "tab_marketing": "Marketingu", "tab_basket": "Blihen bashkë",
    "bud_budget": "Buxheti", "bud_actual": "Realizimi", "bud_variance": "Devijimi", "bud_variance_pct": "Devijimi %",
    "bud_variance_help": "Realizimi minus buxheti. Pozitiv do të thotë mbi buxhet.",
    "bud_over_time": "Buxheti dhe realizimi për muaj", "bud_over_time_sub": "Vija me pika: buxheti",
    "bud_by": "Devijimi sipas {category}", "bud_by_sub": "E kuqe: mbi buxhet · e gjelbër: nën buxhet",
    "mkt_spend": "Shpenzimet", "mkt_revenue": "Të ardhurat", "mkt_roas": "Kthimi nga reklamat", "mkt_cpa": "Kosto për konvertim",
    "mkt_conversions": "Konvertimet", "mkt_clicks": "Klikimet", "mkt_cpc": "Kosto për klikim", "mkt_ctr": "Shkalla e klikimeve",
    "mkt_cvr": "Shkalla e konvertimit",
    "mkt_roas_help": "Të ardhurat për çdo 1 të shpenzuar. Mbi 1 do të thotë që kanali e paguan veten.",
    "mkt_cpa_help": "Shpenzimet pjesëtuar me konvertimet. Sa më e ulët, aq më mirë.",
    "mkt_by": "{metric} sipas {group}",
    "bsk_title": "{category} që blihen bashkë", "bsk_sub": "Çifte që shfaqen në të njëjtën porosi më shpesh se rastësisht",
    "bsk_explain": "Lift 2× do të thotë që çifti blihet bashkë dy herë më shpesh se sikur blerjet të ishin të rastësishme. "
                   "Përdor çiftet e forta për paketa, shitje të ndërthurura dhe vendosje në rafte.",
    "bsk_a": "Artikulli", "bsk_b": "Blihet me", "bsk_orders": "Porosi", "bsk_support": "Pjesa e porosive",
    "bsk_confidence": "Gjasa për B kur blihet A", "bsk_lift": "Lift",
    "bsk_too_few": "Analiza e shportës kërkon të paktën 20 porosi, disa me më shumë se një artikull.",
    "order_col": "Kolona e porosisë / faturës", "order_help": "Përdoret për të gjetur artikujt që blihen bashkë.",
    "target_input": "Objektivi për {gran}", "target_help": "Opsional. Tregon çdo periudhë kundrejt këtij objektivi.",
    "tgt_title": "{metric} kundrejt objektivit për {gran}", "tgt_sub": "Objektivi {target} · arritur në {hit}% të periudhave të plota",
    "tgt_on_track": "Në rrugë të mbarë: {period} po shkon drejt {projected} ({pct}% e objektivit) me ritmin aktual.",
    "tgt_off_track": "Jashtë objektivit: {period} po shkon drejt {projected} ({pct}% e objektivit) me ritmin aktual.",
    "tgt_line": "Objektivi", "tgt_projected": "Parashikuar",
}
STRINGS["en"].update(_EN_C2)
STRINGS["sq"].update(_SQ_C2)


_EN_C3 = {
    "fix_title": "Fix data", "fix_sub": "Changes apply on top of your file and can be undone.",
    "op_rename": "Rename", "op_retype": "Change type", "op_fill": "Missing values", "op_drop": "Remove column",
    "fix_column": "Column", "new_name": "New name", "to_type": "Change to",
    "type_number": "Number", "type_date": "Date", "type_text": "Text", "dayfirst": "Day comes first (31/12/2026)",
    "fill_how": "Do what with missing values", "fill_zero": "Fill with 0", "fill_mean": "Fill with average",
    "fill_median": "Fill with median", "fill_value": "Fill with a value", "fill_drop_rows": "Remove those rows",
    "fill_value_input": "Value", "apply": "Apply", "undo": "Undo last", "reset_fixes": "Remove all fixes",
    "applied_steps": "Applied fixes",
    "step_rename": "Renamed `{col}` to `{to}`", "step_retype": "Changed `{col}` to {to}",
    "step_fill": "`{col}`: {how}", "step_drop": "Removed `{col}`", "step_join": "Added columns from {label} (matched on `{left_on}`)",
    "tx_missing_column": "Column “{col}” isn't in the data any more.", "tx_bad_name": "Please type a name.",
    "tx_name_taken": "There is already a column called “{col}”.",
    "tx_needs_number": "“{col}” isn't a number column. Change its type to Number first.",
    "tx_join_file_missing": "The second file is no longer available. Add it again.",
    "tx_bad_type": "Unknown type.", "tx_bad_fill": "Unknown option.", "tx_bad_op": "Unknown change.",
    "ops_dropped": "Some data fixes no longer fit this file and were removed.",
    "join_title": "Add columns from a second file",
    "join_sub": "e.g. a price list, product categories or region names, matched on a shared column.",
    "join_upload": "Second file (CSV or Excel)", "join_left": "Match this column in your data",
    "join_right": "…with this column in the second file",
    "join_preview": "{pct}% of your rows find a match. New columns: {cols}.",
    "join_dups": "{n} duplicate keys in the second file; the first row is used, so your row count stays the same.",
    "join_button": "Add columns",
    "template_detected": "Recognised layout: {name}. The columns below are pre-filled from it; please check them.",
}
_SQ_C3 = {
    "fix_title": "Rregullo të dhënat", "fix_sub": "Ndryshimet zbatohen mbi skedarin tënd dhe mund të zhbëhen.",
    "op_rename": "Riemërto", "op_retype": "Ndrysho llojin", "op_fill": "Vlerat që mungojnë", "op_drop": "Hiq kolonën",
    "fix_column": "Kolona", "new_name": "Emri i ri", "to_type": "Ndrysho në",
    "type_number": "Numër", "type_date": "Datë", "type_text": "Tekst", "dayfirst": "Dita vjen e para (31/12/2026)",
    "fill_how": "Çfarë të bëhet me vlerat që mungojnë", "fill_zero": "Plotëso me 0", "fill_mean": "Plotëso me mesataren",
    "fill_median": "Plotëso me medianën", "fill_value": "Plotëso me një vlerë", "fill_drop_rows": "Hiq ato rreshta",
    "fill_value_input": "Vlera", "apply": "Zbato", "undo": "Zhbëj të fundit", "reset_fixes": "Hiq të gjitha rregullimet",
    "applied_steps": "Rregullimet e zbatuara",
    "step_rename": "`{col}` u riemërtua në `{to}`", "step_retype": "`{col}` u ndryshua në {to}",
    "step_fill": "`{col}`: {how}", "step_drop": "U hoq `{col}`", "step_join": "U shtuan kolona nga {label} (përputhur sipas `{left_on}`)",
    "tx_missing_column": "Kolona “{col}” nuk është më në të dhëna.", "tx_bad_name": "Të lutem shkruaj një emër.",
    "tx_name_taken": "Ekziston tashmë një kolonë me emrin “{col}”.",
    "tx_needs_number": "“{col}” nuk është kolonë numerike. Ndryshoje fillimisht llojin në Numër.",
    "tx_join_file_missing": "Skedari i dytë nuk është më i disponueshëm. Shtoje përsëri.",
    "tx_bad_type": "Lloj i panjohur.", "tx_bad_fill": "Opsion i panjohur.", "tx_bad_op": "Ndryshim i panjohur.",
    "ops_dropped": "Disa rregullime nuk i përshtaten më këtij skedari dhe u hoqën.",
    "join_title": "Shto kolona nga një skedar i dytë",
    "join_sub": "p.sh. një listë çmimesh, kategori produktesh ose emra rajonesh, të përputhura sipas një kolone të përbashkët.",
    "join_upload": "Skedari i dytë (CSV ose Excel)", "join_left": "Përputh këtë kolonë në të dhënat e tua",
    "join_right": "…me këtë kolonë në skedarin e dytë",
    "join_preview": "{pct}% e rreshtave të tu gjejnë përputhje. Kolona të reja: {cols}.",
    "join_dups": "{n} çelësa të përsëritur në skedarin e dytë; përdoret rreshti i parë, ndaj numri i rreshtave nuk ndryshon.",
    "join_button": "Shto kolonat",
    "template_detected": "Format i njohur: {name}. Kolonat më poshtë janë plotësuar sipas tij; të lutem kontrolloji.",
}
STRINGS["en"].update(_EN_C3)
STRINGS["sq"].update(_SQ_C3)


_EN_C4 = {
    "share": "Share link",
    "share_confirm": "Creates a read-only link that anyone with the link can open. It contains the summary, "
                     "KPIs, findings and charts shown here, never your rows. Links can't be withdrawn from the app.",
    "share_create": "Create link", "share_done": "Your link is ready. Copy it below:",
    "share_err_storage_failed": "Couldn't create the link right now. Try again in a moment.",
    "share_err_too_big": "This report is too large to share.",
    "share_err_not_found": "This shared report doesn't exist or was removed.",
    "share_err_bad_report": "This shared report can't be displayed.",
    "shared_banner": "Shared report · read only", "shared_cta": "Analyse your own data, free",
    "shared_trend": "Trend", "shared_top": "Top {label}",
    "about": "About",
    "about_text": (
        "**TesseraAnalysis** turns a spreadsheet into a dashboard with written findings in seconds: cleaning, "
        "KPIs, trends, forecasts, comparisons and plain-language questions.\n\n"
        "It is free to use, with no sign-up, and the code is open source. It was built in Kosovo after an "
        "internship where reports were still made by hand.\n\n"
        "Ideas or problems? Use *Send feedback* at the bottom of the page."
    ),
}
_SQ_C4 = {
    "share": "Lidhje për ndarje",
    "share_confirm": "Krijon një lidhje vetëm për lexim që mund ta hapë kushdo që e ka. Përmban përmbledhjen, "
                     "shifrat kryesore, gjetjet dhe grafikët që shihen këtu, kurrë rreshtat e tu. Lidhjet nuk mund "
                     "të tërhiqen nga aplikacioni.",
    "share_create": "Krijo lidhjen", "share_done": "Lidhja është gati. Kopjoje më poshtë:",
    "share_err_storage_failed": "Lidhja nuk u krijua dot tani. Provo përsëri pas pak.",
    "share_err_too_big": "Ky raport është shumë i madh për t'u ndarë.",
    "share_err_not_found": "Ky raport i ndarë nuk ekziston ose është hequr.",
    "share_err_bad_report": "Ky raport i ndarë nuk mund të shfaqet.",
    "shared_banner": "Raport i ndarë · vetëm për lexim", "shared_cta": "Analizo të dhënat e tua, falas",
    "shared_trend": "Trendi", "shared_top": "Kryesorët: {label}",
    "about": "Rreth nesh",
    "about_text": (
        "**TesseraAnalysis** e kthen një tabelë në panel me gjetje të shkruara për pak sekonda: pastrim, shifra "
        "kryesore, trende, parashikime, krahasime dhe pyetje në gjuhë të thjeshtë, në shqip dhe anglisht.\n\n"
        "Është falas, pa regjistrim, dhe kodi është i hapur. U ndërtua në Kosovë pas një praktike ku raportet "
        "ende bëheshin me dorë.\n\n"
        "Ide apo probleme? Përdor *Dërgo koment* në fund të faqes."
    ),
}
STRINGS["en"].update(_EN_C4)
STRINGS["sq"].update(_SQ_C4)


STRINGS["en"]["privacy_extra"] = (
    "**Contact details.** Order exports include your customers' names, phone numbers and addresses. Columns like "
    "these that no analysis uses are removed as soon as you confirm the columns, so they are not shown, exported, "
    "shared or sent anywhere. A column you pick as the customer (for example the email) is kept, because the "
    "customer analyses need it.\n\n"
    "**Shared links.** If you choose *Share link*, a snapshot of the summary, KPIs, findings and charts (never your "
    "rows) is stored as an unlisted GitHub Gist so the link works. Anyone with the link can view it.\n\n"
    "**Error reports.** If something breaks, the app may send the type of error and where in the code it happened "
    "to Sentry. Error messages, data values, IP addresses and other personal details are removed first.\n\n"
    "**Visitor counts.** The app may count anonymous events (a visit, a dashboard opened, a download) with "
    "GoatCounter. Only the event name and a random-looking visitor code are sent: no cookies, no IP address, "
    "no file names and no data.\n\n"
    "**Where data is processed.** The app uses these outside services. All of them are based in the USA, so "
    "what they handle leaves the EU:\n\n"
    "| Service | What for | What it receives |\n|---|---|---|\n"
    "| Streamlit Community Cloud (Snowflake) | Runs the app | Your file, in memory during your visit only |\n"
    "| Groq | AI questions, only when you ask one | Your question and a description of the columns (see above) |\n"
    "| GitHub | The website, and *Share link* | The website's normal server logs; a shared snapshot (no rows) |\n"
    "| Resend | The weekly email summary, only for addresses the owner added | The summary email |\n"
    "| Sentry | Error reports, if switched on | The type and place of an error, with personal details removed |\n\n"
    "**Your rights.** Nothing you upload is kept after your visit, so there is normally nothing to look up or "
    "delete. To ask a question, have a shared link removed, or use your rights under the GDPR, use *Send feedback* "
    "below. If you think your data was handled wrongly, you can also complain to your local data protection authority."
)
STRINGS["sq"]["privacy_extra"] = (
    "**Lidhjet e ndara.** Nëse zgjedh *Lidhje për ndarje*, një pamje e përmbledhjes, shifrave kryesore, gjetjeve dhe "
    "grafikëve (kurrë rreshtat e tu) ruhet si GitHub Gist i palistuar që lidhja të funksionojë. Kushdo që e ka "
    "lidhjen mund ta shohë.\n\n"
    "**Raportet e gabimeve.** Nëse diçka prishet, aplikacioni mund t'i dërgojë Sentry-t llojin e gabimit dhe vendin "
    "në kod ku ndodhi. Mesazhet e gabimit, vlerat e të dhënave, adresat IP dhe detaje të tjera personale hiqen më parë.\n\n"
    "**Numërimi i vizitorëve.** Aplikacioni mund të numërojë ngjarje anonime (një vizitë, një panel i hapur, një "
    "shkarkim) me GoatCounter. Dërgohet vetëm emri i ngjarjes dhe një kod i rastësishëm vizitori: pa cookies, pa "
    "adresë IP, pa emra skedarësh dhe pa të dhëna."
)

STRINGS["en"]["landing_shot"] = "A dashboard built from the e-commerce sample"
STRINGS["sq"]["landing_shot"] = "Një panel i ndërtuar nga shembulli i porosive online"

STRINGS["en"]["mapping_section"] = "Column mapping"
STRINGS["sq"]["mapping_section"] = "Hartëzimi i kolonave"


# ---------------------------------------------------------------- drivers, what-if, file comparison
_EN_C5 = {
    "why_title": "Why did {metric} change?",
    "why_by": "Split by",
    "why_sentence": "{metric} {direction} {change} from {previous} to {current}. Biggest contributors: {movers}.",
    "why_offset": "Partly offset by {movers}.",
    "why_flat": "No change to explain between the last two complete periods.",
    "why_share": "Share of change",
    "why_note": "Each group's change adds up to the total change. Groups that moved the other way show "
                "a negative share.",
    "tab_whatif": "What if",
    "wi_title": "What if prices or volumes change?",
    "wi_sub": "Based on the data in the current filters ({period}).",
    "wi_all_data": "all data",
    "wi_price": "Price change", "wi_price_help": "Change in price (or value per unit) for every item.",
    "wi_volume": "Volume change", "wi_volume_help": "Planned change in units sold, before any price reaction.",
    "wi_elasticity": "Price sensitivity",
    "wi_elasticity_help": "How customers react to price. 0 = not at all; -1 = a 5% price rise loses about 5% "
                          "of volume. Most everyday products sit between -0.5 and -1.5.",
    "wi_break_even_up": "With a {price}% price, volume can fall up to {volume}% before {metric_word} drops.",
    "wi_break_even_down": "With a {price}% price, volume must grow {volume}% to keep the same total.",
    "wi_per_group": "Different changes per {category}",
    "wi_per_group_note": "Edit any row to give that group its own price or volume change.",
    "wi_price_short": "Price %", "wi_volume_short": "Volume %",
    "wi_baseline": "{metric} now", "wi_scenario": "{metric} in the scenario", "wi_units": "Units in the scenario",
    "wi_impact": "Impact by {category}",
    "wi_base_short": "Now", "wi_scen_short": "Scenario",
    "wi_need_sum": "What-if planning needs a main metric that is summed (for example revenue).",
    "wi_disclaimer": "A simple model: revenue = price × volume. It ignores costs, stock limits and competitors, "
                     "so treat it as a sense check, not a forecast.",
    "fd_title": "Compare with another version of this file",
    "fd_sub": "Upload last month's (or next month's) export with the same columns to see what changed.",
    "fd_upload": "Upload the other version",
    "fd_read_error": "Could not read that file ({err}).",
    "fd_order": "The uploaded file is",
    "fd_older": "Older", "fd_newer": "Newer",
    "fd_rows": "Rows (newer file)",
    "fd_groups_changed": "Changed {category}",
    "fd_groups_help": "{new} new and {gone} no longer present.",
    "fd_spans": "Older: {old} · newer: {new}",
    "fd_cols_added": "New columns: {cols}", "fd_cols_removed": "Columns removed: {cols}",
    "fd_old": "Older", "fd_new": "Newer", "fd_status": "Status",
    "fd_st_new": "New", "fd_st_gone": "Gone", "fd_st_changed": "Changed", "fd_st_same": "Same",
    "fd_err_missing_col": "The other file has no “{col}” column, so the files can't be compared on it.",
    "fd_err_not_numeric": "“{col}” isn't a number in one of the files.",
}
_SQ_C5 = {
    "why_title": "Pse ndryshoi {metric}?",
    "why_by": "Ndaje sipas",
    "why_sentence": "{metric} {direction} {change} nga {previous} në {current}. Kontribuuesit kryesorë: {movers}.",
    "why_offset": "Pjesërisht e kompensuar nga {movers}.",
    "why_flat": "Nuk ka ndryshim për t'u shpjeguar mes dy periudhave të fundit të plota.",
    "why_share": "Pjesa e ndryshimit",
    "why_note": "Ndryshimet e grupeve mblidhen sa ndryshimi total. Grupet që lëvizën në drejtim tjetër kanë "
                "pjesë negative.",
    "tab_whatif": "Po sikur",
    "wi_title": "Po sikur të ndryshojnë çmimet apo sasitë?",
    "wi_sub": "Bazuar në të dhënat e filtrave aktualë ({period}).",
    "wi_all_data": "të gjitha të dhënat",
    "wi_price": "Ndryshimi i çmimit", "wi_price_help": "Ndryshimi i çmimit (ose vlerës për njësi) për çdo artikull.",
    "wi_volume": "Ndryshimi i sasisë", "wi_volume_help": "Ndryshimi i planifikuar i njësive të shitura, para reagimit ndaj çmimit.",
    "wi_elasticity": "Ndjeshmëria ndaj çmimit",
    "wi_elasticity_help": "Si reagojnë klientët ndaj çmimit. 0 = aspak; -1 = një rritje çmimi 5% humb rreth 5% "
                          "të sasisë. Shumica e produkteve të përditshme janë mes -0.5 dhe -1.5.",
    "wi_break_even_up": "Me çmim {price}%, sasia mund të bjerë deri në {volume}% para se të bjerë {metric_word}.",
    "wi_break_even_down": "Me çmim {price}%, sasia duhet të rritet {volume}% për të mbajtur të njëjtin total.",
    "wi_per_group": "Ndryshime të ndryshme sipas {category}",
    "wi_per_group_note": "Ndrysho çdo rresht për t'i dhënë atij grupi ndryshimin e vet të çmimit ose sasisë.",
    "wi_price_short": "Çmimi %", "wi_volume_short": "Sasia %",
    "wi_baseline": "{metric} tani", "wi_scenario": "{metric} në skenar", "wi_units": "Njësitë në skenar",
    "wi_impact": "Ndikimi sipas {category}",
    "wi_base_short": "Tani", "wi_scen_short": "Skenari",
    "wi_need_sum": "Planifikimi “po sikur” kërkon një metrikë kryesore që mblidhet (p.sh. të ardhurat).",
    "wi_disclaimer": "Model i thjeshtë: të ardhurat = çmimi × sasia. Nuk merr parasysh kostot, kufijtë e stokut "
                     "apo konkurrencën, ndaj përdore si kontroll, jo si parashikim.",
    "fd_title": "Krahaso me një version tjetër të këtij skedari",
    "fd_sub": "Ngarko eksportin e muajit të kaluar (ose të ardhshëm) me të njëjtat kolona për të parë çfarë ndryshoi.",
    "fd_upload": "Ngarko versionin tjetër",
    "fd_read_error": "Ai skedar nuk u lexua dot ({err}).",
    "fd_order": "Skedari i ngarkuar është",
    "fd_older": "Më i vjetër", "fd_newer": "Më i ri",
    "fd_rows": "Rreshta (skedari më i ri)",
    "fd_groups_changed": "Ndryshuan: {category}",
    "fd_groups_help": "{new} të reja dhe {gone} që nuk janë më.",
    "fd_spans": "Më i vjetri: {old} · më i riu: {new}",
    "fd_cols_added": "Kolona të reja: {cols}", "fd_cols_removed": "Kolona të hequra: {cols}",
    "fd_old": "Më i vjetri", "fd_new": "Më i riu", "fd_status": "Statusi",
    "fd_st_new": "I ri", "fd_st_gone": "Mungon", "fd_st_changed": "Ndryshoi", "fd_st_same": "Njësoj",
    "fd_err_missing_col": "Skedari tjetër nuk ka kolonën “{col}”, ndaj skedarët nuk krahasohen dot sipas saj.",
    "fd_err_not_numeric": "“{col}” nuk është numër në njërin nga skedarët.",
}
STRINGS["en"].update(_EN_C5)
STRINGS["sq"].update(_SQ_C5)


# ---------------------------------------------------------------- saved views, alerts, digest
_EN_C6 = {
    "sv_button": "Save view",
    "sv_confirm": "Creates a link that reopens this dashboard as it is now: data source, column mapping, fixes, "
                  "filters, period, target and alerts. Nothing is stored on our side; it's all in the link.",
    "sv_file_note": "Your file isn't stored. Whoever opens the link will be asked to upload the same file.",
    "sv_latest": "Keep the date range up to the latest data",
    "sv_latest_help": "Useful for Google Sheets that keep growing: the view always ends at the newest date.",
    "sv_create": "Create link", "sv_done": "Bookmark or share this link:",
    "sv_digest": "Running your own copy? It can email this view every Monday: see [Weekly email digest]({url}).",
    "sv_err_too_big": "Too many filter values to fit in a link. Remove some and try again.",
    "sv_opened": "Saved view opened.",
    "sv_bad": "This saved-view link is broken or incomplete.",
    "sv_need_file": "This saved view was made with the file **{name}**. Upload it (or another file with the same "
                    "columns) to open the view.",
    "sv_mismatch": "This file's columns don't match the saved view, so it was opened without it.",
    "sv_cancel": "Open without the saved view",
    "al_title": "Alerts",
    "al_sub": "Checked against the latest complete {gran}. Alerts are kept in the saved-view link.",
    "al_when": "Alert when {metric}",
    "al_kind_drop_pct": "drops by at least (%)", "al_kind_rise_pct": "rises by at least (%)",
    "al_kind_below": "is below", "al_kind_above": "is above",
    "al_value": "Value", "al_add": "Add alert", "al_remove": "Remove alert",
    "al_rule_drop_pct": "Drops {value}% or more", "al_rule_rise_pct": "Rises {value}% or more",
    "al_rule_below": "Below {value}", "al_rule_above": "Above {value}",
    "al_msg_drop_pct": "{metric} fell {actual}% in {period} (your alert: a drop of {value}% or more).",
    "al_msg_rise_pct": "{metric} rose {actual}% in {period} (your alert: a rise of {value}% or more).",
    "al_msg_below": "{metric} was {actual} in {period}, below your limit of {value}.",
    "al_msg_above": "{metric} was {actual} in {period}, above your limit of {value}.",
    "al_needs_time": "Alerts need a date column and a main metric.",
    "dg_subject": "{source}: weekly summary", "dg_alerts_n": "{n} alert(s)", "dg_alerts": "Alerts",
    "dg_title": "Weekly summary", "dg_open": "Open the dashboard",
    "dg_footer": "Sent by TesseraAnalysis because this saved view is on the weekly digest list.",
}
_SQ_C6 = {
    "sv_button": "Ruaj pamjen",
    "sv_confirm": "Krijon një lidhje që e rihap këtë panel siç është tani: burimin e të dhënave, hartëzimin e "
                  "kolonave, rregullimet, filtrat, periudhën, objektivin dhe alarmet. Asgjë nuk ruhet te ne; "
                  "gjithçka është në lidhje.",
    "sv_file_note": "Skedari yt nuk ruhet. Kush e hap lidhjen do t'i kërkohet të ngarkojë të njëjtin skedar.",
    "sv_latest": "Mbaje periudhën deri te të dhënat më të reja",
    "sv_latest_help": "E dobishme për Google Sheets që rriten vazhdimisht: pamja mbaron gjithmonë te data më e re.",
    "sv_create": "Krijo lidhjen", "sv_done": "Ruaje ose ndaje këtë lidhje:",
    "sv_digest": "E keni kopjen tuaj të aplikacionit? Ajo mund ta dërgojë këtë pamje me email çdo të hënë: shih [Përmbledhja javore me email]({url}).",
    "sv_err_too_big": "Shumë vlera filtrash për t'u futur në një lidhje. Hiq disa dhe provo përsëri.",
    "sv_opened": "Pamja e ruajtur u hap.",
    "sv_bad": "Kjo lidhje e pamjes së ruajtur është e prishur ose e paplotë.",
    "sv_need_file": "Kjo pamje u krijua me skedarin **{name}**. Ngarkoje atë (ose një skedar tjetër me të njëjtat "
                    "kolona) për ta hapur pamjen.",
    "sv_mismatch": "Kolonat e këtij skedari nuk përputhen me pamjen e ruajtur, ndaj u hap pa të.",
    "sv_cancel": "Hap pa pamjen e ruajtur",
    "al_title": "Alarmet",
    "al_sub": "Kontrollohen ndaj periudhës së fundit të plotë ({gran}). Alarmet ruhen në lidhjen e pamjes së ruajtur.",
    "al_when": "Alarm kur {metric}",
    "al_kind_drop_pct": "bie të paktën (%)", "al_kind_rise_pct": "rritet të paktën (%)",
    "al_kind_below": "është nën", "al_kind_above": "është mbi",
    "al_value": "Vlera", "al_add": "Shto alarm", "al_remove": "Hiq alarmin",
    "al_rule_drop_pct": "Bie {value}% ose më shumë", "al_rule_rise_pct": "Rritet {value}% ose më shumë",
    "al_rule_below": "Nën {value}", "al_rule_above": "Mbi {value}",
    "al_msg_drop_pct": "{metric} ra {actual}% në {period} (alarmi yt: rënie {value}% ose më shumë).",
    "al_msg_rise_pct": "{metric} u rrit {actual}% në {period} (alarmi yt: rritje {value}% ose më shumë).",
    "al_msg_below": "{metric} ishte {actual} në {period}, nën kufirin tënd prej {value}.",
    "al_msg_above": "{metric} ishte {actual} në {period}, mbi kufirin tënd prej {value}.",
    "al_needs_time": "Alarmet kërkojnë një kolonë date dhe një metrikë kryesore.",
    "dg_subject": "{source}: përmbledhja javore", "dg_alerts_n": "{n} alarm(e)", "dg_alerts": "Alarmet",
    "dg_title": "Përmbledhja javore", "dg_open": "Hap panelin",
    "dg_footer": "Dërguar nga TesseraAnalysis sepse kjo pamje e ruajtur është në listën e përmbledhjes javore.",
}
STRINGS["en"].update(_EN_C6)
STRINGS["sq"].update(_SQ_C6)


def _alert_value(kind: str, value: float) -> str:
    from core.insights import fmt_num
    return f"{value:g}" if kind.endswith("_pct") else fmt_num(value)


def alert_rule_text(rule: dict) -> str:
    return t(f"al_rule_{rule['kind']}", value=_alert_value(rule["kind"], rule["value"]))


def alert_message(rule: dict, actual: float, metric: str, period: str) -> str:
    shown = f"{abs(actual):.1f}" if rule["kind"].endswith("_pct") else _alert_value(rule["kind"], actual)
    return t(f"al_msg_{rule['kind']}", metric=metric, actual=shown, period=period,
             value=_alert_value(rule["kind"], rule["value"]))

STRINGS["en"]["export_pptx"] = "Slides (PowerPoint)"
STRINGS["sq"]["export_pptx"] = "Prezantim (PowerPoint)"


# ---------------------------------------------------------------- new samples, subscriptions, stock, busy hours
_EN_C7 = {
    "kpi_secondary_latest": "{secondary} (latest)",
    "sample_inventory_title": "Inventory",
    "sample_inventory_desc": "Weekly stock and sales for 12 products in two warehouses, with reorders and a few stock-outs.",
    "sample_saas_title": "SaaS subscriptions",
    "sample_saas_desc": "1,700 subscriptions on three plans with start and cancel dates: MRR, growth and churn.",
    "sample_restaurant_title": "Restaurant sales",
    "sample_restaurant_desc": "31,000 till receipt lines from two locations, with the time of each sale.",
    "tab_subs": "Subscriptions",
    "subs_mrr": "MRR now", "subs_mrr_help": "Monthly recurring revenue from subscriptions active at the end of the latest month.",
    "subs_arr": "ARR", "subs_arr_help": "Annual run rate: MRR × 12.",
    "subs_customers": "Active subscriptions",
    "subs_churn": "Monthly churn", "subs_churn_help": "Average share of subscriptions cancelled per month, last 6 complete months.",
    "subs_net_new": "Net new MRR", "subs_net_new_help": "New MRR minus cancelled MRR in the latest complete month.",
    "subs_mrr_title": "MRR over time", "subs_mrr_sub": "Subscriptions active at each month end",
    "subs_moves_title": "New and cancelled MRR per month", "subs_moves_sub": "Green: new · red: cancelled · line: net",
    "subs_new": "New MRR", "subs_churned": "Cancelled MRR", "subs_net": "Net new MRR",
    "subs_by": "MRR now by {group}",
    "subs_cols": "Based on {start} (start), {end} (cancel) and {amount} (monthly amount).",
    "subs_month": "Month", "subs_churn_col": "Churn %",
    "stk_title": "Weeks of stock cover by {category}",
    "stk_sub": "Stock at the latest date ÷ average weekly {sales} over the last 8 weeks",
    "stk_stock": "Stock now", "stk_weekly": "Weekly sales", "stk_cover": "Weeks of cover", "stk_status": "Status",
    "stk_out": "Out of stock", "stk_low": "Low (under 2 weeks)", "stk_ok": "Healthy", "stk_high": "Overstock (over 12 weeks)",
    "stk_summary": "{out} out of stock · {low} low · {high} overstocked",
    "busy_title": "Busiest times: {metric}", "busy_sub": "Average per day, by weekday and hour",
    "weekdays": "Mon,Tue,Wed,Thu,Fri,Sat,Sun",
}
_SQ_C7 = {
    "kpi_secondary_latest": "{secondary} (më e fundit)",
    "sample_inventory_title": "Inventari",
    "sample_inventory_desc": "Stoku dhe shitjet javore për 12 produkte në dy magazina, me porosi rimbushjeje dhe disa mungesa.",
    "sample_saas_title": "Abonime SaaS",
    "sample_saas_desc": "1.700 abonime në tre plane me data fillimi dhe anulimi: MRR, rritja dhe largimi i klientëve.",
    "sample_restaurant_title": "Shitjet e restorantit",
    "sample_restaurant_desc": "31.000 rreshta faturash nga dy lokacione, me orën e çdo shitjeje.",
    "tab_subs": "Abonimet",
    "subs_mrr": "MRR tani", "subs_mrr_help": "Të ardhurat mujore të përsëritura nga abonimet aktive në fund të muajit të fundit.",
    "subs_arr": "ARR", "subs_arr_help": "Ritmi vjetor: MRR × 12.",
    "subs_customers": "Abonime aktive",
    "subs_churn": "Largimi mujor", "subs_churn_help": "Pjesa mesatare e abonimeve të anuluara në muaj, 6 muajt e fundit të plotë.",
    "subs_net_new": "MRR neto i ri", "subs_net_new_help": "MRR i ri minus MRR i anuluar në muajin e fundit të plotë.",
    "subs_mrr_title": "MRR në kohë", "subs_mrr_sub": "Abonimet aktive në fund të çdo muaji",
    "subs_moves_title": "MRR i ri dhe i anuluar për muaj", "subs_moves_sub": "E gjelbër: i ri · e kuqe: i anuluar · vija: neto",
    "subs_new": "MRR i ri", "subs_churned": "MRR i anuluar", "subs_net": "MRR neto i ri",
    "subs_by": "MRR tani sipas {group}",
    "subs_cols": "Bazuar në {start} (fillimi), {end} (anulimi) dhe {amount} (shuma mujore).",
    "subs_month": "Muaji", "subs_churn_col": "Largimi %",
    "stk_title": "Javë mbulimi me stok sipas {category}",
    "stk_sub": "Stoku në datën e fundit ÷ {sales} mesatare javore në 8 javët e fundit",
    "stk_stock": "Stoku tani", "stk_weekly": "Shitjet javore", "stk_cover": "Javë mbulimi", "stk_status": "Statusi",
    "stk_out": "Pa stok", "stk_low": "I ulët (nën 2 javë)", "stk_ok": "Në rregull", "stk_high": "Tepricë (mbi 12 javë)",
    "stk_summary": "{out} pa stok · {low} të ulët · {high} me tepricë",
    "busy_title": "Oraret më të ngarkuara: {metric}", "busy_sub": "Mesatarja për ditë, sipas ditës së javës dhe orës",
    "weekdays": "Hën,Mar,Mër,Enj,Pre,Sht,Die",
}
STRINGS["en"].update(_EN_C7)
STRINGS["sq"].update(_SQ_C7)


_EN_C8 = {
    "kb_title": "Keyboard shortcuts", "kb_cmd": "Open the command bar (jump to a tab, start over)",
    "kb_tabs": "Go to the 1st to 9th tab", "kb_ask": "Type a question", "kb_help": "Show this list",
    "cmd_title": "Go to", "cmd_search": "Search", "cmd_placeholder": "Type to find a tab or action…", "cmd_none": "Nothing matches.",
    "cmd_hint": "Tip: Ctrl + K (⌘ K on Mac) opens this from anywhere.", "cmd_lang": "Switch language to {name}",
}
_SQ_C8 = {
    "kb_title": "Shkurtesat e tastierës", "kb_cmd": "Hap shiritin e komandave (shko te një skedë, ndrysho gjuhën, fillo nga e para)",
    "kb_tabs": "Shko te skeda e 1-rë deri e 9-ta", "kb_ask": "Shkruaj një pyetje", "kb_help": "Shfaq këtë listë",
    "cmd_title": "Shko te", "cmd_search": "Kërko", "cmd_placeholder": "Shkruaj për të gjetur një skedë ose veprim…",
    "cmd_none": "Asgjë nuk përputhet.", "cmd_hint": "Këshillë: Ctrl + K (⌘ K në Mac) e hap këtë nga kudo.",
    "cmd_lang": "Ndrysho gjuhën në {name}",
}
STRINGS["en"].update(_EN_C8)

# English only from here on (the app no longer offers Albanian; missing keys fall back to English)
STRINGS["en"].update({
    "health_title": "Data health: {n} thing(s) to check",
    "health_date_gaps": "**{n} {unit} have no rows at all**, though the days around them do (e.g. {examples}). "
                        "Check that the export covers the whole period.",
    "health_thin_period": "**{n} week(s) have far fewer rows than the weeks around them** (from {first}: {rows} "
                          "rows, usually about {typical}). Data may be missing.",
    "health_negatives": "**{n} negative values in {col}.** Fine if they are returns or refunds; otherwise "
                        "they lower the totals.",
    "health_duplicate_ids": "**{col} looks like a unique ID, but {n} value(s) appear more than once** "
                            "(e.g. {examples}). Possible double entries.",
    "health_future_dates": "**{n} row(s) are dated in the future** (latest {last}).",
    "health_zeros": "**{pct}% of rows have {col} = 0.** If 0 means \"not recorded\", averages will be too low.",
    "vs_same_weekday": "Compared with the same weekday a week earlier (like for like)",
    "cmp_last_28": "Last 4 weeks vs the 4 before (same weekdays)",
    "cmp_day_wow": "Latest day vs the same weekday last week",
    "guide": "Guide",
    "copy_summary": "Copy for Slack / email", "copy_format": "Format",
    "copy_fmt_slack": "Slack / Teams", "copy_fmt_email": "Email", "copy_fmt_plain": "Plain text",
    "kpi_subs_active": "Active subscriptions", "kpi_subs_churn": "Monthly churn",
    "kpi_items_low": "Items running low",
    "health_unit_days": "days", "health_unit_weeks": "weeks",
    "health_note": "Nothing is changed automatically. Use Fix data in the Data tab if something needs correcting.",
    "sheet_all": "All {n} sheets combined (adds a Sheet column)", "sheet_all_short": "all sheets",
    "recent_title": "Recent dashboards on this device", "recent_clear": "Clear list",
    "recent_sub": "Kept only in this browser. Each link reopens the dashboard with its settings; "
                  "for an uploaded file you are asked for the file again.",
    "recent_open": "Open this dashboard",
    "click_to_filter": "Click a bar to show only that one; click it again to show all.",
    "embed_title": "Embed a chart", "embed_part": "Show",
    "embed_help": "Paste this into a website, Notion or an intranet page. It shows a read-only copy of the "
                  "shared report (a snapshot, not live data).",
    "embed_kpis": "Key figures", "embed_trend": "Trend", "embed_top": "Top items",
    "embed_missing": "This part is not in the shared report.", "embed_made_with": "Made with TesseraAnalysis",
    # goals
    "goal_title": "Goal for {period}", "goal_sub": "Data up to {as_of}",
    "goal_progress": "**{actual}** of **{goal}** ({pct}% done, {elapsed}% of the period gone)",
    "goal_reached": "Goal reached", "goal_on_pace": "On pace: about {projected} by the end",
    "goal_behind": "Behind: about {projected} by the end",
    "goal_missed": "Period ended {short} short",
    "goal_needed": "{per_day} a day is needed for the {days} days left.",
    "goal_section": "Goal", "goal_period": "Period",
    "goal_p_month": "Month", "goal_p_quarter": "Quarter", "goal_p_year": "Year",
    "goal_amount": "Target", "goal_help": "The total you want to reach in the current month, quarter or year. "
                                         "The overview shows progress and whether you are on pace.",
    # notes
    "notes_section": "Notes", "notes_help": "Mark a date (a campaign, a price change, an outage). Notes show on the "
                                            "trend charts and in reports and saved links.",
    "notes_remove": "Remove this note", "notes_date": "Date", "notes_text": "Note",
    "notes_placeholder": "e.g. Summer campaign started", "notes_add": "Add note", "notes_marks": "Notes",
    "holidays_marks": "Public holidays", "holidays_country": "Show public holidays for",
    "holidays_none": "None",
    "hol_in_forecast": "Public holidays in the forecast period: {items}. The forecast itself does not adjust for "
                       "them, so allow for the difference.",
    "hol_usually": "in past years that {gran} was usually {pct}%",
    # customers
    "cust_title": "Customers", "cust_sub": "Grouped by when they last bought. A typical customer buys every {gap} days.",
    "cust_new": "New", "cust_active": "Active", "cust_at_risk": "Gone quiet", "cust_lost": "Lost",
    "cust_new_help": "First purchase in the last {gap} days.",
    "cust_active_help": "Bought before, and again in the last {gap2} days.",
    "cust_at_risk_help": "Last purchase {gap2} to {gap4} days ago.",
    "cust_lost_help": "No purchase for more than {gap4} days.",
    "cust_value_by": "Total {metric} by group", "cust_per_customer": "{metric} per active customer, by month",
    "cust_per_customer_short": "Per customer", "cust_quiet_list": "{n} customers who have gone quiet",
    "cust_download": "Download list",
    # discounts
    "disc_title": "Discounts", "disc_sub": "Sales with a value in {col} compared with sales at full price.",
    "disc_share": "Sales with a discount", "disc_value_per_sale": "Value per discounted sale",
    "disc_units_per_sale": "Units per discounted sale", "disc_avg": "Average discount",
    "disc_vs_full": "Compared with sales without a discount.",
    "disc_sub_orders": "Orders with a value in {col} compared with full-price orders.",
    "disc_share_orders": "Orders with a discount", "disc_value_per_order": "Value per discounted order",
    "disc_units_per_order": "Units per discounted order",
    "disc_caveat": "These are different orders, so the gap can come from who used the discount and what they "
                   "bought, not from the discount itself. To see what a discount changed, compare the same products "
                   "before and during the offer, and check the break-even in the What-if tab.",
    "disc_by_group": "Share of sales made at a discount, by {category} (%)",
    # seasonality
    "season_title": "Seasonal pattern", "season_sub": "100 = an average month or weekday",
    "season_month": "By month", "season_weekday": "By weekday",
    "season_note": "Values are per day and adjusted for overall growth, so a growing business does not make the "
                   "latest months look seasonal. Months need at least 13 months of data.",
    # profit
    "profit_title": "Profit by {category}", "profit_sub": "Revenue minus {col}.",
    "profit_sub_unit": "Revenue minus {col} × {qty}.",
    "profit_total": "Profit", "profit_margin": "Margin", "profit_best": "Best margin", "profit_worst": "Lowest margin",
    "profit_by": "Profit", "profit_share_vs": "Share of revenue vs share of profit",
    "profit_rev_share": "Revenue share", "profit_profit_share": "Profit share",
})
STRINGS["sq"].update(_SQ_C8)

# ---------------------------------------------------------------- orders, reconciliation, currency (phase 1)
STRINGS["en"].update({
    "rc_title": "How these numbers add up",
    "rc_sub": "{rows} grouped into {orders}. Net sales = gross sales − discounts − refunds; "
              "shipping and taxes are shown separately, as in Shopify and WooCommerce reports.",
    "rc_sub_rows": "{rows}. Each figure below is added up from the rows shown in the Data tab.",
    "rc_gross": "Gross sales", "rc_discounts": "Discounts", "rc_refunds": "Refunds",
    "rc_net": "Net sales", "rc_shipping": "Shipping", "rc_taxes": "Taxes", "rc_collected": "Total collected",
    "rc_fees": "Processing fees", "rc_fees_info": "Processing fees (not taken off above)",
    "rc_after_fees": "After fees",
    "rc_n_orders": "{n} orders", "rc_n_rows": "{n} rows", "rc_n_orders_one": "1 order", "rc_n_rows_one": "1 row",
    "rc_left_out": "Left out of every figure: {items}.",
    "rc_match": "Checked: this matches the order totals in your export ({total}).",
    "rc_diff": "This differs from the order totals in your export ({total}) by {diff} ({pct}%). Common causes: "
               "discounts on shipping, edited orders, or gift cards. Compare a few orders in your store admin.",
    "rc_partial": "A product or segment filter is on, so shipping, taxes and the check against your store's "
                  "totals are hidden: they belong to whole orders.",
    "rc_rates": "Discounts are {d}% of gross sales and refunds {r}%.",
    "rc_refund_timing": "Refunds count in the period of the original order, not the day they were paid back, "
                        "and are spread over the order's products in proportion to their value.",
    "ex_voided": "voided orders", "ex_refunded_in_full": "orders refunded in full", "ex_cancelled": "cancelled orders",
    "ex_failed_payment": "failed payments", "ex_not_captured": "payments not captured",
    "ex_not_a_sale": "withdrawals, transfers and conversions", "ex_outgoing_or_zero": "outgoing or zero payments",
    "ex_not_completed": "pending or incomplete payments",
    "cur_label": "Currency",
    "cur_help": "Amounts in different currencies are never added together. Pick the currency to analyse.",
    "cur_banner": "This file has amounts in {n} currencies ({codes}). They are never added together: every figure "
                  "here is in **{code}** only. Pick another currency in the sidebar.",
    "kpi_orders_help": "Distinct order IDs, not rows: an order with three products counts once.",
    "kpi_aov_help": "Net sales divided by the number of orders.",
    "kpi_returning_help": "Share of orders from customers who had already ordered earlier in this data. Customers "
                          "whose first order is before the data starts count as new.",
})
STRINGS["en"]["pd_dropped"] = ("Contact details not used by any analysis were removed when the columns were confirmed: "
                               "{cols}.")
STRINGS["en"]["rc_sub_plain"] = ("{rows} grouped into {orders}. The figure below is added up from the rows shown in "
                                 "the Data tab.")
