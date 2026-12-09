# Technical Architecture Review

*9 December 2026. Scope: how TesseraAnalysis is built today, what limits it, and which architecture it should move to.*

## 1. Current architecture

```
Browser ──websocket──▶ Streamlit server (Streamlit Community Cloud, US)
                         app.py (1,600-line script, reruns top-to-bottom on every interaction)
                           ├─ core/   pure pandas analytics (loading, cleaning, detection, templates,
                           │          metrics, forecast, anomalies, drivers, business, advanced, ...)
                           ├─ ai/     Groq client + validated JSON query plans
                           ├─ ui/     components, charts, PDF/Excel/PPT exports, i18n text
                           └─ outbound: Groq (AI questions), GitHub Gists (share links),
                                        Google Sheets (fetch), Sentry (errors, optional)
GitHub Actions ── weekly digest (owner's DIGESTS secret) ──▶ Resend email
Browser localStorage ── recent dashboards
```

**Facts that shape every decision:**

| Constraint | Value | Source |
|---|---|---|
| Streamlit Community Cloud memory | About 2.7 GB max, throttling from about 690 MB; 2 cores; may change without notice | [Streamlit docs](https://docs.streamlit.io/knowledge-base/deploy/resource-limits) |
| Sleep | After 12 hours without traffic; the next visitor waits for a cold start | [Streamlit forum](https://discuss.streamlit.io/t/why-do-my-deployed-streamlit-apps-go-to-sleep-after-24-hours-and-how-can-i-prevent-it/123337) |
| Hosting region | US only (no choice on the free plan) | — |
| One process for all visitors | All sessions share memory; one 100 MB upload with pandas copies can use 0.5–1 GB | estimate from pandas behaviour |
| Upload limit | `MAX_FILE_MB` in `core/loading.py` | code |

## 2. Strengths

- `core/` is UI-free and deterministic, and it is covered by 178 tests. It can be reused in any architecture, including a browser one.
- There is no database, no accounts and no stored uploads, so the security attack surface is small (see SECURITY_AND_PRIVACY_REVIEW.md).
- The AI boundary is clean: the model only produces a JSON plan, and a validator checks it.

## 3. Weaknesses

| # | Weakness | Effect | Fix |
|---|---|---|---|
| A1 | No domain model (orders, lines, customers, money) | KPIs at the wrong grain; every e-commerce feature is improvised | `core/commerce.py`: a normalised order and line model built once after template preparation (FEATURE_SPECIFICATIONS §1) |
| A2 | `app.py` monolith with shared module state | Hard to change safely; slow reruns | Split into `pages/` modules once A1 lands |
| A3 | Pipeline duplicated in `core/digest.py` | Fixes diverge (forecast choice, KPI text) | One `build_report(df, cfg)` function used by app, PDF and digest |
| A4 | Findings are f-strings with prose | Can't attach evidence, can't test wording rules | `Finding` dataclass with structured evidence (FEATURE_SPECIFICATIONS §4) |
| A5 | Uploaded data passes through a US server | GDPR transfer questions for EU merchants' customer data | Browser processing (see §4) or strict minimisation |
| A6 | Shared memory on a free host | A few large uploads at once can crash the app for everyone | Row cap with a clear message; drop unused columns early; `category` dtypes |
| A7 | Cold start after 12 hours of inactivity | First visitor from an ad or post waits | Accept it for now; the website (static) loads instantly and links to the app |

## 4. Server vs browser vs hybrid

### Options

| Option | How | Pros | Cons |
|---|---|---|---|
| **S. Stay on server Python (today)** | Streamlit on Community Cloud | Works now; all features; zero rework | Data leaves the user's device to a US server; memory shared; cold starts |
| **B1. Python in the browser (stlite / Pyodide)** | Same Streamlit app and `core/` code run with WebAssembly in the browser, served as static files (GitHub Pages) | **Uploaded data never leaves the device**; reuses most code; free static hosting; no shared memory | Big first download (Pyodide + pandas + plotly + statsmodels: tens of MB, cached after); slower calculations; some packages may not be available; AI questions still need a server call |
| **B2. Rewrite in JS with DuckDB-Wasm + Arrow + Web Workers** | New front end; SQL analytics in the browser | Fast on large files; strong privacy | Full rewrite of a tested Python core; DuckDB-Wasm memory is capped at 4 GB and browsers can be stricter, single thread unless the page is cross-origin isolated ([DuckDB docs](https://duckdb.org/docs/current/clients/wasm/troubleshoot.html)) |
| **H. Hybrid** | Browser version for upload analysis, server only for AI questions (sends schema + plan, not rows) and optional features | Best privacy with AI kept | Two deployment targets to maintain |

### Recommendation

1. **Now (phases 1–2): stay on the server**, and minimise data: keep only needed columns, never log rows, keep the AI
   data minimisation, and be precise in the privacy notice. The analytics gaps matter more to users than where
   the computation runs, and they are the same code in every option.
2. **Phase 3: build a B1 prototype (stlite) behind a separate URL**, because `core/` is already pure Python. Decide
   with measurements, not opinions:
   - first load on a mid-range laptop with cold cache ≤ 20 s, warm ≤ 5 s;
   - a 50,000-row Shopify export analysed in ≤ 10 s;
   - every `core/` test passing under Pyodide;
   - statsmodels available, or Holt-Winters replaced by a small NumPy implementation.
3. If the prototype passes, move to **H**: the static browser app becomes the main app ("your file never leaves your
   computer"), and the server only answers AI questions with the column schema. This is the strongest privacy claim
   in the market segment and costs nothing to host.
4. **Do not do B2** (a JS rewrite) unless B1 fails on performance. It discards the tested core for speed the target users
   (stores under 100k orders) don't need.

## 5. Storage for recurring features (briefing, Action Center)

There are no accounts and nothing stored on the server. The options for "remember last week":

| Option | Privacy | Works across devices | Complexity | Recommendation |
|---|---|---|---|---|
| Browser storage (IndexedDB/localStorage), aggregates only | Best: stays on device | No | Low | **Use first** |
| Downloadable "workspace file" (JSON of aggregates + actions) that the user re-uploads | Best | Yes, manually | Low | **Offer alongside** |
| Server storage with accounts | Needs GDPR processor terms, deletion, security | Yes | High | Only with a paid tier and legal review |

Store **aggregates only** (weekly KPI values, finding IDs, action statuses), never rows or customer identifiers. That
keeps the briefing useful without making the browser a customer database.

## 6. Email digest

Today it only works for the repository owner. Making it available to visitors requires storing visitors' email
addresses and a schedule, which means accounts or at least a subscription store, double opt-in, and unsubscribe handling.
Without stored data the source must be a public URL, which is unsuitable for business data. **Recommendation:** replace
the public promise with (a) a local "weekly briefing" that compares to last week when the user opens the app with this
week's export, and (b) a calendar reminder file (.ics) that the user adds themselves. Keep the owner digest as a self-host
feature documented in the README.

## 7. AI provider

| Topic | Finding | Recommendation |
|---|---|---|
| Groq free tier | Limits are per organisation and per model; exceeding them returns HTTP 429, not a charge ([Groq docs](https://console.groq.com/docs/rate-limits)). Third-party figures (about 1,000 requests/day) are **unverified**; one blog claims a cut on 14 Dec 2026 (**unverified**) | Keep the app's own caps (20 per visitor, 600 per day), which are below any reported limit. Show a friendly "AI busy" message on 429 (already handled). |
| Data retention | Groq offers **Zero Data Retention** in Data Controls ([Groq docs](https://console.groq.com/docs/your-data)) | **You need to turn ZDR on** in the Groq console. Then the privacy page can say so. |
| What is sent | Column names, types, ranges, and optionally the 5 most frequent values per text column | Never send sample values for columns detected as customer or email; P1 |
| Provider lock-in | One client module | Keep the plan-validation layer provider-neutral; any OpenAI-compatible endpoint can be added later |

## 8. Decisions recorded

| ID | Decision | Status |
|---|---|---|
| ADR-1 | Introduce a normalised commerce model (orders, lines, customers, money) in `core/commerce.py` | Proposed |
| ADR-2 | Findings become structured objects with evidence; text is rendered from them | Proposed |
| ADR-3 | Stay on server for phases 1–2; stlite prototype in phase 3 with measured go/no-go | Proposed |
| ADR-4 | Recurring features store aggregates locally in the browser only | Proposed |
| ADR-5 | No accounts and no server-side user data until a paid tier and a legal review exist | Proposed |
