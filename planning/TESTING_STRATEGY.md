# Testing Strategy

*9 December 2026. Today: 178 pytest tests (unit tests for `core/`, Streamlit AppTest smoke tests, PDF text checks,
export-format fixtures), run in GitHub Actions together with pip-audit and CodeQL.*

## 1. Gaps

| Gap | Risk |
|---|---|
| Export fixtures are hand-made, not real platform exports | Template logic can be wrong on real files (column names, order-level fields repeated or blank, refunds) |
| No "golden" financial tests (hand-calculated gross/net/AOV on a known file) | Silent revenue errors, the most damaging bug class for this product |
| No tests on finding wording | Causal or prescriptive language can come back |
| Forecast tests check that a forecast runs, not that the right model is chosen | The label/key mismatch bug went unnoticed |
| No property tests | Edge cases (empty periods, one customer, all refunds, negative totals) |
| No performance budget | A slow change makes the free host time out |
| No security regression tests for exports | The formula injection bug |

## 2. Test layers

| Layer | What | Tooling | When |
|---|---|---|---|
| **Golden financial tests** | For each supported export: a small anonymised real file + a YAML file of hand-checked expected values (gross, discounts, refunds, net, shipping, tax, orders, AOV, units, excluded rows by reason) | pytest, parametrised over `tests/golden/*/` | Every push |
| **Unit** | `core/` functions with synthetic data | pytest (existing) | Every push |
| **Property-based** | Invariants: net = gross − discounts − refunds; Σ decomposition = total change; orders ≤ rows; AOV × orders = net; no NaN in KPI cards; noise band never makes a large change "normal" | Hypothesis (free) | Every push |
| **Statistical** | Forecast: on a seasonal synthetic series Holt-Winters wins; on white noise "not enough data" is shown. Anomalies: injected spike found, no finding on pure noise across 200 seeds (false-positive rate below 5%) | pytest with fixed seeds | Every push |
| **Language** | Every rendered finding checked against the banned causal/prescriptive word list; every finding has method, n and reliability | pytest | Every push |
| **App smoke** | AppTest on each demo + each golden export: no exceptions, expected KPI labels present | Streamlit AppTest (existing) | Every push |
| **Export** | PDF/Excel/PPT contain the reconciliation table; Excel contains no formulas from data cells | pypdf, openpyxl | Every push |
| **Performance** | 50,000-row Shopify export: load + analysis under 10 s and under 600 MB peak on the CI runner | pytest + `tracemalloc` / time | Weekly (scheduled) |
| **Browser (phase 3)** | Same `core/` tests under Pyodide | pytest in Pyodide or stlite test runner | On the prototype branch |
| **Manual check per release** | Upload one real export per platform on the live app; compare the KPI to the store admin | Checklist in the release notes | Each deploy |

## 3. Golden data: how to get it for free

1. Shopify: a free **development store** (Shopify Partners is free) with test orders including discounts, a partial
   refund, a cancelled order, two currencies, shipping and tax. Export orders → anonymise (script replaces
   names/emails with hashes) → commit.
2. WooCommerce: local WordPress + WooCommerce (free), same scenarios; export the Analytics Orders CSV and one
   line-item export from a free order-export plugin.
3. Stripe test mode, PayPal sandbox: free test accounts.
4. Each golden folder holds `export.csv`, `expected.yaml`, and `NOTES.md` (how the expected values were computed by hand).

**Needs you:** creating these accounts (Shopify Partners, Stripe test, PayPal sandbox) is an account sign-up only you
can do. Alternatively, send one anonymised real export from a store you know.

## 4. Definition of done for analytics features

- Golden test updated or added.
- At least one property test for the new invariant.
- Finding language test passes.
- Method, sample size and reliability shown in the UI for any new finding.
- README / guide updated if a definition changes.
