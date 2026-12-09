# Product Roadmap

*9 December 2026. Priorities: **P0** wrong numbers, false claims or security bugs: fix first · **P1** core value for
the target users · **P2** retention and differentiation · **P3** strategic bets. Effort assumes one developer working with
an AI assistant: S ≤ 1 day, M 2–4 days, L 1–2 weeks. Full task list with dependencies: IMPLEMENTATION_BACKLOG.md.*

## Phase 1: Trustworthy numbers (weeks 1–4)

Goal: a Shopify or WooCommerce merchant can upload an export and get the same headline numbers as their store admin,
with every exclusion explained, and no finding claims more than the data shows.

| ID | Task | P | Value | Effort | Outcome |
|---|---|---|---|---|---|
| 1.1 | Fix Excel formula injection | P0 | Security | S | Data cells never become formulas |
| 1.2 | Correct website and app claims about the weekly email | P0 | Honesty | S | No page promises what a visitor can't do |
| 1.3 | Rewrite discount finding (order level, association wording) | P0 | Accuracy | S | No "pays for itself" |
| 1.4 | Fix forecast model selection bug; add naive and seasonal-naive benchmarks; "not enough data" state | P0 | Accuracy | M | Forecast shown only when it beats the benchmark |
| 1.5 | Currency detection: never sum mixed currencies | P0 | Accuracy | S | Per-currency totals with a banner |
| 1.6 | Commerce data model (`core/commerce.py`) | P0 | Foundation | M | Orders and lines at the right grain |
| 1.7 | Reconciliation panel (gross → net, exclusions, difference vs store totals) | P0 | Trust | M | Visible in app, PDF, Excel |
| 1.8 | E-commerce KPI cards (net sales, orders, AOV, returning rate + secondary) | P1 | Core value | M | Replaces "Records" for store data |
| 1.9 | Golden tests from a Shopify dev store and local WooCommerce | P0 | Quality | M | Real-format validation (**needs you: accounts or a real export**) |
| 1.10 | Drop personal columns on load; no sample values from personal columns to AI | P1 | Privacy | S | Minimised data |
| 1.11 | Noise band on period changes; minimum volume on growth findings; demote `bottom_category`/`top_segment` | P1 | Accuracy | S | Fewer false alarms |

**Phase 1 exit criteria:** golden tests pass for Shopify and WooCommerce; on those files, net sales and order count
match the platform's own report within 0.5%; no banned words in any finding; 0 open security alerts.

## Phase 2: Insights you can act on (weeks 5–10)

| ID | Task | P | Effort | Outcome |
|---|---|---|---|---|
| 2.1 | `Finding` model with evidence and reliability rules | P1 | L | Every finding shows method, n, period, reliability |
| 2.2 | Per-customer purchase rhythm; overdue/lapsed lists; one-time buyers separate | P1 | M | Re-engagement lists that respect each customer's pattern |
| 2.3 | RFM segments | P2 | M | Named segments with revenue share |
| 2.4 | WooCommerce line-item export layouts (common free plugins) | P1 | M | Product and basket analysis for Woo |
| 2.5 | Refunds on refund date (where the export has it) | P2 | M | Correct period attribution |
| 2.6 | Local weekly briefing ("since last time") | P2 | M | Reason to return weekly, no accounts |
| 2.7 | Action Center (New / Investigating / Monitoring / Resolved), local + JSON workspace file | P2 | M | Tracked follow-ups |
| 2.8 | Ask-your-data: business metrics + period comparison in the plan language | P2 | M | "AOV this month vs last" answered with fixed definitions |
| 2.9 | Multi-file: combine two exports (e.g. Shopify + Etsy) with a channel column | P1 | M | Multi-channel view, the key differentiator |
| 2.10 | Split `app.py` into page modules; one `build_report()` for app, PDF, digest | P2 | L | Maintainability |

**Exit criteria:** every finding has a reliability label and passes the language test; a returning user sees a
"since last time" summary; two different channel exports combine correctly in a golden test.

## Phase 3: Privacy-first platform (weeks 11–18)

| ID | Task | P | Effort | Outcome |
|---|---|---|---|---|
| 3.1 | stlite/Pyodide prototype with measured go/no-go (architecture review §4) | P2 | L | Decision on browser-only processing |
| 3.2 | If go: static browser app on GitHub Pages; server only for AI plans | P2 | L | "Your file never leaves your computer" |
| 3.3 | Historical CLV by cohort; predictive CLV only when data suffices | P3 | M | |
| 3.4 | Scenario simulator (price, discount, conversion) built on what-if | P3 | M | |
| 3.5 | Executive report template (one-page PDF, monthly) | P2 | S | Sendable to partners/accountants |

## Phase 4: Sustainability (after there are real users)

| ID | Task | P | Notes |
|---|---|---|---|
| 4.1 | Donations (GitHub Sponsors / Ko-fi; free to set up) | P2 | **Needs you:** account + payout details |
| 4.2 | Validate a paid tier with a waitlist before building it | P3 | Hypotheses: Pro $9–15/month (saved workspaces synced, scheduled email, multi-store); Business $29–49 (agencies: client workspaces, white-label PDF). **Test with a waitlist page first; do not build billing until ≥ 50 sign-ups.** |
| 4.3 | Anonymous benchmarking ("stores like yours") | P3 | Needs opted-in aggregate data, a privacy design and legal review. Not before a large user base exists. |
| 4.4 | EU hosting option | P3 | Only with paid tier revenue |

**Not recommended:** ad attribution, Shopify app-store app (requires Shopify Partner review, OAuth, data storage
obligations), predictive "AI" scores without validation, Kosovo/Balkan localisation (out of target).

## 7. Market tests (cheap, run alongside phase 1–2)

| Hypothesis | Test | Success signal |
|---|---|---|
| WooCommerce stores want this | Post the WooCommerce task page in r/woocommerce and WooCommerce community forums (following their self-promotion rules) | ≥ 30 uploads of Woo exports in 2 weeks (GoatCounter events) |
| Multi-channel sellers want combining | "Combine Etsy + Shopify" page after 2.9 | Share of sessions with 2 files |
| Accountants/agencies | 10 direct conversations | 3 say they'd use it monthly |

**Needs you:** the GoatCounter code (to measure anything), and posting in communities under your own name.
