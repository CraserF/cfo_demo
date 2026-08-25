# FINDINGS.md — the verified numbers

Every figure here came from a query against the real warehouse on 2026-08-25. **Do not
re-derive any of it.** Two builds have now burned their time re-establishing facts that were
already known. If a number here turns out to be wrong, fix it here in the same turn.

Reproduce any of it with `cli logs by-trace <id>`, or re-run the query quoted in the row.

---

## F1 — The journal cannot produce a presentable statement. The extract ships one.

Aggregating `je_raw` by `financial_statement_category` gives incoherent signs **per entity**:

```
category               1000     2000     2100     3000     (millions, debit-positive)
asset                 331.0    174.8   -181.6    -11.3     <- two entities negative
cogs                 -255.9    -43.1    287.7   -270.5     <- should be a debit in all four
revenue               -71.9    288.8   -137.4    322.5     <- should be a credit in all four
```

Debits equal credits within every entity, so nothing is inverted — the posting *direction*
is simply random per entity in this synthetic set. Applying `normal_debit_balance` from
`chart_of_accounts.json` does not fix it either.

**Therefore: never build a balance sheet or P&L from `je_raw`.** It will look broken to a
CFO in three seconds and take the rest of the page's credibility with it.

The statements come from `stmt_line` instead (loaded at ingest), which carries `section`,
`sort_order`, `indent_level`, `is_total` and `amount_prior` — real presentation metadata.

`je_raw` remains the source for **controls and drill-down receipts only**.

## F2 — The shipped group consolidation is wrong, in two ways. This is the demo.

Loaded as `cons_shipped`: 216 line items x 4 entities = 864 rows, 12 periods.

**(a) It sums four currencies without translating.** Verbatim from the schedule:

```
Cash: {"3000": -32,757,134 (SGD), "2100": +13,966,965 (GBP),
       "1000": +39,912,294 (USD), "2000": +29,927,454 (EUR)}
pre_elimination_total: 51,049,580    <- added as if all four were dollars
```

**(b) It eliminates nothing.** `elimination_adjustments` is `0` on all 216 line items,
verified: `select sum(abs(elimination_adjustments)) from cons_shipped` returns `0`.
Meanwhile 158 of 158 intercompany pairs match on `reference` where `document_type = 'IC'`.

**The FX error alone, before eliminations, is 609,304,768 USD:**

| Category | Shipped (raw sum) | FX-translated | Error |
|---|---:|---:|---:|
| OpExOther | -282,503,729 | -484,458,400 | **-201,954,671** |
| Cash | 2,317,233,647 | 2,505,555,748 | **+188,322,101** |
| Equity | -2,167,398,513 | -2,007,879,063 | +159,519,449 |
| AccruedLiabilities | -2,358,528,124 | -2,516,068,428 | -157,540,303 |
| CostOfSales | -193,343,248 | -40,505,546 | +152,837,702 |
| Payables | -4,299,648,254 | -4,442,436,259 | -142,788,005 |
| LongTermDebt | 1,035,351,652 | 1,165,659,330 | +130,307,678 |
| Receivables | -670,350,695 | -752,692,646 | -82,341,951 |
| Revenue | 375,378,941 | 295,616,285 | -79,762,656 |
| FixedAssets | 1,530,555,299 | 1,453,461,033 | -77,094,267 |
| Inventory | -816,328,797 | -842,238,557 | -25,909,760 |
| *(7 smaller categories)* | | | *under 11m each* |
| **Total absolute** | **19,606,603,327** | **20,215,908,095** | **609,304,768** |

Rates: 1000 = 1.00, 2000 = 1.10, 2100 = 1.27, 3000 = 0.75. Closing rate, period 2025-01,
held constant across FY2024 — the only rate set the extract publishes. Every consolidated
figure states that basis.

## F3 — Control findings, with the distribution that set each threshold

Ranked by how legible they are to a CFO, not by count. **Every threshold below was set by
querying the distribution first** — which is the step both previous builds skipped.

| # | Finding | Population | Threshold, and what the data showed |
|---|---|---|---|
| 1 | **Suspense open at year end** | 15,684 lines. Netted per entity: 1000 **-113.3m**, 2100 -47.9m, 2000 -30.4m, 3000 +20.9m = **212.4m** of absolute exposure. Netted per account, which is the grain the control reports, **319.7m** | No threshold. A suspense balance at year end is a finding by definition. **State the grain**: nets shrink as the grain widens, so 212.4m and 319.7m are the same population counted differently |
| 2 | **Duplicate postings** | 539 groups / 1,078 documents / **371.2m excess** | Same entity + account + posting_date + amount, different `document_id`, >= 100k. A looser key (reference-based) gives 12,132 groups — noise, not a finding |
| 3 | **Entries that do not balance** | **21 of 174,944** documents | 0.01, the smallest real difference at 2dp |
| 4 | **Material manual entries** | 339 lines | >= 10m USD. Distribution: >=1m gives 4,360, >=5m gives 807, >=25m gives 83. 10m is the knee |
| 5 | **Post-close postings** | 1,245 documents / 5,028 lines | `is_post_close` flag, no threshold needed |
| 6 | **Period-end concentration** | 3 of 4 entities | Manual value in the last 3 days: 1000 = 25.7%, 3000 = 23.2%, 2100 = 22.0%, 2000 = 15.5%. Expected for 3 of ~30 days is 10%, so flag above 2x expected |
| 7 | **Round-number postings** | 743 lines | Exact multiples of 100,000. Multiples of 10,000 gives 1,541 |
| 8 | **Accounts used as dumping grounds** | 16 entity/account pairs, 12,456 lines, **1.08bn** | More than 10 distinct `account_description` values on one `gl_account`. The distribution is bimodal with an unmissable gap: three accounts carry exactly 2 names (Operating Cash vs Cash and Cash Equivalents — harmless variants), and four carry **138, 150, 155 and 159**. Accounts 199999, 299999, 399999 and 999999 |

**CUT — person concentration (was C14).** Top poster share of manual value peaks at **12.1%**
(USER0005, entity 2000). Any defensible 20-25% threshold returns **zero rows**. It would have
rendered an empty panel in front of a CFO. `approver` is 100% null so this was already a
proxy; it is not worth the panel. **Do not add it back.**

## F4 — Ledger shape (established earlier, still true)

| | |
|---|---|
| Shape | 648,801 lines / 174,944 documents / 45 warehouse columns |
| Entities | 1000 USD (parent, 100% owner), 2000 EUR, 2100 GBP, 3000 SGD |
| Fiscal scope | FY2024 P1-P12 = 634,990 lines. **FY2025 P1-P2 = 13,811.** Always filter |
| `local_amount` | Reconciles for 79.67%, sign-flipped 8.68%, **11.65% fit no form**. Never a source. Use `debit_amount - credit_amount` |
| `exchange_rate` | Transaction -> entity functional. Hardcoded 1.0 on home-currency rows. **Not a group rate** |
| Manual postings | 154,031 lines — 24% of the ledger. Manual is normal here, so volume alone is not a finding |
| Categories | asset 163,727 / cogs 141,057 / liability 115,274 / revenue 104,458 / equity 67,931 / operating_expense 15,733 / **suspense 15,684** / other_income_expense 9,091 / tax 2,035 |
| Dead columns | 100% null: `approver`, `tax_code`, `lettrage`, `lettrage_date`, `auxiliary_account_*`. 99.98% `predecessor_line_id`, 99.97% `trading_partner`, 96.84% `transaction_amount`, 68.60% `cost_center` |
| Labels (sealed) | 12,605 `is_fraud`, 25,994 `is_anomaly` (1.94% / 4.01%). Never open |

## F5 — Cannot answer, and why

Render this on the page. Stating limits is what makes the rest credible.

- **Who approved anything** — `approver` 100% null.
- **A cash flow statement** — `cash_flow_statement` records exist for all 4 entities x 12
  periods but every one carries **zero line items**. There is nothing to render.
- **Tax position** — `tax_code` 100% null.
- **Aged open-item reconciliation** — `lettrage` 100% null.
- **IFRS vs local GAAP** — `ledger` has exactly one value, `0L`.
- **A dated consolidation** — one published rate set, period 2025-01 only.
- **Whether an entry is fraudulent** — nothing in the warehouse says so. By design.
- **A balance sheet from the journal** — see F1.
