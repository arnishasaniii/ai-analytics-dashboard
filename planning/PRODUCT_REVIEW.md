# TesseraAnalysis — Product Review

*Review date: 9 December 2026. Based on the code at commit `afc51d0`+ (Streamlit 1.68), the 178 automated tests,
and the live deployment. Every claim about the code below points to the file it comes from.*

## 1. Verdict in one paragraph

TesseraAnalysis is a capable **general spreadsheet analyser** with an unusually honest analytical core: deterministic
calculations, an AI that cannot run code, robust anomaly detection, exact change decompositions, and careful handling of
incomplete periods. It is **not yet an e-commerce business-intelligence product**. The headline numbers a store owner
looks at first — orders, average order value, units, returning-customer rate, net vs gross sales — are missing or
computed at the wrong grain (rows instead of orders). Several findings use causal or prescriptive language the data
cannot support, the customer and discount analyses rest on simplifications that matter for real stores, and the weekly
email that the website advertises is in practice only usable by the repository owner. None of this requires a rewrite:
the `core/` layer is clean, pure pandas and well tested, so the gap is a focused **e-commerce data model, a financial
reconciliation layer, and an evidence model for findings** on top of what exists.

## 2. What is genuinely strong (keep and build on)

| Strength | Where | Why it matters |
|---|---|---|
| AI never executes code; plans are validated against real columns, an allow-list of operations, and limits | `ai/query_plan.py`, `ai/groq_client.py` | A real, defensible difference from ChatGPT/Claude/Julius, which run model-written code |
| Incomplete periods excluded from comparisons; daily data compared to the same weekday | `core/metrics.py` (`aggregate_periods`, `period_over_period`) | Prevents the most common "fake drop" in small-business dashboards |
| Exact additive "why did it change" decomposition, only for summed metrics | `core/drivers.py` | Numerically honest; the docstring states the limitation |
| Robust anomaly detection: log scale, rolling median, weekday effect removed, MAD z-score | `core/anomalies.py` | Statistically sound and resistant to the spike itself |
| Data-health checks (gaps, thin periods, negatives, duplicate IDs, future dates) | `core/health.py` | Points at data problems instead of reporting them as business changes |
| Visible cleaning report | `core/cleaning.py` | Transparency about what was changed |
| Export layouts with quirk handling (Shopify line revenue, Stripe failed payments, Amazon cancellations) | `core/templates.py` | The start of the reconciliation layer this review asks for |
| Pure analytics layer separated from UI | `core/` has no Streamlit imports except text helpers | Makes the browser-based option realistic (see architecture review) |
| Privacy posture: no accounts, no stored uploads, no tracking cookies, no Google Fonts | throughout | A genuine differentiator for EU merchants and agencies |

## 3. Implementation inventory

Legend: **V** fully implemented and verified · **I** implemented, needs improvement · **P** partial · **N** planned/not
implemented · **X** unnecessary or potentially harmful to the product as now positioned.

### 3.1 Data ingestion and preparation

| Feature | Status | Evidence and notes |
|---|---|---|
| CSV / TSV / Excel / multi-sheet / Google Sheets loading, header-row detection, encodings | **V** | `core/loading.py`; tested. Google Sheets fetch is host-locked to `docs.google.com` (no SSRF). |
| Cleaning (names, types, duplicates, empty rows) with report | **V** | `core/cleaning.py`. Caveat: exact duplicate rows are removed — correct for accidental duplication, but two genuinely identical line items in one order would be merged. Should be reported per-order, not silently. |
| Mixed time-zone offsets | **V** (fixed this week) | `core/detection.py::_parse_dates` keeps local clock time. |
| Column auto-detection | **I** | `core/detection.py`. Heuristic; works on demos. Transaction-ID-like text can be parsed as dates (seen with Etsy `t1/t2` IDs in tests). |
| Shopify orders export | **I** | `core/templates.py::_prepare_shopify`. Line revenue = price × qty − line discount; voided/refunded orders dropped. **Gaps:** partial refunds (`Refunded Amount`) ignored; refunded orders removed from the *order* date rather than reflected at refund date; shipping/tax/order-level discounts not reconciled to `Total`; multi-currency not handled; behaviour verified only against a hand-made fixture, **not a real export**. |
| WooCommerce | **P** | Template expects the WooCommerce Analytics *Orders* download (`Product(s)` is one text cell per order). Product-level analysis, units per product, and basket analysis are therefore wrong or impossible for WooCommerce today. No support for the common order-export plugins' line-item layout. |
| Stripe, PayPal, Etsy, Amazon, Square, Lightspeed, Xero, QuickBooks, Google/Meta Ads | **I** | Recognised and mapped; quirk handling for Stripe/PayPal/Amazon. All validated only on synthetic fixtures. |
| Currency handling | **N** | Amounts in different currencies are summed (the Amazon fixture adds USD and EUR). No detection, warning, or split. **Financially incorrect for EU/US cross-border sellers.** |

### 3.2 KPIs and overview

| Feature | Status | Evidence and notes |
|---|---|---|
| Headline KPI cards with sparkline and change vs last complete period | **I** | `core/analysis.py::build_kpis`. Generic: *Total metric*, *Records* (= rows), *Category count*, *Average per record*. For e-commerce, *Records* counts **line items, not orders**, and *Average per record* is **not AOV**. Orders, AOV, units, returning-customer rate, net vs gross are absent even though `order_col`, `quantity_col`, and `entity_col` are already mapped. |
| Summary paragraph, copy for Slack/email | **V** | `core/summary_text.py`. |
| Period-over-period comparison | **V** | Last two complete periods only; no "same period last year" in the headline (available in Compare tab). |
| Goal pacing | **I** | `core/business.py::goal_status`. Linear pro-rata projection by calendar day; ignores weekday pattern and seasonality, and treats the last (possibly partial) day as complete. Adequate for a first version; label it "straight-line projection". |

### 3.3 Findings ("insights")

| Finding | Status | Notes |
|---|---|---|
| `period_change` | **I** | Any decline is labelled **Risk**, even −0.4% that is well inside normal week-to-week noise. No noise threshold, no sample size. |
| `top_category` / `bottom_category` | **I / X** | "Weakest … 5× below top performer" is labelled **Risk**. A long-tail product being small is not a business risk. Remove or demote to Info. |
| `best_grower` / `worst_decliner` | **I** | First half vs second half of the whole date range: confounded by seasonality for >1-year files and **no minimum volume** (a product going from 2 to 20 sales "grew fastest" at +900%). |
| `top_segment` | **X** as worded | Uses mean per *row*, then recommends "prioritise or extend" — prescriptive language with no evidence of causality. |
| `high_ratio` | **I** | Generic; rarely meaningful for e-commerce. |
| Anomaly findings | **V** | Sound method (`core/anomalies.py`). |
| Customer findings | **I** | See 3.4. |
| Discount finding | **I / harmful wording** | See 3.5. |
| Evidence ("Show data") on findings | **P** | Most findings attach a data table; none state method, sample size, period, data-quality caveats, or reliability. There is no distinction between observation, decomposition, association, and explanation. |

### 3.4 Customer intelligence

| Feature | Status | Notes |
|---|---|---|
| New / active / gone quiet / lost groups | **I** | `core/business.py::customer_groups`. One **store-wide** median purchase gap (clipped to 7–120 days) is applied to every customer. A customer who buys every 3 weeks and one who buys twice a year get the same threshold — exactly what the brief asks to avoid. Customers whose first order predates the file are counted as "new" (left-censoring). One-time buyers are classified with a repeat-buyer rhythm. |
| "Good customers gone quiet" list | **I** | Useful and actionable; inherits the issues above. Downloadable list contains customer identifiers (fine locally; see privacy review). |
| Monthly cohort retention | **V** | `core/advanced.py::retention_cohorts`; future cells masked. |
| Repeat-purchase rate | **P** | Computed as "active in more than one month", not "placed a second order". |
| RFM, CLV, purchase-interval distribution, concentration risk, returning-customer revenue share | **N** | |

### 3.5 Discounts and pricing

| Feature | Status | Notes |
|---|---|---|
| Discount effect | **I — wording harmful** | `core/business.py::discount_effect`. Compares *rows* with vs without discount; first discount-like column wins. For Shopify this picks `Discount Amount`, which is order-level and filled only on each order's first line, so the comparison is biased. The finding then concludes discounts "**pay for themselves**" if revenue per row is higher — a causal and financial claim from a descriptive, mix-confounded comparison, ignoring margin. |
| What-if / break-even volume | **V** | `core/whatif.py`; scenarios labelled as such. |
| Price / volume / mix bridge | **V** | `core/advanced.py::price_volume_mix`. |
| Profit by product | **I** | Requires a cost column; per-unit vs total cost guessed; no reconciliation to shipping/fees. |

### 3.6 Forecasting

| Aspect | Status | Notes |
|---|---|---|
| Methods | **I** | Linear trend and damped Holt / Holt-Winters (`core/forecast.py`). |
| Model selection | **I — has a bug** | One hold-out split (2–6 points), MAE. **No naive or seasonal-naive benchmark.** The Holt-Winters label in the backtest (fit on fewer points) can differ from the label of the full fit (`Holt (trend)` vs `Holt-Winters (seasonal)`), so `best_forecast` in `app.py` looks up the wrong key and silently falls back to linear. |
| Intervals | **I** | Linear band ignores parameter uncertainty and autocorrelation (too narrow). HW simulation is reasonable. |
| Insufficient-data handling | **P** | Linear runs from 4 points, HW from 10; there is no "not enough history to forecast reliably" state and no accuracy shown to the user. |
| Missing periods | **I** | Summed series fill empty periods with 0 — indistinguishable from "store closed" vs "data missing". |
| Holiday note in forecast | **V** | Descriptive only and labelled as such. |

### 3.7 Recurring value

| Feature | Status | Notes |
|---|---|---|
| Saved views (settings in a link) | **V** | `core/saved.py`; validated, versioned. |
| Alerts | **V** | Rules travel with the saved view. |
| Weekly email digest | **P — misrepresented** | `scripts/send_digest.py` runs on the **owner's** GitHub Actions from a `DIGESTS` secret. A normal visitor cannot subscribe. It also only works for demo data or **public** Google Sheets (business data must be made public). The website task pages written this week say "get a free weekly email" — that overstates what a visitor can do and must be corrected (P0). |
| Recent dashboards | **V** | Browser localStorage only. |
| Action tracking / history between weeks | **N** | |

### 3.8 AI ("Ask your data")

| Aspect | Status | Notes |
|---|---|---|
| Question → validated JSON plan → pandas | **V** | Strong. |
| Follow-ups, comparison periods ("vs last year"), KPI vocabulary (AOV, returning rate) | **N / P** | The plan language has no concept of orders vs rows, no period-vs-period comparison of two ranges, no business metrics. |
| Optional, degrades gracefully | **V** | |
| Sample values may include customer emails | **I (privacy)** | `ai/groq_client.py` sends the 5 most frequent values per text column when the user opts in, including the customer column. |

### 3.9 Exports and sharing

| Feature | Status | Notes |
|---|---|---|
| PDF, Excel, PowerPoint, CSV | **V** | Tested (PDF text extraction tests). Inherit KPI issues above. |
| Share link (unlisted gist, no rows) | **V** | Needs `GIST_TOKEN`; snapshot validated on load. |
| Embeds | **V** | |

### 3.10 Possibly unnecessary for the chosen focus

| Item | Recommendation |
|---|---|
| Albanian translation strings (`STRINGS["sq"]`, ~500 lines in `ui/i18n.py`) | Dead since the app became English-only. **Remove (needs your approval — it deletes a feature).** |
| FMCG mode, HR, finance-budget, inventory, marketing demos | Keep working, but move out of the first screen; they dilute the e-commerce message. Not removed. |
| `bottom_category` and `top_segment` findings | Demote to Info / reword (not removed). |
| Chart builder ("Explore") | Keep; low cost, useful for power users. |

## 4. Technical debt

1. **`app.py` is a 1,600-line top-to-bottom script** with ~70 nested functions sharing module state. Every new
   e-commerce feature touches it. Highest maintainability risk. Split into page modules *after* the KPI layer exists,
   not before (see backlog).
2. **No domain model.** Everything flows through one `ColumnConfig` with one metric column. An e-commerce store needs
   at least `order`, `line`, `customer`, `money` concepts. This is the root cause of most findings in §3.
3. **Generic findings engine** mixes descriptive statistics with prescriptive text in f-strings; no structured evidence.
4. **Duplicated analysis paths**: `core/digest.py` re-implements parts of the app's pipeline (forecast choice, KPI text);
   bugs fixed in one place can survive in the other.
5. **Dead i18n** (see above) and per-language text inside `ai/groq_client.py`.
6. **Dependencies**: `statsmodels` (heavy) is only used for Holt-Winters; acceptable now, relevant for a browser build.
   `sentry-sdk` is optional. No unnecessary dependencies found otherwise.

## 5. Strategic assessment

**Market reality (see COMPETITIVE_ANALYSIS.md):** Shopify's own analytics now answers natural-language questions through
Sidekick and, since April 2026, shows daily automated insights on the dashboard, at no extra cost. A Shopify-only store
owner therefore already has "free, proactive, AI-assisted analytics". TesseraAnalysis cannot win on *free* or on *AI*.

**Where it can realistically win:**

1. **Numbers you can trace.** Every figure reconciles to source rows, with stated inclusions/exclusions and a reliability
   label. No competitor in the free/low-cost tier does this well. This is the core moat and needs the reconciliation
   layer and evidence model to be real rather than a claim.
2. **WooCommerce.** WooCommerce's built-in Analytics is far thinner than Shopify's; paid tools (Metorik) start around
   $20–25/month. A free, transparent WooCommerce analyser has a clearer gap than a Shopify one.
3. **Multi-channel small sellers** (Shopify + Etsy + Amazon + PayPal/Stripe). Native tools see one channel; paid tools
   that combine channels are expensive. Combining exports is something TesseraAnalysis can do with no integrations.
4. **No store access required.** Agencies, bookkeepers, and consultants analysing *client* exports cannot always
   install apps or obtain admin access. Upload-only, nothing stored, is a real advantage for them — an under-served
   secondary audience worth testing.
5. **Customer re-engagement lists based on each customer's own rhythm** — actionable, but only once the per-customer
   interval model exists.

**Recommendation:** keep Shopify + WooCommerce as the target, but lead with **WooCommerce and multi-channel sellers**
in marketing, and treat Shopify-only stores as a market where TesseraAnalysis must beat native analytics on
transparency and customer intelligence, not on breadth.

## 6. Top recommendations (details in the roadmap and specifications)

| # | Recommendation | Priority |
|---|---|---|
| 1 | Correct the public claims about the weekly email (website task pages, guide) | P0 |
| 2 | Add an e-commerce data model: order-level KPIs (orders, AOV, units, new vs returning, net sales) computed at the right grain | P0 |
| 3 | Financial reconciliation panel: gross → discounts → refunds → net, shipping/tax shown separately, included/excluded rows, currency check | P0 |
| 4 | Rewrite the discount finding to descriptive language at order level, within-product, with margin when available | P0 |
| 5 | Fix forecast selection bug; add naive/seasonal-naive benchmarks, rolling-origin backtest, "not enough data" state | P0 |
| 6 | Evidence model for findings (type, period, sample size, method, caveats, reliability with explicit rules) | P1 |
| 7 | Noise threshold for period-change findings; minimum volume for growth findings | P1 |
| 8 | Per-customer purchase-interval model for "gone quiet", with insufficient-history handling | P1 |
| 9 | WooCommerce line-item export support (and validate Shopify) using **real** exports | P0 for validation, P1 for Woo layouts |
| 10 | Local-first weekly briefing and Action Center (browser storage, no accounts) | P2 |
| 11 | Split `app.py` into page modules once the KPI layer lands | P2 |
| 12 | Browser-based processing prototype (stlite/Pyodide) behind a flag, decided on measurements | P3 |

## 7. Decisions needed from you

1. **Real exports.** I need one anonymised real Shopify orders export and one WooCommerce export (or permission to
   generate them from a free development store). Without them, platform support remains "validated on fixtures only".
2. **Albanian strings removal** (dead code) — approve or keep.
3. **Weekly email**: accept that, without accounts, the recurring experience will be local-first (in the browser), and
   that email delivery for visitors needs stored email addresses (see architecture review).
4. **Groq Zero Data Retention**: turn it on in the Groq console (your account; I cannot).
5. **Legal**: a short review of Terms/Privacy for EU processor obligations when merchants upload customer data
   (see security and privacy review). This needs a human with legal knowledge.
