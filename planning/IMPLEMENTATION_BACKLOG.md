# Implementation Backlog

*9 December 2026. Ordered list of the work in PRODUCT_ROADMAP.md. Each item: priority, dependencies, effort, files, and
acceptance criteria. Work top to bottom; items marked 🔒 need something from you first.*

## Phase 1

### B-01 · Excel formula injection · P0 · S · no deps
- Files: `reports/excel.py`, CSV download in `app.py`.
- Do: `pd.ExcelWriter(..., engine_kwargs={"options": {"strings_to_formulas": False}})`; in the CSV, prefix text starting with
  `=`, `+`, `-`, `@` with `'`.
- Accept: test uploads `=1+1` → the Excel export contains no `<f>` element; the CSV cell is `'=1+1`.

### B-02 · Correct the weekly-email claims · P0 · S · no deps
- Files: `scripts/make_pages.py` (task pages), `docs/*.html`, `docs/guide.html`, `ui/i18n.py` (`sv_digest`).
- Do: say what the app does today (saved views, alerts in the link, owner-hosted digest documented for self-hosting).
- Accept: `grep -i "weekly email" docs/` shows only accurate wording.

### B-03 · Discount finding wording · P0 · S · deps: none (refined by B-06)
- Files: `core/business.py::discount_effect`, `ui/i18n.py`.
- Accept: no "pay for themselves"; kind = association; test with a banned-word check.

### B-04 · Forecast selection, benchmarks, not-enough-data · P0 · M · no deps
- Files: `core/forecast.py`, `app.py::forecasts/best_forecast`, `core/digest.py`.
- Accept: FEATURE_SPECIFICATIONS §8 tests (HW chosen on a seasonal series; white noise → no forecast; label = model used).

### B-05 · Currency guard · P0 · S · no deps
- Files: `core/templates.py`, `core/analysis.py`, UI banner.
- Accept: Amazon fixture (USD + EUR) shows per-currency totals and a banner; no combined total.

### B-06 · Commerce data model · P0 · M · deps: B-05
- Files: new `core/commerce.py`, hooks in `app.py` after template preparation.
- Accept: FEATURE_SPECIFICATIONS §1.

### B-07 · Reconciliation panel · P0 · M · deps: B-06
- Files: `core/commerce.py`, `ui/components.py`, `reports/pdf.py`, `reports/excel.py`.
- Accept: FEATURE_SPECIFICATIONS §2.4.

### B-08 · E-commerce KPI cards · P1 · M · deps: B-06
- Files: `core/analysis.py::build_kpis`.
- Accept: FEATURE_SPECIFICATIONS §3; all current smoke tests pass.

### B-09 · Golden export tests · P0 · M · 🔒 deps: Shopify dev store / local WooCommerce or a real anonymised export
- Files: `tests/golden/`, `tests/test_golden.py`, anonymiser script.
- Accept: TESTING_STRATEGY §3.

### B-10 · Personal data minimisation · P1 · S · no deps
- Files: `core/cleaning.py` (or a new step), `ai/groq_client.py`.
- Accept: email/phone/address columns are not in the dataframe after load unless the user turns on "keep contact columns";
  AI payload test shows no samples from those columns.

### B-11 · Noise band and minimum volumes · P1 · S · deps: none
- Files: `core/insights.py`, `core/metrics.py`.
- Accept: FEATURE_SPECIFICATIONS §5; a product going from 2 to 20 units does not become "fastest grower" (minimum 20 in the
  later half and 5% of the total).

## Phase 2 (summary — detailed when phase 1 is done)

| ID | Item | P | Effort | Deps |
|---|---|---|---|---|
| B-12 | `Finding` model + reliability rules + language test | P1 | L | B-11 |
| B-13 | Per-customer rhythm segmentation | P1 | M | B-06 |
| B-14 | WooCommerce line-item layouts | P1 | M | B-06, 🔒 sample exports |
| B-15 | Multi-file combine with channel column | P1 | M | B-06 |
| B-16 | RFM | P2 | M | B-13 |
| B-17 | Refund-date attribution | P2 | M | B-07 |
| B-18 | Local weekly briefing | P2 | M | B-12 |
| B-19 | Action Center | P2 | M | B-18 |
| B-20 | Ask-your-data business metrics | P2 | M | B-06 |
| B-21 | Split `app.py`; single `build_report()` | P2 | L | B-12 |

## Phase 3–4
B-22 stlite prototype (P2, L) · B-23 browser app (P2, L, dep B-22) · B-24 historical CLV (P3) · B-25 scenario simulator
(P3) · B-26 executive one-pager (P2, S) · B-27 donations 🔒 · B-28 paid-tier waitlist 🔒.

## Waiting on you 🔒

| # | What | Unblocks |
|---|---|---|
| 1 | A real anonymised Shopify and WooCommerce export, **or** permission + a Shopify Partners account for a dev store | B-09, B-14 |
| 2 | Turn on Groq Zero Data Retention | Privacy page claim |
| 3 | GoatCounter code | Market tests |
| 4 | Approve removing the dead Albanian text (~500 lines) | Cleanup (a feature deletion, so it needs your OK) |
| 5 | Enable GitHub Pages (Settings → Pages → `main` `/docs`) | Website live |
| 6 | Reboot the Streamlit app after each release | Live app updates |
| 7 | Legal review of Terms/Privacy (processor role, US transfers) | EU positioning |
