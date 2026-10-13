# Stratum *(working name)*

Drop in a spreadsheet, get the analyst's read.

Upload any CSV or Excel file and the app cleans it, shows you exactly what the
cleaning changed, builds a dashboard (KPIs, written findings, charts, forecast,
anomalies) and lets you ask questions in plain English or Albanian. Everything
can be exported as a branded PDF, a formatted Excel workbook or a clean CSV.

> **Screenshots:** _placeholder. Add `docs/overview.png`, `docs/findings.png`
> and `docs/ask.png` and reference them here._

## What it does

| Step | What happens |
|---|---|
| **Upload** | CSV (any encoding/delimiter) or Excel, or one of two bundled demo datasets (FMCG sales, HR workforce). |
| **Confirm columns** | The app guesses the date, main metric and grouping columns; you correct them once. The mapping is remembered for files with the same layout. |
| **Dashboard** | KPI cards with change vs the previous *complete* period and sparklines; Risk / Opportunity / Info finding cards; trend, breakdown, segment, ratio and forecast views; removable filter chips. |
| **Ask your data** | Questions in plain language become a validated query plan that runs locally with pandas. |
| **Export** | Branded PDF (cover, KPIs, findings, charts, page numbers), Excel (Summary, Findings, Data, Data quality sheets), cleaned CSV. |

Two modes: **FMCG / retail** recognises commercial columns (revenue, units,
accounts, campaigns, stock) and normalises common aliases. **General** leaves
column names alone and works on any dataset. The mode is detected automatically
from the column names and can be switched in the sidebar.

### Analysis details

- **Cleaning is transparent.** Duplicates removed, empty rows and columns, date and
  number conversions, alias renames and missing values per column are all listed
  in the *Data quality* panel. Missing numbers stay blank (never silently 0).
- **Date detection** only looks at text columns and needs ≥ 80% of values to parse.
- **Period-over-period** comparisons skip an incomplete last period and say so.
  Granularity (day / week / month / quarter) is chosen automatically and can be changed.
- **Anomalies** are found with a robust z-score on residuals from a rolling median
  (log scale, weekday-adjusted for daily data).
- **Forecasts:** a linear baseline plus Holt-Winters (seasonal when there are two full
  seasons of history). A hold-out backtest picks the default and is shown to the user,
  with an uncertainty band and an honest caveat.
- **Languages:** English and Albanian (Shqip) for all UI text, findings, PDF and Excel.

## Privacy

- Uploaded files are processed in memory for the current session. They are not
  written to disk and are not sent to any third party.
- **AI is optional.** It can be switched off in the sidebar, or for the whole
  deployment with the `DISABLE_AI` secret.
- **What the AI provider (Groq) receives when you ask a question:** your question,
  column names, column types, numeric min/max, date range, distinct-value counts
  and row count.
- **Only if you turn on "Send sample values to AI":** up to 5 example values per
  text column (sanitised and truncated to 40 characters) and the computed answer
  table (max 20 rows), so the AI can phrase the answer.
- **Never sent:** the file, full rows, or any API key. The AI never runs code: it
  returns a JSON query plan that is validated against the real columns and then
  executed by the app's own pandas code. Answers are stripped of links and images.
- The Groq key from server secrets is used only on the server and never rendered
  into the page.
- Saved column mappings contain column names and choices only, never data.

## Run locally

Requires Python 3.11+.

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
streamlit run app.py
```

Optional secrets: copy `.streamlit/secrets.example.toml` to
`.streamlit/secrets.toml` and fill in what you need. `secrets.toml` is git-ignored;
never commit it.

Run the tests:

```bash
python -m pytest
```

Regenerate the demo datasets and test fixtures (deterministic):

```bash
python scripts/make_sample_data.py
```

## Deploy (Streamlit Community Cloud)

1. Push this repository to GitHub.
2. On share.streamlit.io choose **New app**, pick the repo and set **Main file path** to
   `app.py`. (`analyse.py` still works as a thin shim for existing deployments.)
3. Under **Advanced settings** pick Python **3.12** (pandas 3 needs 3.11+).
4. Paste your secrets (see `.streamlit/secrets.example.toml`) into **Secrets**.
   Use a long random password if you enable the password gate.
5. Deploy. The theme comes from `.streamlit/config.toml`.

Notes: saved column mappings live in `profiles/` on the server, which is reset when
Cloud restarts the app; users can export and import mappings as JSON. The password
gate rate-limits wrong attempts per browser session. For stronger protection put the
app behind your platform's authentication.

## Project structure

```
app.py                  entry point and page layout
analyse.py              backwards-compatible shim -> app.py
core/                   loading, cleaning, detection, metrics, insights, anomalies,
                        forecast, analysis (filters + KPIs), profiles, auth
ai/                     query_plan (validated JSON plans run with pandas), groq_client
ui/                     theme (palette, Plotly template, CSS), components, charts, i18n
reports/                pdf (fpdf2 + matplotlib, DejaVu font), excel (xlsxwriter)
data/samples/           bundled demo datasets
tests/                  pytest suite + fixtures (FMCG, HR, messy)
```

## Background

I built this after an internship at Coca-Cola HBC Kosovo, where much of the work
was building reports and dashboards by hand. The goal is a tool that works the way
a senior analyst thinks: clean first, summarise the KPIs, find the trend, flag the
outliers, recommend action.

## Stack

Python, Streamlit, pandas, NumPy, Plotly, statsmodels, Groq API, fpdf2, matplotlib,
XlsxWriter.
