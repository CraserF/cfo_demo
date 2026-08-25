# BUILD_SPEC.md — build the fincon dashboard in one pass

**Status:** normative. **Audience:** an agent with tools, a terminal and a browser.
**Written:** 2026-08-25. **Supersedes:** PROMPT 2 in `docs/cfo-demo-prompt-pack.md`.

The key words **MUST**, **MUST NOT**, **REQUIRED**, **SHOULD**, **SHOULD NOT**, **MAY** and
**OPTIONAL** are to be interpreted as described in RFC 2119.

Read this file top to bottom before writing a line. It is self-contained: every number you
need to assert against is in Appendix A, every thing you must not rebuild is in Appendix B.
Do not go looking for context. If this file and another document disagree, this file wins
and you **MUST** fix the other document in the same turn.

---

## 1. Problem statement

A group CFO has 648,801 journal lines across four entities in three currencies and thirty
minutes. Somewhere in there are entries that need a human decision. Today finding them takes
an analyst a fortnight, and the answer arrives as a spreadsheet nobody can audit.

This build produces **one page** that:

1. States, in one sentence, what needs the CFO's attention.
2. Ranks those findings by the money they touch.
3. Shows the group position they sit inside.
4. Proves, on the same page, that every figure came from a query — and that the model never
   saw the answer key.

The proof is not a footnote. It is the third act, and it is why the room believes acts one
and two.

## 2. Goals and non-goals

### Goals

- **G1.** One page. Three acts. No router, no tabs, no navigation state.
- **G2.** Every displayed figure traces to a `trace_id` that resolves to the SQL that made
  it, in one click, offline.
- **G3.** The page looks like a well-set annual report. The stated bar: *if it looks like
  Power BI, start over.*
- **G4.** `make dev` renders it with hot reload, so a room can watch panels appear as they
  are written.
- **G5.** `make dashboard` emits one self-contained HTML file that opens from `file://` with
  wifi off. This is the break-glass path, not the demo path.
- **G6.** Fewer things than the last build. Six metrics, seven controls, five charts. Every
  omission in Appendix B has a reason next to it.

### Non-goals

- **N1.** No `/api` bridge, no server-side rendering, no Python process running behind the
  browser. The frontend reads one static JSON file and computes nothing.
- **N2.** No filters that do not change a decision. A multi-select the CFO will never touch
  is worse than no control at all.
- **N3.** No fraud verdicts. Controls produce **exception populations for a human to judge**.
  The word "fraud" **MUST NOT** appear as a label on any exception in the UI.
- **N4.** No IAS 7 cash flow, no formatted P&L, no tax analysis. See §5.4 — the data cannot
  support them and pretending otherwise is the one failure the room would catch.

---

## 3. Preconditions — what MUST exist before you start

This spec builds **on top of** the Phase 0 harness on branch `main` (commit `750f4dc` or a
descendant). It does **not** rebuild it.

Run every command in this table first. If any row fails, **STOP** and report which one —
do not attempt to build the missing piece from this spec.

| # | Must exist | Verify with | Expected |
|---|---|---|---|
| P1 | Python venv with deps | `.venv/bin/python -c "import duckdb, typer, rich, jinja2"` | silence |
| P2 | Warehouse built, labels absent | `.venv/bin/python -m fincon.cli verify --only D1,S1` | D1 pass, S1 pass |
| P3 | Sealed quarantine present | `ls data/sealed/labels.parquet data/sealed/labels_raw/` | both exist |
| P4 | Logged connection factory | `test -f fincon/db.py` | exists |
| P5 | Registry with decorators | `grep -q "def metric" fincon/registry.py` | exit 0 |
| P6 | Config with thresholds | `grep -q RAG_EXCEPTION_AMBER fincon/config.py` | exit 0 |
| P7 | Verification checks D1-D4, S1-S3, B1-B5 | `.venv/bin/python -m fincon.cli verify` | 12 rows written |
| P8 | Node deps installed | `test -d app/node_modules/react` | exists |
| P9 | Fonts vendored, no CDN | `ls app/public/fonts/*.woff2 \| wc -l` | 6 |
| P10 | Design tokens | `test -f app/src/styles/theme.css` | exists |
| P11 | Tests green | `make test` | all modules pass |
| P12 | Lint clean | `make lint` | no findings |

### 3.1 What you inherit and MUST NOT modify

| Module | Contract |
|---|---|
| `fincon/db.py` | `LoggedConnection`. Every query logged with caller, duration, rows, SQL, `trace_id`. Raises `SealViolation` on any query naming `data/sealed/` from a caller other than `fincon.validate`. **You MUST route every query through it.** Opening `duckdb.connect()` directly is a defect. |
| `fincon/registry.py` | `@metric(id, title, description, tags)` and `@control(id, title, severity, cfo_explanation, rationale, tags)`. `MetricResult` and `ControlResult` dataclasses — their field lists are the cube's source of truth, see §7. |
| `fincon/config.py` | Every threshold, path and rate. **You MUST NOT inline a threshold anywhere else.** New thresholds go here with a rationale comment stating what the data showed. |
| `fincon/logging.py` | `out/logs/queries.ndjson`, `out/logs/run.ndjson`. |
| `fincon/verify.py` | The 12 checks. You **MAY** add checks; you **MUST NOT** change existing ids or their semantics. |
| `app/src/styles/theme.css` | The tokens in §9. **You MUST NOT add a token, a colour, a shadow or a second accent.** If a panel needs something the tokens do not cover, say so in your turn output rather than improvising. |

### 3.2 What you MUST add

New files only. Nothing in §3.1 gets rewritten.

```
fincon/model.py          §6.1  the view layer
fincon/metrics.py        §6.2  six metrics (file exists as a stub; fill it)
fincon/controls.py       §6.3  seven controls (file exists as a stub; fill it)
fincon/cube.py           §7    the export
tests/test_model.py            view row counts and foot tests
tests/test_cube.py             schema and size assertions

app/src/data/cube.json         generated — gitignored
app/src/lib/format.ts    §9.4  number and currency formatting, one place
app/src/lib/cube.ts            typed accessors over cube.json
app/src/lib/chart.ts     §10.1 the ECharts base theme — ONE file
app/src/components/*     §8    the page
app/src/App.tsx                replaced: one page, three acts
```

---

## 4. Stack

Pinned. Versions were checked against npm on 2026-08-25. **You MUST NOT substitute a
library.** If an install fails, report the exact error and stop.

### 4.1 Python — already installed (P1)

| Package | Role |
|---|---|
| `duckdb` | The only thing that computes a number |
| `typer` + `rich` | CLI, and the projector-legible tables |
| `pandas` | Frame handling between DuckDB and the cube. Never for arithmetic on a displayed figure |
| `jinja2` | The single-file export template |

### 4.2 Node — already installed (P8)

| Package | Version | Role |
|---|---|---|
| `react`, `react-dom` | ^19.1.0 | |
| `vite` | ^6.0.0 | Dev server with HMR — this is the on-stage surface |
| `tailwindcss` + `@tailwindcss/vite` | ^4.0.0 | Tokens via `@theme`, utilities for layout only |
| `echarts` | ^5.5.1 | Every chart. Imported tree-shaken, never from a CDN |
| `@base-ui-components/react` | 1.0.0-rc.0 | Dialog and Collapsible only. **Note: 1.5.x does not exist. Do not "upgrade" it.** |
| `@tanstack/react-table` | ^8.21.3 | Evidence tables in drill-downs only |
| `motion` | ^12.0.0 | One animation, §8.5. Nothing else |

### 4.3 To add

| Package | Version | Role |
|---|---|---|
| `vite-plugin-singlefile` | ^2.3.3 | `make dashboard` inlines JS, CSS and the cube into one HTML file |

Fonts are vendored in `app/public/fonts/` (P9). **You MUST NOT add a `<link>` to any
external host.** The demo runs with wifi off, and that will be demonstrated.

### 4.4 On Flint Chart — OPTIONAL, design-time only

`flint-chart@0.5.1` (Microsoft Research, MIT, zero runtime deps) compiles semantic chart
specs to ECharts option objects. It **MAY** be used as a *generator* while designing: write
the Flint spec, compile it, take the emitted ECharts option, then apply the theme in §10.1
over the top and commit the resulting option object.

It **MUST NOT** be a runtime dependency of the built page. Two reasons, both binding:

1. It is at 0.5.x with twelve releases in as many weeks. A demo artefact does not take an
   API-churn risk it does not need.
2. Flint derives its own colour schemes, formatting and layout. §9 is settled and Flint's
   defaults would fight it. Where they disagree, §9 wins — which means the Flint output is
   an input to be edited, not a component to be rendered.

If you use it, say so in `docs/DECISIONS.md` and record which chart came from which spec.

---

## 5. Domain model

### 5.1 The one rule

**The LLM never computes a number.** Every figure that reaches a human is produced by SQL
executed inside DuckDB, logged with a `trace_id`, and reproducible from that `trace_id`
alone. The model orchestrates; the tool computes. If you find yourself doing arithmetic in
prose or in TypeScript, stop and write a query.

### 5.2 Entities

| Code | Name | Functional currency | Role | Rate to group (USD) |
|---|---|---|---|---|
| 1000 | US parent | USD | Parent, 100% owner of the rest | 1.00 |
| 2000 | — | EUR | Subsidiary | 1.10 |
| 2100 | — | GBP | Subsidiary | 1.27 |
| 3000 | — | SGD | Subsidiary | 0.75 |

Rates are **closing rate, period 2025-01, held constant across FY2024**. That is the only
published rate set in the extract (`accounting_standards/fx/currency_translation_results.json`).
Every consolidated figure **MUST** carry that basis as a caveat. It is already in
`config.ENTITY_TO_GROUP_RATE_BASIS` — use the constant, never retype the sentence.

### 5.3 The eight things that will bite you

These are established facts, verified against the real download. **You MUST NOT re-derive
them, and you MUST NOT build anything that contradicts them.**

1. **Amounts.** Build on `debit_amount` / `credit_amount`. `signed_amount = debit - credit`.
   `local_amount` reconciles to that for 79.67% of lines, sign-flipped for 8.68%, and
   **11.65% fit no form at all**. It is a reconciliation target, never a source. If you
   reference it anywhere, state why in the same turn.
2. **Fiscal scope.** `fiscal_year` is not single-valued. FY2024 P1-P12 is 634,990 lines;
   **FY2025 P1-P2 adds 13,811**. Every view, metric and control **MUST** state its scope in
   the query. A number that silently spans two fiscal years is a defect.
3. **`exchange_rate` is not a group rate.** It converts transaction currency to the
   *entity's* functional currency and is hardcoded `1.0` on home-currency rows, SGD included.
   Cross-entity totals **MUST** apply `config.ENTITY_TO_GROUP_RATE` or be labelled as a sum
   of mixed currencies. Never silently add EUR to SGD.
4. **Normal balance sides are not honoured.** Over FY2024, revenue accounts net to a *debit*
   of 401.9m and cogs to a *credit* of 281.8m. **A conventional P&L is not presentable.**
   Present the income statement as net movement by category, debit-positive, and say so on
   the page. Labelling those lines "revenue" and "cost of sales" in the ordinary sense is a
   fabrication the room would be right to call out.
5. **The year never closes.** There is no year-end close in this extract. The balance sheet
   only foots with the period result shown as **its own line**. With it, all twelve periods
   foot to 0.00 and CTA sits between 2.9% and 14.0% of assets. Show `result_for_period` and
   `cta` as explicit lines. Never merge CTA into equity.
6. **Intercompany is real but hidden.** `trading_partner` is 99.97% null. `reference` on
   `document_type = 'IC'` matches **158 of 158** artefact pairs. Match on `reference`.
7. **The shipped consolidation is a finding, not a source.** `financial_reporting/`'s
   consolidation is a raw untranslated sum of four functional currencies across all 216 line
   items with **zero eliminations**. Cite it as something you found wrong. Never read from it.
8. **Dead columns.** 100% null: `approver`, `tax_code`, `lettrage`, `lettrage_date`,
   `auxiliary_account_number`, `auxiliary_account_label`. 99.98% null: `predecessor_line_id`.
   96.84%: `transaction_amount`. 68.60%: `cost_center`. **`approver` being null kills
   segregation-of-duties as conventionally designed** — C14 in §6.3 is the reframing, and it
   **MUST** be labelled as a proxy on the page.

### 5.4 Questions this page MUST refuse to answer

Rendered verbatim in Act 3, §8.4. Refusing well is a feature.

- **Who approved anything** — `approver` 100% null.
- **Tax position** — `tax_code` 100% null.
- **Aged open-item reconciliation** — `lettrage` 100% null.
- **An IAS 7 cash flow** — operating/investing/financing is not derivable.
- **IFRS vs local GAAP** — `ledger` has exactly one value, `0L`.
- **A dated group consolidation** — one rate set, period 2025-01 only.
- **Whether an entry is fraudulent** — nothing in the warehouse says so. By design.

### 5.5 The seal

The four label columns (`is_fraud`, `is_anomaly`, `fraud_type`, `anomaly_type`) were dropped
at ingest, **before the warehouse existed**, and quarantined in `data/sealed/`. The extract's
own `labels/` directory went with them.

**Everything under `data/sealed/` is off limits.** Do not read it, attach it, join to it,
glob it, or name it in any file other than `fincon/validate.py`. Do not open it "just to
check the schema". `fincon/db.py` will raise `SealViolation` and log the attempt to
`out/logs/run.ndjson`, which check S3 reads back **in public, on the page**.

Every control in §6.3 **MUST** derive from accounting logic and statistical properties alone.

---

## 6. Compute layer

### 6.1 `fincon/model.py` — the view layer

Five views. Build once at startup via `build_all(con)`, which returns a dict of view name →
row count for check D1 to read. All are `create or replace view` over `je_raw` — no
materialisation, no ETL, no second copy of the data.

| View | Grain | Must contain |
|---|---|---|
| `dim_entity` | entity | `entity_code`, `entity_name`, `functional_currency`, `closing_rate`, `average_rate`, from `config.ENTITY_TO_GROUP_RATE` |
| `dim_account` | GL account | `gl_account`, `description`, `account_class`, `account_sub_class_name`, `statement_category`, `is_balance_sheet` |
| `dim_period` | fiscal period | `period_key` (`YYYY-PP`), `fiscal_year`, `fiscal_period`, `period_end_date`, `is_demo_scope` |
| `fct_journal` | one JE line | Everything below |
| `fct_trial_balance` | entity × period × account | `opening_*`, `movement_*`, `closing_*` in both local and group |

`fct_journal` is the spine. It **MUST** carry:

```
document_id, line_number, entity_code, entity_name, functional_currency,
fiscal_year, fiscal_period, period_key,            -- fiscal_year || '-' || lpad(period,2,'0')
posting_date, document_date, document_type,
gl_account, statement_category, account_class, is_balance_sheet,
transaction_currency, exchange_rate,
debit_amount, credit_amount, local_amount,          -- local_amount carried, NEVER summed
signed_amount,                                      -- debit_amount - credit_amount  (§5.3.1)
signed_amount_group,                                -- signed_amount * closing|average rate
rate_applied,                                       -- 'closing' | 'average', for the receipt
is_manual, is_post_close, business_process, ledger,
created_by, source_system, reference, header_text, cost_center, profit_center
```

Balance sheet lines translate at closing rate, income statement lines at average rate. The
residual between the two is what the CTA line absorbs. `rate_applied` exists so a reader can
see which was used without reading the view definition.

`local_amount` is carried through **unchanged and unsummed**, for exactly one purpose: so
that the data-quality note in §8.4 can quantify how badly it disagrees.

**Eliminations.** `dim_ic_pair` **MAY** be built from `reference` on `document_type = 'IC'`
(§5.3.6). It is **OPTIONAL** in this build — include it only if Act 2's entity waterfall
(§10.3) reads better with an explicit eliminations bar. If you build it, the elimination
value **MUST** appear as its own labelled bar, never netted silently into an entity.

### 6.2 `fincon/metrics.py` — six metrics

Contract, per §3.1. Every metric function:

- **MUST** be decorated `@metric(id, title, description, tags)`.
- **MUST** take a `LoggedConnection` as its first argument and **MUST NOT** open its own.
- **MUST** return a `MetricResult` carrying `value`, `sql`, `trace_id`, `row_count`,
  `currency`, `as_of` and `caveats`.
- **MUST NOT** compute in Python. If a value needs arithmetic, the arithmetic is in SQL.
- **MUST** state its fiscal scope in the query text.

Two caveats are true of every consolidated figure and **MUST** be attached to all six:

```python
GROUP_CAVEATS = [
    f"Group currency {config.GROUP_CURRENCY}; {config.ENTITY_TO_GROUP_RATE_BASIS}.",
    "Amounts derive from debit_amount / credit_amount; local_amount does not reconcile (D001).",
]
```

| id | Title | Signature | Feeds |
|---|---|---|---|
| `group_position` | Group position | `(con, period)` | Act 2 KPI row |
| `entity_contribution` | Entity contribution | `(con, measure='net_income', period=None)` | Act 2 waterfall |
| `period_trend` | Period trend | `(con, measure='net_income', entity=None)` | Act 2 trend |
| `consolidated_balance_sheet` | Consolidated balance sheet | `(con, period, entities=None)` | Act 2 statement |
| `consolidated_income_statement` | Consolidated income statement | `(con, period_from, period_to, entities=None)` | Act 2 statement |
| `document_detail` | Document detail | `(con, document_id)` | Drill terminal |

**`group_position`** returns exactly one row: `lines`, `documents`, `entities`, `periods`,
`total_debits_group`, `total_credits_group`, `net_income_group`, `total_assets_group`,
`documents_failing_integrity`, `exception_count`, `value_at_risk_group`. It is the only
metric the headline sentence reads from, so the headline cannot drift from the KPI tiles.

**`consolidated_balance_sheet`** **MUST** emit `result_for_period` and `cta` as their own
rows (§5.3.5) and **MUST** carry the caveat that this extract never closes the year.

**`consolidated_income_statement`** **MUST** carry, verbatim, the §5.3.4 caveat about normal
balance sides. Present it as net movement by category, ordered
`revenue, cogs, operating_expense, other_income_expense, tax, other`.

**`period_trend`** returns 12 rows for FY2024 P1-P12. Where a measure is undefined for a
period it returns `null`, never `0` — see §12.

### 6.3 `fincon/controls.py` — seven controls

Contract, per §3.1. Every control:

- **MUST** be decorated `@control(id, title, severity, cfo_explanation, rationale, tags)`.
- **MUST** return a `ControlResult` with `exception_count`, `value_at_risk`, `currency`,
  `population`, `sample` (≤ 50 rows), `exceptions` (the full frame), `sql`, `trace_id`.
- **MUST** set `insufficient_data=True` rather than returning zero when it cannot run.
- **MUST NOT** hardcode a threshold. Every number lives in `config.py` with a rationale
  comment stating **what the distribution showed**, not what felt right.
- **MUST NOT** name `data/sealed/`, or any label column, anywhere.

`cfo_explanation` is what gets read aloud in the room. Write it for someone who has never
seen a journal entry. One sentence: what it is, why it matters.

| id | Title (this is the UI label — never "C04") | Sev | Threshold source |
|---|---|---|---|
| C01 | Journal entries that do not balance | high | `BALANCE_TOLERANCE` — 0.01, the smallest real difference at 2dp |
| C03 | Postings made after the period was closed | medium | none; `is_post_close` is a flag |
| C04 | Material manual journal entries | high | `CONTROL_C04_MANUAL_MATERIALITY` |
| C07 | Suspiciously round amounts | medium | exact multiples of 100,000 and 10,000 |
| C11 | Duplicate postings | high | same entity + account + amount + reference within a period |
| C12 | Value concentrated at period end | medium | `CONTROL_C12_TAIL_DAYS`, `CONTROL_C12_SHARE` |
| C14 | Manual value concentrated in one person | medium | `CONTROL_C14_SHARE` |

**Setting a threshold — the procedure, which is not optional.** For each threshold: query the
distribution **first**, look at what came back, then choose the number, then write what you
saw into the rationale comment. Three controls in the previous build returned nothing on
their first run; two were threshold artefacts and one was a match-key error. A control that
returns zero on its first execution **MUST** be investigated before you move on, not after.

**C14 MUST be labelled a proxy** wherever it appears. `approver` is 100% null, so this is
posting concentration standing in for segregation of duties. Say that in `cfo_explanation`.

**C01 is the anchor.** It finds 21 documents out of 174,944 (Appendix A). It is small,
certain, and immediately legible — put it first in Act 1 regardless of value at risk if the
ranking would otherwise bury it.

### 6.4 Ranking

Act 1 orders exceptions by `value_at_risk` descending, except that any `high` severity
control **MUST** outrank any `medium`, and `medium` any `low`. Ranking is computed in SQL in
`fincon/cube.py` and **MUST NOT** be recomputed in TypeScript.

`value_at_risk` is **the money the exception population touches**. It is not a loss estimate
and the UI **MUST NOT** describe it as one. The label on the page is
`Value at risk` with the tooltip `Total absolute value of the entries flagged. Not an
estimate of loss.`

---

## 7. The cube contract

`fincon/cube.py` exposes `cli export-cube`, which writes `app/src/data/cube.json`. This is
the **only** interface between Python and the browser. There is no API.

### 7.1 Rules

- **R1.** Every figure the page displays **MUST** already be in the cube. The frontend
  **MUST NOT** sum, average, divide, or derive a percentage. It formats and it lays out.
  Anything else is a defect against §5.1.
- **R2.** Every object carrying a number **MUST** carry the `trace_id` that produced it.
- **R3.** The cube **MUST** be ≤ **2 MB** on disk. `cli export-cube` **MUST** assert this and
  fail loudly if exceeded. The previous build's full exception set was 296,354 rows for one
  control — inlining it would have been a 40 MB page.
- **R4.** Exceptions are inlined **top 50 by absolute value per control**, plus counts. The
  full sets stay in `out/exceptions/<id>.json`. The UI states `Showing 50 of 4,318`.
- **R5.** The cube **MUST** carry a `generated_at`, the `git` commit, and the row count of
  `je_raw`, so a stale cube is visible rather than silent.
- **R6.** `cli export-cube` **MUST NOT** be able to write a label column into the cube. Assert
  it: after building, check no key in the serialised JSON matches `config.LABEL_COLUMNS`, and
  raise if one does.

### 7.2 Schema

```jsonc
{
  "meta": {
    "generated_at": "2026-08-25T09:14:02Z",
    "commit": "8d20dc4",
    "source_rows": 648801,
    "fiscal_scope": "FY2024 P1-P12",
    "group_currency": "USD",
    "rate_basis": "closing rate, period 2025-01, held constant across FY2024"
  },

  "headline": {
    "sentence": "Four entities, 648,801 journal lines, FY2024. Three findings need a decision.",
    "template_id": "headline_v1",
    "trace_ids": ["…"]
  },

  "kpis": [
    { "id": "net_income", "label": "Net result", "value": -1234567.89, "currency": "USD",
      "delta": { "value": 0.037, "basis": "vs P11", "direction": "up" },
      "rag": "amber", "trace_id": "…", "caveats": ["…"] }
  ],

  "attention": [
    { "id": "C01", "rank": 1, "title": "Journal entries that do not balance",
      "severity": "high", "cfo_explanation": "…one sentence…",
      "exception_count": 21, "population": 174944,
      "value_at_risk": 4821993.12, "currency": "USD",
      "rag": "red", "insufficient_data": false,
      "by_entity": [ { "entity_code": "2000", "count": 9, "value_at_risk": 1.2e6 } ],
      "sample": [ { "document_id": "…", "line_number": 3, "…": "…" } ],
      "sample_columns": [ { "key": "document_id", "label": "Document", "align": "left" } ],
      "sql": "select …", "trace_id": "…",
      "caveats": ["…"], "full_set_path": "out/exceptions/C01.json" }
  ],

  "position": {
    "balance_sheet": { "rows": [ … ], "sql": "…", "trace_id": "…", "caveats": [ … ] },
    "income_statement": { "rows": [ … ], "sql": "…", "trace_id": "…", "caveats": [ … ] },
    "entity_contribution": { "rows": [ … ], "sql": "…", "trace_id": "…", "caveats": [ … ] },
    "period_trend": { "rows": [ … ], "sql": "…", "trace_id": "…", "caveats": [ … ] }
  },

  "verification": [
    { "id": "D1", "group": "Data", "label": "Warehouse exists — rows, documents, entities, periods",
      "status": "pass", "detail": "648,801 lines, 174,944 documents, 4 entities, 14 fiscal periods",
      "evidence": "select count(*) …", "ms": 52.0 }
  ],

  "limits": {
    "cannot_answer": [ { "question": "Who approved anything", "why": "approver is 100% null" } ],
    "thresholds":    [ { "name": "RAG_EXCEPTION_AMBER", "value": 0.005, "rationale": "…" } ],
    "policies":      [ { "name": "Translation", "detail": "…" } ],
    "data_quality":  [ { "name": "local_amount", "detail": "reconciles for 79.67% of lines…" } ]
  }
}
```

`verification` is `out/verification.ndjson` parsed line by line — same shape, no
transformation. `limits.thresholds` is read from `fincon/config.py` **by introspection**, not
retyped. An executive asks "who set that threshold"; the answer must be one click, and it
must be impossible for the page and the config to disagree.

---

## 8. The page

One route. Three acts, in this order, top to bottom. The order is the argument: *here is
what's wrong → here is the position it sits in → here is why you can believe both.*

Max content width `1180px`. Canvas `--color-canvas`. Cards are `--color-surface` with a
hairline `--color-rule` border and no shadow.

### 8.0 Masthead — fixed, 64px

Left: `Group consolidation · FY2024` in `--font-serif` at `--text-title`.
Beneath, in `.label`: `Four entities · USD, EUR, GBP, SGD · translated at closing rate, 2025-01`.

Right: three anchor links — `Attention · Position · Proof` — that scroll to each act. These
are **anchors, not routes**. The URL **MAY** carry a hash; there is no router.

Far right: a single `Show workings` affordance that opens the SQL dialog (§11.2) for the
whole page, listing every `trace_id` in the cube.

### 8.1 Act 1 — What needs your attention

**This is the most important section and it goes ABOVE the financials.** Every previous
version of this page buried it. Do not.

Opens with the headline sentence from `cube.headline.sentence`, set in `--font-serif` at
`--text-figure`, max 90 characters, generated from a template over real figures. It **MUST
NOT** be prose you wrote — the template lives in `fincon/cube.py` and its inputs are
`trace_id`-backed.

Then the ranked exception list, one row per control, ordered per §6.4. Each row:

| Element | Rule |
|---|---|
| Title | The plain-English title. **Never `C04`.** The id appears only inside the expanded evidence. |
| Explanation | `cfo_explanation`, one sentence, `--color-ink-muted` |
| Severity | Text chip — `High` / `Medium` / `Low` — with a RAG dot. **Both.** Colour is never the only signal; someone in the room is colour-blind. |
| Count | `21 of 174,944 documents` — always the population, never a bare count |
| Value at risk | Right-aligned, `.tabular`, currency labelled, §6.4 wording |
| Entity strip | A 4-cell inline sparkbar showing which entities carry it. No legend — the entity codes are the labels |

Rows are `Collapsible`. Expanded reveals: the sample table (§11.1), the `Showing 50 of N`
line, the caveats, and the `Show workings` button (§11.2).

**At most seven rows.** If a control returns nothing it still appears, showing its observed
maximum against the threshold — see §12. Zero is not a result.

### 8.2 Act 2 — The position

Four KPI tiles across, then two charts, then two statements.

**KPI tiles.** `cube.kpis`, exactly four: `Net result`, `Total assets`, `Documents failing
integrity`, `Value at risk`. Each tile: label in `.label`, value in `--font-serif` at
`--text-figure` with `.tabular`, currency label beneath, delta with basis (`vs P11`), and a
RAG dot with its text label. A tile with no comparative shows `no comparative` in
`--color-ink-subtle`, never a `0.0%`.

**Charts.** Two only — §10.3 (entity waterfall including the CTA bar) and §10.4 (12-period
trend). Each carries a one-line takeaway caption stating **the point**, not describing the
axes.

**Statements.** Balance sheet and income statement, side by side above `1100px`, stacked
below. Group total, entity columns, `result_for_period` and `cta` as explicit labelled rows
(§5.3.5). The income statement **MUST** print its §5.3.4 caveat directly beneath the table,
not in a tooltip.

### 8.3 Act 3 — How we know

Two blocks.

**Verification.** The twelve checks from `cube.verification`, grouped `Data` / `Seal` /
`Built`, each row: id, label, status chip, detail, and a `Collapsible` revealing the SQL that
produced the status. Rows enter with the §8.5 animation.

The `Seal` group is the point of the demo. Give it a short standfirst above it:
*The four label columns were removed before this warehouse existed. S3 reads back every
attempt to open the quarantine — including any this session made.*

A check **MUST** be able to go red. If one is red, it renders red. There is no path in the
code that suppresses a failure.

**Method and limits.** A `Collapsible`, closed by default, containing four lists from
`cube.limits`: translation and scope policies, RAG thresholds with rationale (introspected
from `config.py`, §7.2), data-quality notes including the `local_amount` reconciliation rate,
and the **cannot answer** list from §5.4 verbatim.

Executives trust dashboards that state their own limits. This section is why the rest is
credible, so it is on the page — not in a README.

### 8.4 What is NOT on this page

No Sankey. No cash flow. No constant-currency toggle. No entity multi-select. No period
range picker. Each is in Appendix B with the reason. **Do not add them back.**

### 8.5 Motion

Used **once**: verification rows entering, 220ms `ease-out`, 2px rise, no bounce, staggered
by `config.VERIFY_STAGGER_MS`. Disabled under `prefers-reduced-motion`. `motion` is imported
for this and nothing else. Any other animation is a defect.

---

## 9. Design system

The reference points are a well-set annual report and the FT. **Not** a BI tool, not a
consulting deck, not a data-science notebook.

### 9.1 Tokens — settled, in `app/src/styles/theme.css`

**You MUST NOT add, rename or override a token.** Never hardcode a colour in a component.

| Group | Tokens |
|---|---|
| Surface | `--color-canvas` `#FBFAF8` (warm paper, never pure white) · `--color-surface` `#FFFFFF` · `--color-sunken` `#F4F2EF` |
| Ink | `--color-ink` `#16161A` · `--color-ink-muted` `#6B6B73` · `--color-ink-subtle` `#9C9CA4` |
| Structure | `--color-rule` `#E6E3DE` — hairline borders do the work shadows would |
| Accent | `--color-accent` `#1B4D7A` · `--color-accent-weak` `#EAF0F6`. **One** accent, interaction only, never decoration |
| RAG | `--color-red` `#A32A28` · `--color-amber` `#8A5A16` · `--color-green` `#2C6142`, each with a desaturated `-bg` |

### 9.2 Typography

Vendored IBM Plex, `app/public/fonts/`. No Google Fonts, no CDN.

- **Plex Sans** — UI and labels.
- **Plex Serif** — headline figures and section titles. A serif on the big numbers is the
  cheapest way to look unlike Power BI.
- **Plex Mono** — SQL and evidence.

Scale: `11 / 13 / 15 / 20 / 32 / 48` as `--text-micro` → `--text-hero`. **Resist anything
between 20 and 32** — the jump is what creates hierarchy.

Every number carries `.tabular`. No exceptions, including inside charts and tooltips.

### 9.3 Rules

- Hairline borders and whitespace carry the structure. **No drop shadows, no gradients, no
  glassmorphism, no rounded-corner inflation.**
- RAG is **status only, never decoration**. Green must be genuinely rare. If half the page is
  green, the palette is broken and so is the analysis.
- Colour is **never the only signal**. Every RAG dot pairs with a text label.
- No pie charts above three slices. No 3D. No dual-axis charts. No stacked bars where the
  comparison that matters is between series rather than totals.
- Every chart gets a one-line takeaway caption stating **the point**.
- Density target: an executive gets the top of the page in **30 seconds**. If a panel needs a
  legend to be understood, redesign it.

### 9.4 Numbers — one implementation, `app/src/lib/format.ts`

- Thousands separators always.
- Above `config.DECIMALS_CUTOFF` (10,000): thousands, **no decimals**.
- Below it: whole currency units.
- Negatives in parentheses, not with a minus sign — this is a financial statement.
- Currency **always** labelled. **Never mix currencies in one column without a label.**
- Percentages: one decimal, always signed for deltas.
- Right-align every numeric column. Consistent decimals within a column.
- `null` renders as `—` (em dash), never `0`, never blank.

### 9.5 Data-storytelling rules that govern layout

These are the reason the page is ordered the way §8 says.

1. **Answer first.** The headline sentence states the conclusion. Everything below it is
   support. Nobody scrolls to find out what you think.
2. **Rank by consequence, not by convenience.** Act 1 orders by money, not by control id,
   not by count, not alphabetically.
3. **One idea per panel.** If a panel needs the word "and" to describe it, split it.
4. **Direct labelling beats legends.** Put the entity code at the end of its bar. A legend is
   a lookup table you are asking a CFO to hold in memory.
5. **Grey is a decision.** Everything that is not the point is `--color-ink-muted`. Emphasis
   comes from removing weight elsewhere, not from adding colour.
6. **Show the thing you would rather hide.** The CTA bar and the eliminations bar get their
   own labelled bars. Burying FX inside an entity total is exactly what the room suspects
   finance of doing.
7. **State the denominator.** `21 of 174,944` — never `21`.
8. **Uncertainty is content.** Caveats sit next to the number, at `--text-micro`, not behind
   a tooltip and not in an appendix.
9. **No number without a receipt.** Every figure is one click from its SQL. That affordance
   is built into the first component you write, not the last.

---

## 10. Chart specification

Five charts total. Two in Act 2, one in Act 1 (the inline entity strip), two optional in
Act 3. ECharts only, themed once.

### 10.1 `app/src/lib/chart.ts` — the base theme, ONE file

Exports `baseOption()` returning the shared ECharts option fragment, and `useChart(ref,
option)` for lifecycle. Every chart in the app **MUST** compose from `baseOption()`. A chart
that sets its own colours, fonts or grid is a defect.

The theme **MUST** set:

- `color`: a single-hue ramp derived from `--color-accent`, read from CSS custom properties
  at runtime — **not retyped as hex in TypeScript.**
- `textStyle.fontFamily`: `--font-sans`; tooltips and axis labels use `tabular-nums`.
- `grid`: generous left padding for right-aligned value labels; `containLabel: true`.
- `xAxis.axisLine` / `yAxis.axisLine`: hidden. `splitLine` a single hairline in
  `--color-rule`. **No chart junk.**
- `tooltip.trigger: 'axis'`, `axisPointer.type: 'line'`, background `--color-surface`, one
  hairline border, no shadow.
- `animationDuration: 0`. Charts do not animate; §8.5 is the only motion on the page.

### 10.2 Act 1 — entity strip

Four inline cells per exception row, one per entity, height 20px. Fill height encodes that
entity's share of the control's value at risk; the entity code sits beneath in `.label`.
Not an ECharts instance — plain divs. An SVG chart engine for four bars is the kind of thing
this build exists to stop.

Takeaway: none. It is a glyph, not a chart.

### 10.3 Act 2 — entity contribution waterfall

- **Data:** `cube.position.entity_contribution.rows`.
- **Mark:** waterfall (ECharts stacked bar with a transparent placeholder series).
- **Bars, in order:** `1000`, `2000`, `2100`, `3000`, then **`FX translation (CTA)`** as its
  own labelled bar, then **`Eliminations`** if §6.1 built it, then `Group total`.
- **Colour:** every entity bar `--color-ink-muted`. The CTA and eliminations bars
  `--color-accent`. The total bar `--color-ink`. Three weights, no palette.
- **Labels:** direct, at the end of each bar, `.tabular`, currency in the axis title not on
  every label.
- **Takeaway caption:** states how much of the group result is trading and how much is
  translation. Generated from the cube, not written by hand.

The CTA bar is the point of this chart. If it is not visually distinct, the chart has failed.

### 10.4 Act 2 — twelve-period trend

- **Data:** `cube.position.period_trend.rows`, FY2024 P1-P12.
- **Mark:** line, group total, single series, `--color-accent`, 1.5px, no area fill, no
  markers except the final point which carries a direct label.
- **Annotation:** a `markPoint` on February 2024, labelled `Assets negative — see limits`.
  This is real in the data (Appendix A) and someone will ask. Annotating it first is how you
  own it rather than get caught by it.
- **Axis:** periods as `P1 … P12`, not dates. Y axis in thousands, labelled once.
- **Takeaway caption:** names the largest movement and its period.

### 10.5 Act 3 — OPTIONAL

**Benford's Law**, per entity: observed vs expected leading-digit distribution as paired
bars, expected in `--color-ink-subtle`, observed in `--color-accent`. Include **only if** it
carries a takeaway caption a CFO can act on. A chart that means "the numbers look normal" is
worth 30 seconds; a chart that means "entity 2100 does not" is worth the page space. If the
data says the former, cut it.

**Do not build a Sankey.** Appendix B.

---

## 11. Interaction and drill

Three interactions exist. There are no others.

### 11.1 Expand an exception

`Collapsible` on the row. Reveals a `@tanstack/react-table` of `sample` using
`sample_columns` for labels and alignment. Sorting is client-side and permitted — sorting
rows is not deriving a number. Filtering, aggregating or totalling in the table is **not**
permitted.

Beneath the table: `Showing 50 of 4,318 · full set in out/exceptions/C07.json`.

Clicking a `document_id` opens §11.3.

### 11.2 Show workings

A Base UI `Dialog`. Given a `trace_id`, it shows:

- The SQL, in `--font-mono`, syntax-uncoloured, selectable.
- Duration in ms, row count, calling module, and the `trace_id` itself.
- The caveats attached to that result.
- A copy button.

**Build this into the very first component you write, not the last.** It is the point of the
demo. A dialog bolted on at the end always ends up covering three panels out of twelve.

Every figure on the page **MUST** reach this in one click. That includes KPI tiles, statement
rows, chart takeaway captions, and every verification row.

### 11.3 Drill to a document

From an exception sample row, opens a `Dialog` showing every line of that journal entry from
`document_detail`: line number, account, debits, credits, and whether the document foots.
This is the end of the drill path — the source record. No further navigation.

### 11.4 Not built

No global filters. No cross-filtering. No period picker. No entity multi-select. The page
shows FY2024, group, all entities, and drills on demand. Appendix B has the reasoning; the
short version is that every filter is a control the CFO must operate correctly under
observation, and none of them changes the argument the page is making.

---

## 12. Empty, insufficient and failure states

**Fail loudly.** A blank panel and a zero are both lies.

| Situation | Render |
|---|---|
| Control found nothing, and could run | The row, with `No exceptions above threshold. Observed maximum: 84,200 USD against a 100,000 threshold.` and a green dot |
| Control could not run (`insufficient_data`) | The row, with a distinct **grey** state, the reason, and what would populate it. **Not** green, **not** zero |
| Metric returned zero rows | A bordered panel stating which query returned nothing and its `trace_id`. Never an empty card |
| A KPI has no comparative | `no comparative` in `--color-ink-subtle`. Never `0.0%` |
| `cube.json` missing or stale | A full-width banner: which file, its `generated_at`, and the command to regenerate. The page still renders what it has |
| A verification check fails | Red, in place, with its evidence. **No code path suppresses this.** |
| A `null` in a table | `—` |

The `empty` status is styled differently from **both** pass and fail. "This does not exist
yet" is a third thing and must look like a third thing.

---

## 13. Build and run

### 13.1 Make targets to add

```make
cube:       ## Export app/src/data/cube.json from the warehouse
	$(PY) -m fincon.cli export-cube

dashboard:  ## Build the single self-contained HTML file into out/static/
	$(PY) -m fincon.cli export-cube
	$(NPM) run build:single
```

`make dev` (existing) is the on-stage surface. The loop is: write a metric → `make cube` →
Vite HMR picks up the changed JSON → the panel updates. About three seconds, with nothing
between the tool and the screen.

`package.json` gains `"build:single": "tsc -b && vite build --config vite.single.config.ts"`,
where that config adds `vite-plugin-singlefile` and outputs `out/static/dashboard.html`.

### 13.2 Order of work — follow it

Each step ends with something on screen. **Do not proceed past a step you have not looked at
in a browser.**

1. `fincon/model.py`, `tests/test_model.py`. Assert `fct_journal` row count equals FY2024 +
   FY2025 lines, and that FY2024 documents foot to 0.00 across all twelve periods.
2. `fincon/cube.py` emitting `meta` and `verification` only. Wire `cli export-cube`.
3. `app/src/lib/chart.ts`, `format.ts`, `cube.ts`. **`ShowWorkings` dialog (§11.2).**
4. Act 3, verification block. It renders from data that already exists — you get a real
   screen before writing a single metric.
5. `fincon/metrics.py`, one metric at a time. After each: `make cube`, look at the screen.
6. Act 2 — KPI tiles, then the waterfall, then the trend, then the statements.
7. `fincon/controls.py`, one control at a time, **querying the distribution before setting
   each threshold** (§6.3).
8. Act 1 — headline, ranked list, expand, drill.
9. Act 3, method and limits block.
10. `make dashboard`. Open the file with wifi off. Look at it.

### 13.3 After the build

- Append to `docs/JOURNAL.md`: what was built, what surprised you.
- Add entries to `docs/DECISIONS.md` for every non-obvious choice — **new entries, never
  edit an old one.**
- Update `docs/CONTROLS.md`: one section per control, with the threshold and what the
  distribution showed.
- Run `make sync-docs`.
- If anything in this file turned out to be wrong, **fix this file in the same turn.**

---

## 14. Definition of done

Every box **MUST** be checked, with the command run and its output shown.

**Correctness**

- [ ] `make test` passes. `make lint` clean.
- [ ] `make verify` writes 12 rows. B1–B5 are populated, not empty.
- [ ] `grep -rn "data/sealed" fincon/ app/src/` returns hits in `validate.py`, `config.py`
      and `db.py` only.
- [ ] `grep -rniE "is_fraud|is_anomaly|fraud_type|anomaly_type" app/src/ fincon/cube.py`
      returns nothing.
- [ ] No `duckdb.connect(` outside `fincon/db.py`.
- [ ] No numeric literal threshold outside `fincon/config.py`.
- [ ] Every metric and control is reachable from `cli catalogue`. **No hardcoded list of ids
      exists anywhere in the repo.**
- [ ] Every figure in `cube.json` has a non-null `trace_id`, and each resolves via
      `cli logs by-trace <id>`.
- [ ] `cube.json` ≤ 2 MB.
- [ ] Grep the frontend for arithmetic on cube values: no `reduce(`, no `+`, no `/` applied
      to a displayed figure. Formatting only.

**Data honesty**

- [ ] Every consolidated figure states the rate basis.
- [ ] Every view, metric and control states its fiscal scope.
- [ ] The income statement prints the normal-balance-sides caveat on the page.
- [ ] `result_for_period` and `cta` appear as their own labelled rows.
- [ ] No panel depends on a column over 90% null.
- [ ] C14 is labelled a proxy wherever it appears.
- [ ] A control returning nothing shows its observed maximum, not a zero.

**Visual**

- [ ] Opened in a real browser at 1440×900 and at 1280×800. Screenshot both.
- [ ] The top of the page reads in 30 seconds. Time yourself.
- [ ] Green appears at most twice.
- [ ] Every RAG dot has a text label beside it.
- [ ] Every number has `.tabular`. Every currency is labelled.
- [ ] Every chart has a takeaway caption that states a point.
- [ ] No shadow, no gradient, no second accent colour. `grep -rn "shadow-\|gradient" app/src/`
      returns nothing.
- [ ] Devtools Network panel shows **zero** external requests.

**The demo**

- [ ] `make dev` renders the page with HMR working.
- [ ] `make dashboard` produces one HTML file that opens from `file://` **with wifi off**.
- [ ] `Show workings` reaches every figure in one click, including in the single-file build.
- [ ] A deliberately broken check renders red. **Prove it:** temporarily break one, screenshot
      the red state, revert. A check that has only ever been seen green has not been tested.

---

## Appendix A — verified numbers

Established against the real download. **Do not re-derive. Do assert against.**

| | |
|---|---|
| Shape | 648,801 lines · 174,944 documents · 49 raw columns · 45 in the warehouse |
| Entities | 1000 USD (parent), 2000 EUR, 2100 GBP, 3000 SGD — all 100% owned |
| Fiscal scope | FY2024 P1-P12 = 634,990 lines. **FY2025 P1-P2 = 13,811.** 14 distinct periods |
| Format | CSV + JSON. **No parquet anywhere** in the raw extract |
| `local_amount` | = debit−credit for 79.67%, sign-flipped 8.68%, ×`exchange_rate` 77.09%. **11.65% fit no form** |
| `exchange_rate` | Transaction → entity functional. Hardcoded `1.0` on home-currency rows including SGD. **Not a group rate** |
| Group rates | 1000 = 1.00, 2000 = 1.10, 2100 = 1.27, 3000 = 0.75. Closing, period 2025-01, held constant |
| Normal balance sides | **Not honoured.** FY2024 revenue nets to a debit of 401.9m; cogs to a credit of 281.8m |
| Year-end close | **Never happens.** Balance sheet foots only with `result_for_period` shown. All 12 periods then foot to 0.00; CTA is 2.9%–14.0% of assets |
| Integrity | **21 of 174,944** documents do not balance. Listed individually in `PROFILE.md` §7 |
| Intercompany | `trading_partner` 99.97% null, but `reference` on `document_type='IC'` matches **158 of 158** pairs |
| Shipped consolidation | Untranslated sum of four currencies, 216 line items, **zero eliminations**. A finding, never a source |
| Dead columns | 100% null: `approver`, `tax_code`, `lettrage`, `lettrage_date`, `auxiliary_account_*`. 99.98%: `predecessor_line_id`. 96.84%: `transaction_amount`. 68.60%: `cost_center` |
| Oddity | **February 2024 shows negative consolidated assets (−107.6m).** Real in the data. Annotate it (§10.4) before someone asks |
| Labels (sealed) | 12,605 `is_fraud`, 25,994 `is_anomaly` — 1.94% / 4.01%. Never open these |

Full evidence: `PROFILE.md`, and Appendix A of `docs/cfo-demo-prompt-pack.md`.

---

## Appendix B — deliberately cut, with reasons

**Do not add these back.** Each was in a previous build and each cost more than it returned.
If you believe one is essential, say so in your turn output and let the operator decide — do
not build it and ask afterwards.

| Cut | Was | Why |
|---|---|---|
| Sankey of funds flow | Prompt 2 §5 | Needs classifications the extract does not carry (§5.4). Beautiful and unfalsifiable — the worst combination on this page |
| Cash movement panel | `cash_flow_summary` | Not an IAS 7 statement and cannot be made into one. Labelling it "cash flow" is the fabrication the room is watching for |
| Constant-currency toggle | `fx_neutral_growth` | One rate set held constant across FY2024 means reported and constant-currency differ only marginally. A toggle that barely moves teaches the room the controls are decorative |
| Trial balance panel | `trial_balance` metric | 45,000 rows an executive will not read. Reachable via `cli metrics run trial_balance`; keep it in the CLI |
| Account drilldown panel | `account_drilldown` | The drill path that matters is exception → document. An intermediate account step adds a click and no decision |
| Controls C02, C05, C06, C09, C10, C13 | 14 controls | C02 duplicates verification check D2. C05 (weekend) and C13 (rare pairings) are low severity and dilute a ranked list. C06 overlaps C03. C09 is D001 restated — it belongs in the limits section as a data-quality note, not as a finding. C10 (GR/IR) is genuinely CFO-legible and **MAY** be added if Act 1 has fewer than five populated rows |
| Global filters | Prompt 2 "Interactivity" | Every filter is a control the CFO must operate correctly, live, under observation. None changes the argument the page makes |
| Verification as its own tab | `App.tsx` tabs | The proof is only persuasive next to the claims. A tab makes it optional |
| `/api` bridge | `vite.config.ts` plugin | Three moving parts — a Vite plugin, a detached Python process and a polled file — so the console could have a button. The cube replaces all of it |
| Second accent colour | — | There is one accent. There has always been one accent |

---

## Appendix C — the opening prompt

```
Read docs/BUILD_SPEC.md end to end, then run the §3 preconditions table and show me
the output before you write anything.

Then build it in the §13.2 order. Stop after each numbered step and show me the
screen — I want to watch the page appear.

Do not rebuild anything in Appendix A. Do not add anything in Appendix B.
Every threshold in config.py, queried before it is set.

Finish on §14. I want the red-check screenshot.
```
