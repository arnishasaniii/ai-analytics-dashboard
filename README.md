# TesseraAnalysis

**Your data, read like an analyst would.** Free, no sign-up.

Upload a CSV or Excel file, or paste a Google Sheets link. TesseraAnalysis cleans the
data, shows exactly what the cleaning changed, builds a dashboard with written findings,
and answers questions in plain English. Everything can be exported as a
branded PDF, a formatted Excel workbook or a clean CSV.

![TesseraAnalysis demo](docs/img/demo.gif)

| Overview | Compare two periods |
|---|---|
| ![Overview](docs/img/overview_light.webp) | ![Compare](docs/img/compare_dark.webp) |
| **Ask your data** | **Bought together** |
| ![Ask your data](docs/img/ask_light.webp) | ![Basket analysis](docs/img/basket_light.webp) |
| **Customers** | **Trends, holidays and notes** |
| ![Customers](docs/img/customers_light.webp) | ![Trends with public holidays and a note](docs/img/trends_light.webp) |

## Features

| Area | What you get |
|---|---|
| **Import** | CSV (any encoding or delimiter), Excel with a sheet picker (or all sheets combined, with a *Sheet* column), public Google Sheets links. Title lines above the real header are skipped automatically. Eight sample datasets to try in one click (FMCG, e-commerce, marketing, finance, HR, inventory, SaaS subscriptions, restaurant till). |
| **Cleaning** | Duplicates, dates, numbers and missing values handled; every change is listed in the *Data quality* panel. Missing numbers stay blank, never silently 0. A *Data health* check flags likely mistakes: days or weeks with missing rows, negative quantities, repeated IDs, future dates. |
| **Overview** | KPI cards with change vs the previous *complete* period (daily data: vs the same weekday last week) and sparklines, a written summary with *Copy for Slack / email*, Risk / Opportunity / Info finding cards, trend and top-groups charts. Subscription lists get MRR, active subscriptions and churn; stock lists get items running low; till data gets the busiest hours. |
| **Compare** | Last 30/90 days, last 4 weeks vs the 4 before (same weekdays), latest day vs the same weekday last week, last month vs the same month last year, year to date vs last year, or custom dates. Biggest movers, and a price / volume / mix breakdown of revenue changes. |
| **Why did it change?** | Under every period comparison: which groups drove the change, how much each one explains, and what partly offset it. |
| **What if** | Change price and volume (with an optional price sensitivity), override single groups, and see the new total next to today's, plus the volume needed to break even on a price cut. |
| **Compare two versions** | Load an older or newer copy of the same file to see new, gone and changed rows by group. |
| **Breakdowns** | Groups and segments, share of total, an 80/20 view, heatmaps, first-half vs second-half growth. |
| **Trends** | Moving average, anomaly markers, and a forecast: linear baseline or Holt-Winters, picked by a backtest, with an uncertainty band. |
| **Customers** | New, active, gone quiet and lost customers (based on how often your customers usually buy), value per customer over time, a downloadable list of good customers who have gone quiet, and monthly cohorts: who comes back, and when. |
| **Profit and discounts** | With a cost column (total or per unit): profit and margin per product, and products that bring revenue but little profit. With a discount column: discounted vs full-price orders (described as a comparison, not a cause) and a break-even calculator. |
| **Seasonality and holidays** | The repeating pattern by month and weekday, adjusted for overall growth; public holidays for 13 countries (Kosovo, Albania, the region, the EU, UK, US, Türkiye) marked on the trend charts, and a note under the forecast when a coming period has a holiday, with how that holiday's period went in past years. |
| **Explore** | Build any chart from your columns (bar, line, area, scatter, box; split by a category). |
| **Ask your data** | Plain-language questions become a validated query plan that runs locally with pandas; answers come with a chart, the calculation steps and a copy button. |
| **Budget, marketing, baskets** | Budget vs actual variance; return on ad spend and cost per conversion by channel; products bought together (lift). |
| **Subscriptions** | From one row per subscription (start, cancel date, monthly amount): MRR over time, ARR, new vs cancelled MRR and monthly churn. |
| **Stock and opening hours** | Weeks of stock cover per item (out, low, healthy, overstocked) when there is a stock column; a weekday × hour heatmap when dates include times. |
| **Targets and goals** | Set a target per period and see on-track / off-track with a run-rate projection; or a goal for the month, quarter or year with progress, pace and what is needed per day (also in the self-hosted weekly email). |
| **Notes** | Mark dates (a campaign, a price change, an outage). Notes appear on the trend charts, in the PDF and slides, and in saved links. |
| **Fix data** | Rename, change types, fill or drop missing values, remove columns, join a second file; every step can be undone. Exports from Shopify, WooCommerce, Etsy, Amazon Seller Central, Stripe, PayPal, Square, Lightspeed, Xero, QuickBooks, Google Ads and Meta Ads are recognised, with their quirks handled (Shopify line revenue, Stripe failed payments, cancelled Amazon orders). |
| **Export & share** | Branded PDF, PowerPoint slides, formatted Excel (Summary, Findings, Data, Data quality), cleaned CSV, read-only share links (summary only, never rows), and embed codes that put a single chart or the key figures from a shared report on another page. |
| **Saved views & alerts** | Save the current dashboard (filters, mapping, fixes, goal, notes) as a link; recent dashboards are listed on the start page (kept only in your browser); set alerts such as "tell me if sales drop more than 10%"; if you run your own copy, a free weekly email digest (see below). |
| **Clickable charts** | Click a bar in a top-groups chart to filter the whole dashboard to it (shown as a filter chip); click again to clear. |
| **Keyboard** | `Ctrl/⌘ + K` opens a command bar (jump to a tab, start over), `Alt + 1…9` switches tabs, `/` focuses the question box, `?` lists the shortcuts. |
| **Everywhere** | Light and dark mode, works on phones, readable contrast (WCAG AA), keyboard focus outlines, text descriptions of charts for screen readers. |

## Free by design

Everything runs on free services:

- **Hosting:** Streamlit Community Cloud.
- **AI:** Groq's free tier. To keep it free for everyone, AI questions are capped per
  visitor per day and in total per day (both configurable). When the cap is reached
  the AI pauses until tomorrow; everything else keeps working. The written summary and
  all findings are computed without AI, so they cost nothing.
- **No paid analytics:** anonymous usage counts are kept in memory and shown only to the
  owner (`?admin=<ADMIN_TOKEN>`). Optionally, the same anonymous events can go to
  [GoatCounter](https://www.goatcounter.com) (free, no cookies): set `GOATCOUNTER_CODE` and
  `GOATCOUNTER_TOKEN` in the app secrets, and put your code in the `goatcounter` meta tag of
  `docs/index.html` to count website visits too.
- **Feedback:** a link to GitHub issues, or any free form via `FEEDBACK_URL`.
- **Share links:** stored as unlisted GitHub Gists (free) with a token that only has the `gist` scope (`GIST_TOKEN`).
- **Error reports:** Sentry's free tier (`SENTRY_DSN`), with messages and data stripped before sending.
- **Website for search engines:** `docs/index.html`, a plain-language guide (`docs/guide.html`) and an
  examples gallery (`docs/examples.html`, each example opens the app with `?sample=<name>`), served free by
  GitHub Pages, with `docs/sitemap.xml`.
- **Automatic checks:** GitHub Actions runs the test suite on every push (`.github/workflows/tests.yml`) and
  opens the public app every 6 hours to wake it and check it loads (`.github/workflows/uptime.yml`); a failed
  run makes GitHub email the repository owner. Set the `APP_URL` secret if the app moves. GitHub pauses
  scheduled workflows after 60 days without commits; re-enable them in the Actions tab if that happens.
- **Public holidays:** the open-source `holidays` package, no API key.

Limits: files up to 25 MB and 500,000 rows.

## Privacy

- Files and sheets are processed in memory for the visitor's session. They are not
  written to disk and not sent to any third party.
- **What the AI provider (Groq) receives when someone asks a question:** the question,
  column names, column types, numeric min/max, date range, distinct-value counts and
  row count.
- **Only if "Send sample values to AI" is switched on:** up to 5 example values per text
  column (sanitised, max 40 characters) and the computed answer table (max 20 rows).
- **Never sent:** the file, full rows, or any API key. The AI never runs code: it returns
  a JSON query plan that is checked against the real columns and executed by the app's
  own pandas code. Answers are stripped of links and images.
- Visitors are counted by a salted one-way hash, never by name or raw IP address. No
  tracking cookies. If GoatCounter is switched on, only the event name (for example
  `export_pdf`) and that hash are sent: no IP address, file names or data.
- Saved column mappings contain column names and choices only, never data.
- Google Sheets import only accepts `docs.google.com` links.

The in-app *Privacy* and *Terms* pages say the same in plain language.

## Run locally

Requires Python 3.11+.

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
streamlit run app.py
```

Optional secrets: copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml`
and fill in what you need. `secrets.toml` is git-ignored; never commit it.

Tests and demo data:

```bash
python -m pytest
python scripts/make_sample_data.py
```

## Deploy (Streamlit Community Cloud, free)

1. Push this repository to GitHub.
2. On share.streamlit.io choose **New app**, pick the repo, set **Main file path** to
   `app.py` and, under **Advanced settings**, Python **3.12**.
3. Paste your secrets into **Secrets** (see `.streamlit/secrets.example.toml`). The app is
   open to everyone: there is no sign-in.
4. Deploy. Later pushes to `main` redeploy automatically.

Website: in the GitHub repository go to **Settings → Pages**, choose *Deploy from a branch*, branch
`main`, folder `/docs`. The page appears at `https://<user>.github.io/<repo>/`.

Notes: the free tier has about 1 GB of memory and the app sleeps after a few days
without visitors (the first visit wakes it). Usage counts and saved column mappings
reset when the app restarts; users can export and import mappings as JSON.

## Project structure

```
app.py                  entry point and page flow
analyse.py              backwards-compatible shim -> app.py
core/                   loading, cleaning, detection, metrics, insights, anomalies, forecast, business
                        (goals, customer groups, discounts, seasonality, holidays, profit), health,
                        advanced (compare, price/volume/mix, 80/20, cohorts), analysis,
                        profiles, usage limits, auth
ai/                     query_plan (validated JSON plans run with pandas), groq_client
ui/                     theme (light/dark tokens, chart templates, CSS), components, charts,
                        views (compare, explore, retention), views_biz (goals, notes, customers, discounts,
                        seasonality, profit), recent (device history), i18n (English; Albanian kept but switched off)
scripts/                send_digest (weekly email), uptime_check (wake + check the public app),
                        make_sample_data
reports/                pdf (fpdf2 + matplotlib, DejaVu font), slides (python-pptx), excel (xlsxwriter)
data/samples/           demo datasets (FMCG, e-commerce, marketing, finance, HR, inventory,
                        SaaS subscriptions, restaurant till)
tests/                  pytest suite + fixtures
```

## Background

I built this after an internship at Coca-Cola HBC Kosovo, where much of the work was
building reports and dashboards by hand. The goal is a tool that works the way a senior
analyst thinks: clean first, summarise the KPIs, find the trend, flag the outliers,
recommend action, and make that free for anyone.

## Stack

Python, Streamlit, pandas, NumPy, Plotly, statsmodels, Groq API, fpdf2, matplotlib,
XlsxWriter, python-pptx.

## Weekly email digest

For people who run their own copy of TesseraAnalysis (it sends from your GitHub account, to addresses you list). Visitors of the public app cannot subscribe. Get a short summary (key figures, written summary, alerts, top findings) every Monday, free:

1. In the app, set up the dashboard (a demo dataset or a public Google Sheet), add any alerts in the sidebar, then use **Save view → Create link** and copy the link.
2. Create a free [Resend](https://resend.com) account and an API key.
3. In this GitHub repository, open **Settings → Secrets and variables → Actions** and add:
   - `DIGESTS`: `[{"view": "<your saved-view link>", "to": ["you@example.com"], "only_on_alert": false, "pdf": true}]`
     (`"pdf": true` attaches the same PDF report the app exports)
   - `RESEND_API_KEY`: your Resend key
   - `DIGEST_FROM` (optional): a sender on a domain verified in Resend. Without one, Resend's test sender only delivers to your own Resend account address.
   - `APP_URL` (optional): the public app address, for the "Open the dashboard" button
4. The **Weekly digest** workflow runs every Monday at 07:00 UTC; run it by hand from the **Actions** tab to test.

Each email has the alerts, the goal's progress (if the saved view has one), a *Since last week* box (the last 7 days against the 7 before, with the groups that moved most), the key figures, a small bar chart of recent periods, the summary and the top findings.

Uploaded files are never stored, so views built on an uploaded file can't be emailed. Try it locally without sending anything:
`python scripts/send_digest.py --dry-run` (writes the emails to `digest_out/`).
