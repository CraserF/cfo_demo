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

---

> D007-D009 were established while building Act 1 on branch `trial-prompt-1`. They are facts
> about the extract, not about that branch, and they hold for any build over this data.

## D007 | 2026-08-24 | The income statement is presented as net movement by category, not as a P&L

**Decision.** `consolidated_income_statement` returns debits, credits and net movement per
statement category. It does not label anything "gross profit" or "operating income", and it
does not flip signs to make revenue read positive.

**Alternatives considered.** Presenting a conventional P&L by negating credit-normal
categories — which is what the metric did in its first version.

**Rationale.** This extract does not honour normal balance sides. Over FY2024 revenue
accounts net to a **debit** of 401.9m and cogs to a **credit** of 281.8m; revenue accounts
carry 7,905.6m of debits against 7,503.7m of credits. Presenting that as "revenue" would
put a negative revenue figure on a CFO's screen, or require inventing a sign convention the
data does not support. Net movement by category is what the data can honestly say.

**What would make us revisit.** Evidence that a subset of accounts does follow normal
balance conventions and can be reported conventionally on its own.

---

## D008 | 2026-08-24 | Intercompany eliminations are built from the artefacts, not faked

**Decision.** `fct_eliminations` is real. All 158 pairs in
`data/raw/intercompany/ic_matched_pairs.json` join to journal lines on
`reference = ic_reference` where `document_type = 'IC'` — 860 lines, both legs present, two
entities each, 50.8m USD gross.

**Alternatives considered.** Prompt 1 permits building the consolidation as a simple sum and
recording the limitation, because `trading_partner` is 99.97% null. That path was not needed.

**Rationale.** The journal cannot identify a counterparty on its own, but the `reference`
field carries the intercompany reference and matches the artefact exactly, 158 of 158. A
simple sum would have thrown away a real elimination population — and it is the population
that shows the shipped consolidation eliminating nothing (D003).

**What would make us revisit.** A pair that fails to match, which would mean the reference
join is coincidental rather than structural.

---

## D009 | 2026-08-24 | The balance sheet shows the year's result as its own line

**Decision.** `consolidated_balance_sheet` returns the balance sheet categories, a
`result_for_period` line, and a `CTA` plug, in that order.

**Alternatives considered.** Closing the result to retained earnings so the balance sheet
looks conventional.

**Rationale.** This extract never closes the year. Balance sheet accounts net to -473.7m
local against a P&L result of +473.3m; without the result shown, the balance sheet misses by
the whole year's trading. Closing it silently into equity would be a transformation the
source does not contain. With both lines shown, every period foots to 0.00 and the CTA lands
between 2.9% and 14.0% of assets — a plausible translation residual.

**What would make us revisit.** Nothing in this dataset.

---

## D010 | 2026-08-25 | One build spec, one page, three acts

**Decision.** `docs/BUILD_SPEC.md` is the single normative build instruction, modelled on the
structure of `openai/symphony`'s SPEC.md: RFC 2119 language, a preconditions table, an
explicit data contract, and a definition of done. It builds **one page** — Attention,
Position, Proof — with no router, no tabs and no global filters. It supersedes PROMPT 2 in
the prompt pack.

**Alternatives considered.** Two pages (dashboard + verification), which was the previous
shape; three pages (overview / exceptions / verification).

**Rationale.** The pyramid principle wants one continuous descent from conclusion to
evidence, and the proof is only persuasive standing next to the claims it supports — a tab
makes it optional. For the agent, one route removes navigation state, deep-linking and the
class of bug where a panel renders on the wrong screen. For the operator, a demo that never
navigates cannot land on the wrong screen.

**What would make us revisit.** A rendered page that scrolls past roughly three viewport
heights, at which point Act 3 stops being visible as part of the same argument.

---

## D011 | 2026-08-25 | Vite stays; the single HTML file becomes the export, not the target

**Decision.** The dev server is the on-stage surface. `vite-plugin-singlefile` produces
`out/static/dashboard.html` as a break-glass artefact. The `/api` bridge is deleted and
replaced by one static `cube.json` capped at 2 MB.

**Alternatives considered.** HANDOFF §4's recommendation — drop the SPA entirely and render
from Jinja2. Also a full Node rewrite reading `warehouse.duckdb` via `@duckdb/node-api`.

**Rationale.** Hot reload while the room watches panels appear is worth more than the
toolchain it costs, and the operator asked for it explicitly. The Jinja path removes the
toolchain but also removes visual iteration speed, which is the constraint that actually
decides this build. A Node rewrite would discard the seal enforcement, the trace_id spine and
the CLI — the three things HANDOFF §3 says are the demo. Deleting the API bridge captures
most of the simplification HANDOFF was after: the browser now reads one file and computes
nothing.

**What would make us revisit.** `cube.json` approaching its 2 MB cap, which would mean the
page is trying to hold detail that belongs behind a drill.

---

## D012 | 2026-08-25 | Flint Chart is a design-time generator, never a runtime dependency

**Decision.** `flint-chart@0.5.1` may be used to generate an ECharts option object while
designing a chart. The emitted option is themed per BUILD_SPEC §10.1 and committed. It is not
installed as a runtime dependency of the built page.

**Alternatives considered.** Adopting it as the chart layer outright; ignoring it.

**Rationale.** It is real, MIT, zero-dependency and built for exactly this problem — agents
producing charts that are not ugly. But it is at 0.5.x with twelve releases in as many weeks,
so an artefact that must render on demo day should not carry its API-churn risk. It also
derives its own colour schemes, formatting and layout, which is settled territory in
`docs/DESIGN.md`. Taking its output as an input keeps the help and drops the risk.

**What would make us revisit.** A 1.x release with a documented theming escape hatch.

---

## D013 | 2026-08-25 | Statements come from `stmt_line`, never from the journal

**Decision.** Balance sheets and income statements are built from the shipped standalone
statements, loaded at ingest as `stmt_line`. `je_raw` is the source for controls and
drill-down receipts only.

**Alternatives considered.** Deriving statements from `je_raw` by `financial_statement_category`
(what the first two builds did); re-signing postings using `normal_debit_balance` from
`chart_of_accounts.json`.

**Rationale.** Aggregating the journal gives incoherent signs per entity — assets net
negative for two of four entities, cogs is a debit in one and a credit in three. Debits equal
credits within every entity, so nothing is inverted; posting direction is simply random in
this synthetic set, and the `normal_debit_balance` join does not rescue it. A balance sheet
showing negative assets is spotted by a CFO in three seconds and takes the credibility of the
whole page with it. The shipped statements carry `section`, `sort_order`, `indent_level`,
`is_total` and `amount_prior` — real presentation metadata, which is also where the visual
quality comes from. Evidence in FINDINGS.md F1.

**What would make us revisit.** A dataset whose journal honours normal balance sides.

---

## D014 | 2026-08-25 | The demo is the consolidation error, not the anomaly hunt

**Decision.** Act 1 is the shipped consolidation versus the corrected one, and the bridge
between them. Control findings move to Act 2 as the supporting act.

**Alternatives considered.** Leading with exception detection, on the reasoning that a CFO
has seen a thousand balance sheets.

**Rationale.** That reasoning was wrong, and the operator corrected it. A CFO knows exactly
what a group consolidation costs — weeks of a BI team, and a seven-figure programme. Seeing
one done correctly and fast is the impressive thing; finding anomalies is comparatively
cheap. It also turned out the shipped consolidation is demonstrably wrong twice over: it sums
four currencies without translating (609,304,768 USD of error before eliminations) and its
`elimination_adjustments` column is zero on all 216 line items while 158 intercompany pairs
sit matched in the ledger. That gives the demo a villain, a number and a fix. Evidence in
FINDINGS.md F2.

**What would make us revisit.** Nothing in this dataset.

---

## D015 | 2026-08-25 | The simplicity budget is a rule, not an aspiration

**Decision.** AGENTS.md now carries hard limits: four npm packages, no dependency without
asking, no file over 250 lines, no abstraction before the third use, no stubs, commit after
every step, and a control returning zero rows is a bug until proven otherwise.

**Alternatives considered.** Continuing to describe the desired outcome in prose and hoping
for restraint.

**Rationale.** Two builds failed by writing too much. The first produced 2,324 lines of
Python and 529 of frontend for one screen; the second wrote 2,500 lines in 35 minutes and
never produced the section the demo was about. Both were following specs that described
quality without bounding quantity. A budget is checkable; "keep it simple" is not.

**What would make us revisit.** A limit that blocks something the demo genuinely needs — in
which case raise it explicitly here rather than quietly exceeding it.
