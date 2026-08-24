# DECISIONS.md

Append-only. Never edit a past entry — supersede it with a new one and say which it replaces.

Format: **ID | date | decision | alternatives considered | rationale | what would make us revisit**

---

## D001 | 2026-08-24 | Metrics are built on `debit_amount` / `credit_amount`, never `local_amount`

**Decision.** Every metric and control derives amounts from `debit_amount` and
`credit_amount`. `local_amount` is treated as a reconciliation target — something to compare
against — not as a source of truth.

**Alternatives considered.**

| Hypothesis tested | Match rate (all lines) | On rows where `exchange_rate <> 1` |
|---|---|---|
| `local_amount = debit - credit` | 79.67% | 78.24% |
| `local_amount = (debit - credit) * exchange_rate` | 77.09% | 0.01% |
| `local_amount = (debit - credit) / exchange_rate` | 77.09% | 0.00% |
| `local_amount = -(debit - credit)` | 8.68% | 9.95% |

**Rationale.** No hypothesis holds. 11.65% of lines (75,577) fit no form of the relationship,
and the failures are not FX conversions — they are USD rows at `exchange_rate = 1.0` on
document types DR, KR, SA, HR and AA where `local_amount` is an unrelated magnitude. By
contrast `debit_amount` / `credit_amount` are internally consistent: 174,923 of 174,944
documents balance on them (99.988%), against 99.302% on `local_amount`.

**What would make us revisit.** A dated FX rate table appearing in the extract, or a
documented explanation of the KR/DR/SA/HR/AA magnitudes. Evidence: PROFILE.md §5, queries in
`out/logs/queries.ndjson`.

---

## D002 | 2026-08-24 | Group-currency totals use a constant entity-to-USD rate, and say so

**Decision.** Cross-entity totals translate at the closing rates published in
`data/raw/accounting_standards/fx/currency_translation_results.json` (EUR 1.10, GBP 1.27,
SGD 0.75, USD 1.00), held constant across FY2024, configured in
`fincon.config.ENTITY_TO_GROUP_RATE`. Every consolidated figure is labelled with that basis.

**Alternatives considered.** (a) Use `exchange_rate` from the journal — rejected: it converts
transaction currency to the *entity's* functional currency and is hardcoded to 1.0 on every
home-currency row, including SGD, so it cannot translate to group. (b) Present per-entity in
functional currency only — kept as the default for entity-level views, but a group demo needs
a group number. (c) Derive implied rates from the shipped consolidation — rejected: see D003.

**Rationale.** It is the only published rate set in the extract, and a labelled constant rate
is defensible in a room in a way that an unlabelled mixed-currency sum is not.

**What would make us revisit.** A monthly FY2024 rate table, or a CTA requirement that makes
average-vs-closing distinctions material to the story.

---

## D003 | 2026-08-24 | The shipped consolidation is reported as a finding, not used as a source

**Decision.** `financial_reporting/consolidated/consolidation_schedule.json` is never read as
an input to any metric. The consolidation is reproduced from `je_raw`.

**Alternatives considered.** Reading the shipped totals directly, which would have been faster.

**Rationale.** On all 216 line items across 12 periods, `pre_elimination_total` equals the
plain arithmetic sum of four entities reporting in USD, EUR, GBP and SGD, with no currency
translation, and `elimination_adjustments` is zero on every line — despite 158 matched
intercompany pairs in `intercompany/ic_matched_pairs.json`. Building on it would import both
errors silently.

**What would make us revisit.** Nothing in this dataset. Evidence: PROFILE.md §8.

---

## D004 | 2026-08-24 | The seal covers `data/sealed/` entirely, not just the four columns

**Decision.** At ingest, `data/raw/labels/` is *moved* to `data/sealed/labels_raw/`, alongside
the extracted `labels.parquet`. `fincon.db` raises `SealViolation` on any query mentioning the
sealed path from a caller other than `fincon.validate` (`fincon.ingest` may create it).

**Alternatives considered.** Sealing only the four in-table columns, as originally drafted.

**Rationale.** The answer key ships twice in this dataset. Removing the columns while leaving
`labels/anomaly_labels.csv` on disk would have made the Prompt 4 reveal untrue.

**What would make us revisit.** Discovering a third copy — `audit/unusual_items.json` is the
candidate and has not yet been schema-checked.

---

## D005 | 2026-08-24 | Fiscal scope is stated explicitly everywhere, never inherited

**Decision.** `fincon.config.DEMO_FISCAL_YEAR = 2024`. Every view, metric and control states
its fiscal scope in the query rather than assuming the table holds one year.

**Alternatives considered.** Filtering FY2025 out at ingest.

**Rationale.** `je_raw` holds 634,990 FY2024 lines and 13,811 FY2025 lines (P1-P2, posting
dates to 2025-02-13). Dropping them at load would hide a real feature of the extract —
post-year-end activity — that is worth being able to show. A number that silently spans two
fiscal years is a defect; a number that explicitly excludes 13,811 lines is a decision.

**What would make us revisit.** A demo question that needs FY2025 as its primary scope.

---

## D006 | 2026-08-24 | Base UI pinned to 1.0.0-rc.0

**Decision.** `@base-ui-components/react@1.0.0-rc.0`.

**Alternatives considered.** The 1.5.x specified in the prompt pack — which does not exist on
npm; the latest published version is 1.0.0-rc.0.

**Rationale.** It is the only version there is. Accordion and Progress, the two primitives the
verification console needs, are both present and stable in it.

**What would make us revisit.** A 1.0 final release before demo day, which would be worth
taking off-stage and re-testing, never on the morning of.
