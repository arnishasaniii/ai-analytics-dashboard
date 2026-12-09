# Feature Specifications

*9 December 2026. Specifications for the highest-impact work in PRODUCT_ROADMAP.md. Each section gives the definitions,
rules and acceptance criteria an implementation must meet. Metric definitions follow the platforms' own wording where
they publish one, so the numbers match what merchants see in their store admin.*

---

## 1. Commerce data model (`core/commerce.py`)

Built once, after a store template's `prepare` step, when the data has an order ID and an amount.

```python
@dataclass
class CommerceData:
    lines: pd.DataFrame        # one row per line item: order_id, date, customer_id?, product?, qty?, gross, discount, net
    orders: pd.DataFrame       # one row per order: order_id, date, customer_id?, gross, discount, refunds, shipping?, tax?, net, currency?, n_lines, units
    currency: str | None       # single currency, or None if mixed (see §2.5)
    grain_note: str            # "1 row = 1 line item" / "1 row = 1 order"
    excluded: dict[str, int]   # reason -> rows excluded (cancelled, test, voided, failed payment, ...)
```

Rules:
- If the file has one row per order (WooCommerce Analytics Orders, Stripe, PayPal), `lines` is empty and product
  analyses that need lines are hidden with an explanation, not computed from the text cell.
- Order-level money columns (Shopify `Total`, `Shipping`, `Taxes`, `Discount Amount`, `Refunded Amount`) are taken from
  **one row per order**, never summed across that order's line rows.
- Every exclusion is counted and shown (§2).

Acceptance:
- On the Shopify fixture, `orders` has one row per `Name`, and `sum(orders.net)` matches the reconciliation in §2.
- The existing `tests/test_exports.py` totals still pass.
- A new test asserts that summing a Shopify order-level column across line rows is never done (fixture with a 3-line
  order whose `Total` is repeated or blank on rows 2–3 gives the same result).

## 2. Financial reconciliation panel

A collapsible "How these numbers add up" panel under the KPI cards, and the same table in the PDF and Excel exports.

### 2.1 Definitions (shown in the app with these exact names)

| Metric | Definition | Notes |
|---|---|---|
| **Gross sales** | Σ (unit price × quantity) before discounts | Shopify: line price × qty. WooCommerce: "Gross sales" as in WooCommerce Analytics |
| **Discounts** | Line discounts + order-level discounts | Shown as a negative |
| **Returns / refunds** | Refunded amounts | Assigned to the **order date** in phase 1 (stated in the panel); refund-date assignment needs refund dates (phase 2) |
| **Net sales** | Gross − Discounts − Returns | Matches WooCommerce "Net Sales" ([WooCommerce](https://woocommerce.com/posts/woocommerce-analytics/)) |
| **Shipping** and **Taxes** | Shown separately, never inside net sales | |
| **Total collected** | Net + Shipping + Taxes | Matches WooCommerce "Total Sales" |
| **Fees** (Stripe, PayPal) | Processor fees when present | Shown only for payment exports |
| **COGS** and **Gross margin** | Only when a cost column is mapped | "Not available: no cost column" otherwise |

### 2.2 Inclusion table

| | Rows | Orders | Amount |
|---|---|---|---|
| In the file | | | |
| Excluded: cancelled / voided | | | |
| Excluded: test orders | | | |
| Excluded: failed / uncaptured payments | | | |
| **Included in analysis** | | | |

### 2.3 Rules
- If the export contains an order total column, show **"Difference vs your store's order totals"**: Σ order `Total`
  − (Net + Shipping + Taxes). If it is more than 0.5% of the total, show a warning with the top 5 orders contributing
  to the difference.
- Never silently drop rows; each exclusion has a named reason.

### 2.4 Acceptance
- Shopify fixture: the panel shows gross, discounts, refunds and net, and the difference vs `Total` is 0 (or is explained).
- WooCommerce fixture: net sales equals the WooCommerce definition.
- The PDF contains the same table (text-extraction test).

### 2.5 Currency
- Detect a currency column. If more than one currency is present: **do not sum**. Show the KPIs for the largest currency, a
  selector for the others, and a banner saying "Your file has 3 currencies; totals are shown per currency. No conversion is
  applied." (P0: a currency-mixing bug produces wrong totals.)

## 3. E-commerce KPI cards

When `CommerceData` exists, these replace the generic cards:

| Card | Definition | Minimum data |
|---|---|---|
| Net sales | §2.1 | amount |
| Orders | count of distinct included orders | order ID |
| Average order value (AOV) | Net sales ÷ Orders | order ID |
| Returning-customer rate | Share of orders in the period from customers with an earlier order **in the file**; footnote: "customers who first bought before the file starts count as new" | customer ID |
| Units sold (secondary) | Σ quantity | quantity |
| Refund rate (secondary) | Returns ÷ Gross sales | refunds |
| Discount rate (secondary) | Discounts ÷ Gross sales | discounts |
| Top-10-customer share (secondary) | Net sales from the top 10 customers ÷ Net sales | customer ID |

Four primary cards; the secondary ones go in a "More KPIs" row. Each card's change vs the previous complete period works
as today. A **noise label** is added (§5).

Acceptance:
- Orders and AOV computed on the Shopify fixture equal the hand-calculated values in the test.
- The generic cards are still used for non-commerce data (all current tests pass).

## 4. Findings with evidence (`Finding` model)

```python
@dataclass
class Finding:
    key: str
    kind: Literal["observation", "decomposition", "association", "anomaly", "forecast", "data_quality"]
    severity: Literal["info", "watch", "risk", "opportunity"]
    headline: str                 # rendered from params; no causal verbs allowed (test enforces)
    period: tuple[date, date] | None
    comparison: tuple[date, date] | None
    n: int | None                 # orders / customers / rows behind the finding
    method: str                   # one sentence, plain English
    reliability: Literal["solid", "indicative", "weak"]
    reliability_reason: str       # the rule that set it
    caveats: list[str]
    evidence: pd.DataFrame | None
```

### 4.1 Language rules
- `observation` and `decomposition`: "rose", "fell", "came from", "accounted for".
- `association`: "was higher among", "coincided with". Never "because", "caused", "drove", "led to", "pays for itself",
  "will".
- Prescriptive text ("prioritise", "extend") is not allowed in any finding; a separate "Things to check" line may suggest
  what to *look at*.
- A unit test scans every rendered finding for a banned-word list.

### 4.2 Reliability rules (explicit, no percentages)

| Kind | solid | indicative | weak |
|---|---|---|---|
| Period change | change outside the noise band (§5) and ≥ 30 orders in each period | outside noise band, 10–29 orders | inside noise band, or < 10 orders |
| Decomposition | exact (additive) | — | — |
| Association | ≥ 100 orders in each group and the difference holds within top-3 products | ≥ 30 per group | otherwise (not shown) |
| Anomaly | robust z ≥ 5 | 3.5–5 | — |
| Forecast | beats seasonal naive in rolling backtest by ≥ 10% | beats naive | does not beat naive → no forecast shown |

The UI shows the label and, on hover or expand, `reliability_reason`.

## 5. Noise band for period changes

For the metric series of complete periods, compute the median absolute week-on-week (or period-on-period) % change over
the last up to 12 periods. A change is "within normal variation" if |change| ≤ 1.5 × that median.
- Within noise: severity `info`, wording "about the same as usual (normal variation is about ±X%)".
- Fewer than 6 periods: no noise band; reliability at most `indicative`.

Acceptance: a synthetic series with ±5% noise and a −3% last change gives `info`, not `risk`.

## 6. Discount analysis (replaces `discount_effect` wording)

- Unit of analysis: **orders**, using order-level discount where available.
- Show: share of orders with a discount, discount rate, AOV with vs without, units per order with vs without, and,
  with COGS, gross margin with vs without.
- Within-product comparison: for the top products, compare discounted vs full-price net price and units per order.
- Required wording: "Orders with a discount had a higher average value (X vs Y). This compares different orders and
  does not show that the discount caused the difference." Kind = `association`.
- Never conclude "pays for itself". The break-even what-if (`core/whatif.py`) stays as the tool for that question,
  labelled as a scenario.

## 7. Customer intelligence

### 7.1 Per-customer purchase rhythm (replaces global gap)
- For customers with ≥ 3 orders: expected gap = median of their own gaps.
- For customers with 2 orders: their single gap, shrunk toward the store median: `(gap + k·store_median)/(1+k)` with k = 1.
- One-time buyers: not "gone quiet". Report separately as "bought once, N days ago", with the store's
  second-purchase rate as context.
- Status: `active` if days since last order ≤ 1.5 × expected gap; `overdue` up to 3×; `lapsed` beyond.
- Customers whose first order is within the first 30 days of the file are flagged "history may be incomplete".

### 7.2 RFM (phase 2)
Quintile scores on recency, frequency and monetary value, named segments (Champions, Loyal, At risk, Can't lose, New,
Hibernating), and a table with counts and revenue share. No predictions.

### 7.3 Simple CLV (phase 3)
Historical value per customer over 12 months by cohort. **No predictive CLV** unless there are ≥ 1,000 customers and ≥ 12
months of data; then BG/NBD and Gamma-Gamma (the `lifetimes` method), with the assumptions stated.

## 8. Forecast reliability

1. **Fix the selection bug**: compare models by a fixed key (`"linear"`, `"holt"`), not the display label.
2. **Benchmarks**: naive (last value) and seasonal naive (same period last season) are always computed.
3. **Rolling-origin backtest**: at least 3 origins, horizon = forecast horizon, metric MASE (scaled by seasonal-naive
   in-sample error) plus MAE in currency.
4. **Choose** the model with the lowest MASE; show "Method: Holt-Winters. Past accuracy: typical miss ±$X per week
   (tested on the last N weeks)".
5. **Insufficient data**: fewer than 2 full seasons for a seasonal model → no seasonal model; fewer than 12 periods, or no
   model beats seasonal naive → show "Not enough history for a forecast you can rely on" and the naive projection
   only, labelled as such.
6. **Missing periods**: in sum series, mark periods with no rows as "no data", distinct from zero sales, when the data
   source has gaps (from `core/health.py`). The user chooses "Treat gaps as zero sales" (default for order exports) or
   "as missing".

Acceptance: a test where Holt-Winters is genuinely better selects it; a white-noise series shows "not enough"; the
label shown matches the model used.

## 9. Weekly briefing (local-first, phase 2)

- When a file is analysed, store in the browser (IndexedDB) for that store key (hash of the file layout plus the user's chosen name):
  the weekly KPI values, the finding keys with their numbers, and the date span. **Aggregates only**: no rows,
  no customer identifiers.
- The next time a file for the same store is opened: "Since last time: net sales +4% (normal variation), 2 new findings,
  1 resolved".
- Clear-data button; storage explained in the privacy page.

## 10. Action Center (phase 2)

- Any finding can be "Tracked" and given a status: **New → Investigating → Monitoring → Resolved**, plus a note.
- Stored locally with the briefing (§9). Exportable and importable as a JSON workspace file.
- When the finding's metric is recomputed on a later upload, show the before and after values next to the action.
  Wording: "Since you marked this, X changed from A to B". **No claim that the action caused the change.**

## 11. "Ask your data" improvements (phase 2)

- Plan language gains `compare_periods` (two date ranges, same metrics) and business metrics (`orders`, `aov`,
  `net_sales`, `returning_rate`) that resolve to the commerce model's definitions, so the AI never re-derives them.
- Answers show "Definition used: Net sales = gross − discounts − refunds (shipping and tax excluded)".
- Sample values are never sent for columns detected as customer, email, name, phone or address.
- Follow-up questions keep the previous plan's filters (session only).
