# CFO Live Demo — Agent Prompt Pack (Draft 3)

> **Superseded, 2026-08-25.** This is the original run sheet. Its architecture sections
> (panels in `app/src/panels/`, the `/api` bridge, the registry, PROMPT 1 and PROMPT 2)
> describe a design the repo no longer uses. **Read `docs/STATUS.md` and
> `docs/BUILD_SPEC.md` instead.** Kept for the run-of-show, the recovery prompts and the
> live request library, which are all still good.


**Dataset:** `VynFi/vynfi-sap-showcase` — 648,801 JE lines / 174,944 journal entries / 49 columns, 4 SAP company codes (1000 USD, 2000 EUR, 2100 GBP, 3000 SGD), FY2024 P1–P12 **plus 13,811 lines in FY2025 P1–P2**, 9 transaction currencies, with intercompany, FX translation, subledgers, financial statements, Sankey flows, COSO controls and audit artefacts. Public, ungated, 206 files, 1.9 GB, CSV + JSON (**no parquet**).

> **Read the "Data reality check" section below before running any prompt.** Every shape claim in this pack has now been executed against the real download; several earlier assumptions were wrong.

**Demo thesis:** *"We compressed the analyst loop from a week to a conversation — and left behind an auditable tool, not a slide."*

---

## Data reality check — verified against the real download (2026-08-24)

Everything here was executed against `data/raw/` after a full `hf download`, using DuckDB over
`journal_entries.csv`. Where it contradicts anything else in this pack, **this section wins**.
This section is the argument; **Appendix A at the end of this pack is the number sheet** — every
distribution and percentage, for you to have open on a second screen when someone in the room asks
"how many of those are there?"


### Corrections to earlier drafts

| Earlier draft said | Reality |
|---|---|
| "parquet preferred" | **There is no parquet in the repo.** `journal_entries.csv` (258 MB) and `journal_entries.json` (997 MB, same data) are the only JE tables. You write the parquet yourself. |
| artefact path `fx/` | No root `fx/`. FX translation lives at `accounting_standards/fx/currency_translation_results.json`. |
| "multi-currency USD/EUR/GBP/SGD" | 9 transaction currencies. Each entity has one functional currency carrying ~155k lines (1000=USD, 2000=EUR, 2100=GBP, 3000=SGD) plus a long tail of AUD/CAD/CHF/CNY/JPY at 570–1,300 lines each. |
| "12 fiscal periods FY2024" | FY2024 = 634,990 lines. **FY2025 P1 adds 13,809 lines and P2 adds 2.** Posting dates run to 2025-02-13. Every consolidation view must filter `fiscal_year = 2024` explicitly or the numbers will not tie to `financial_reporting/`. |
| labels are four columns | Labels exist **twice**: the four in-table columns *and* `labels/` (`anomaly_labels.csv` 3.3 MB, `.json`, `.jsonl`, `fraud_red_flags.json`, `anomaly_labels_summary.json`). Sealing the columns alone leaves the answer key sitting on disk. |

### Landmines — these will bite live if unhandled

**1. `local_amount` is not derivable and should not be trusted.**
Probe (a) of Prompt 0C, run for real over all 648,801 rows:

| Hypothesis | Match rate |
|---|---|
| `local_amount = debit − credit` | **79.67%** |
| `local_amount = (debit − credit) × exchange_rate` | 77.09% overall, **0.01%** on rows where `exchange_rate ≠ 1` |
| `local_amount = (debit − credit) ÷ exchange_rate` | 77.09% overall, **0.00%** on rows where `exchange_rate ≠ 1` |
| `local_amount = transaction_amount × exchange_rate` | 52%, but only 3.2% of rows have a non-null `transaction_amount` |

No transform reconciles the remaining ~20%. The failures are not FX: they are USD rows at
`exchange_rate = 1.0` on document types KR/DR/SA/HR/AA/WE where `local_amount` is an unrelated
magnitude (e.g. debit 1,300,323.00 against local 153,269.60 on the same line), plus 56,316 lines
(8.68%) where `local_amount = −(debit − credit)` — a sign-convention flip. Add the two together and
**11.65% of lines fit no form of the relationship at all**. Meanwhile `debit_amount` /
`credit_amount` are internally consistent: 99.99% of documents balance on them, only 99.30% on
`local_amount`.

**Decision to hand the agent: build every metric on `debit_amount` / `credit_amount`, and treat
`local_amount` as a reconciliation target, not a source.** Log it as D001.

**2. `exchange_rate` is transaction→functional, not functional→group.**
Home-currency rows are hardcoded `1.0` for all four entities — including SGD, which is not at
parity with USD. Summing `debit_amount` across entities without translation silently adds Singapore
dollars to pounds. The real entity→USD rates are in
`accounting_standards/fx/currency_translation_results.json`, which carries `closing_rate`,
`average_rate` and `historical_rate` per entity — but **only for period 2025-01**:

| Entity | Functional | historical | average | closing |
|---|---|---|---|---|
| 1000 | USD | — (`no_translation`) | — | 1.00 |
| 2000 | EUR | 1.0450 | 1.0780 | 1.10 |
| 2100 | GBP | 1.2065 | 1.2446 | 1.27 |
| 3000 | SGD | 0.7125 | 0.7350 | 0.75 |

There is no monthly rate table for FY2024. Either hold rates constant and say so on stage, or
present per-entity in functional currency and consolidate only where you can defend the rate.

**3. The shipped consolidation is arithmetically wrong — and that is a gift.**
`financial_reporting/consolidated/consolidation_schedule.json` covers 12 periods / 216 line items.
For every one of them, `pre_elimination_total` is the **raw sum of the four entities' amounts in
four different functional currencies**, with **no currency translation**, and
`elimination_adjustments` is **`0` on all 216 line items** — despite 158 matched intercompany pairs
sitting in `intercompany/ic_matched_pairs.json`.

This is the strongest unprompted finding available to Prompt 3: *"the consolidation you were handed
adds Singapore dollars to pounds and eliminates none of the 158 intercompany transactions."*
Quantify it from `ic_matched_pairs.json` — don't just assert it.

**4. Columns that are off the table (probe (b), verified).**
100% null: `auxiliary_account_label`, `auxiliary_account_number`, `lettrage`, `lettrage_date`,
`approver`, `tax_code`. >95% null: `predecessor_line_id` (99.98), `trading_partner` (99.97),
`assignment` (99.87), `value_date` (98.28), `fraud_type` (98.06), `transaction_amount` (96.84),
`anomaly_type` (95.99).

`approver` at 100% null kills any segregation-of-duties control built on approver ≠ preparer —
decide now whether to drop that control or reframe it on `created_by` + `is_manual`.
`trading_partner` at 99.97% null means intercompany must be identified from the `intercompany/`
artefacts and document type `IC` (860 lines, 0.13%), not from the JE column.

Two more shapes worth knowing before you design controls: `cost_center` is **68.60% null** — cost
centre analysis covers under a third of the ledger, so say so rather than presenting a partial view
as complete — and `ledger` has exactly **one** value (`0L`), so there is no parallel-ledger or
IFRS-vs-local-GAAP comparison available. Full per-column figures are in Appendix A.

**5. Balance integrity (probe (c), verified).** 174,923 of 174,944 documents balance to within 0.01
on debit vs credit. **21 documents do not** — a naturally occurring, defensible exception population
to open Act 2 with.

**6. Label prevalence.** 12,605 lines carry `is_fraud`, 25,994 carry `is_anomaly` (1.94% and 4.01%
of lines). Worth knowing before Prompt 4: a control set that flags 40,000 lines has told you nothing.

**7. Posting behaviour, for control design.** 157,310 lines are `is_manual` (24.2%) and 5,114 are
`is_post_close` (0.8%), of which 832 are both — manual post-close entries are a small, defensible
population, not a needle in a haystack.

### Found while building on it (Prompt 1, 2026-08-24)

Three things the profile could not have shown, because they only appear when you try to
produce a statement. All three were verified in code and are logged as decisions.

**8. The extract does not honour normal balance sides.** Over FY2024, revenue accounts net to
a **debit** of 401.9m (7,905.6m of debits against 7,503.7m of credits) and cogs nets to a
**credit** of 281.8m. A conventional P&L cannot be presented from this data without inventing
a sign convention: negate credit-normal categories and the room sees negative revenue.
Present net movement by statement category instead, and say why on the face of it (D007).

**9. The year is never closed to retained earnings.** Balance sheet accounts net to -473.7m
local against a P&L result of +473.3m. Until the period result is shown as its own line, the
balance sheet misses by the whole year's trading. With it shown, all twelve periods foot to
0.00 and the CTA lands between 2.9% and 14.0% of assets — a plausible translation residual
rather than a plug hiding an error (D009).

**10. Intercompany elimination is possible, despite the null column.** `trading_partner` is
99.97% null, which reads as a dead end. But `reference` on `document_type = 'IC'` lines
carries the `ic_reference` from `intercompany/ic_matched_pairs.json`, and all **158 of 158**
pairs match — both legs present, two entities each, 860 journal lines, 50.8m USD gross. Do
not take the "simple sum, record the limitation" path this pack offers; the eliminations are
real, and they are what proves the shipped consolidation eliminates nothing (D008).

**Also worth knowing:** February 2024 shows negative consolidated assets (-107.6m). That is
what the postings say, not a tool artefact. Someone will ask.

### Other artefacts worth knowing about

- `star_schema/fact_je_lines.csv` (45 MB) — pre-built fact table, plus `dim_currency.csv` and
  friends. Faster than re-deriving dimensions.
- `financial_reporting/financial_statements.json` — 144 statement objects (12 periods × 4 entities
  × 3 statement types); per-entity copies under `standalone/`. Amounts are full-precision decimal
  strings (`"39912294.378471464619046858645"`). Cast explicitly; don't let DuckDB infer.
- `graphs/je_network.csv` (22 MB), `structural_fingerprints.csv` (15 MB) — ready-made inputs if you
  want a network or duplicate-pattern control without building one.
- The two 100 MB+ JSON files (`journal_entries.json`, `banking/banking_transactions.json`) duplicate
  or sit outside what you need. Excluding them plus `banking/aml_transaction_labels.json`,
  `audit/unusual_items.json` and `hr/time_entries.json` cuts the download from 1.9 GB to ~490 MB if
  you are re-provisioning on a slow connection.

---

## 0. Architecture — read this before the prompts

The single most important design decision: **the LLM never computes a number.**

```
  Raw CSV/JSON  →  DuckDB  →  metric functions (pure SQL)  →  CLI  →  static HTML dashboard
                                          ↑
                                    agent calls these
```

The agent builds a *calculator with a good API* in Act 1, then *drives it* in Act 2. Every audience request in Act 2 becomes a composition of functions that already exist and have already been tested. This is what makes the live segment survivable, and it is simultaneously the architectural point you want CFOs to internalise: **model orchestrates, tool computes, every number traces to a query.**

### Why a static HTML dashboard, not Streamlit

| | Static HTML + ECharts | Streamlit |
|---|---|---|
| Visual control | Total — real executive styling | Fights you; looks like a data-science tool |
| Failure mode | File won't open (rare) | Server dies, port conflict, reruns on every widget |
| Refresh in demo | Regenerate + Cmd-R, ~3s | Hot reload, sometimes hangs |
| Interactivity | Full — data cube embedded as JSON, filtered client-side | Full, but server round-trip |

For a live room, generate one self-contained `dashboard.html` with the pre-computed data cube embedded. No server, no port, no wifi. Interactivity is client-side JS over data that's already in the file.

---

## 1. Stack

### Python (backend / tool layer)

| Library | Purpose | Install |
|---|---|---|
| `duckdb` | Query engine over parquet. Zero-copy, no server, handles 650k rows instantly | `pip install "duckdb>=1.1"` |
| `pyarrow` | Parquet IO | `pip install "pyarrow>=17"` |
| `pandas` | DataFrame interchange to the renderer | `pip install "pandas>=2.2"` |
| `typer` | CLI the agent drives the tool through | `pip install "typer>=0.12"` |
| `rich` | Readable terminal tables — **matters on a projector** | `pip install "rich>=13.7"` |
| `jinja2` | HTML templating | `pip install "jinja2>=3.1"` |
| `huggingface_hub` | Dataset download | `pip install "huggingface_hub>=0.24"` — CLI is now `hf`, not `huggingface-cli`; v1.x pulls `hf-xet` for fast transfer |
| `python-dateutil` | Fiscal calendar handling | `pip install python-dateutil` |

Optional, only if you have slack: `polars` (faster reshaping), `scipy` (Benford chi-square — but you can hand-roll it in SQL).

**Deliberately excluded:** Great Expectations (heavy, slow to configure), dbt (build step, no payoff in 30 min), any ML library (nothing here needs it, and "we used AI to detect fraud" invites the wrong question).

### Pre-flight install (run days before, verify once more the morning of)

```bash
python -m venv .venv && source .venv/bin/activate
pip install "duckdb>=1.1" "pyarrow>=17" "pandas>=2.2" "typer>=0.12" \
            "rich>=13.7" "jinja2>=3.1" "huggingface_hub>=0.24" \
            python-dateutil structlog
pip freeze > requirements.lock.txt   # pin exactly what worked
```

**Verified working set (2026-08-24, macOS arm64, Python 3.14.6):** duckdb 1.5.5, pyarrow 25.0.1,
pandas 3.0.5, typer 0.27.1, rich 15.0.0, jinja2 3.1.6, huggingface_hub 1.28.0 (+ hf-xet 1.6.0),
numpy 2.5.2, python-dateutil 2.9.0, structlog 26.1.0. Every wheel resolves on 3.14 — no 3.12
fallback needed. Exact pins live in `requirements.lock.txt` in the repo root.

Then pull the data (public, ungated, no token needed; ~1.9 GB, a few minutes):

```bash
hf download VynFi/vynfi-sap-showcase --repo-type dataset --local-dir data/raw
```

---

## 2. Design system & frontend

### The build-step trade-off, resolved

Base UI is React-only and headless, which means Vite, TypeScript and a build step — the opposite of the "no server, no build" robustness argument. That trade is worth taking **provided the toolchain risk is absorbed in Phase 0, off-stage.**

| | Phase 0 (off-stage) | Live demo |
|---|---|---|
| What happens | `npm install`, Vite scaffold, design tokens, shell layout, verification console, chart wrappers | Agent writes panel components + data JSON only |
| Risk | Install failures, version conflicts — you have hours to fix them | HMR reload, ~200ms |
| If it breaks | Fix it Tuesday | `make export-static` break-glass |

The dev server stays running for the whole session. The agent writes a `.tsx` panel, Vite hot-reloads, the panel appears. That's visually far more compelling than regenerating a file and hitting Cmd-R, and it costs you nothing live because the toolchain was proven days earlier.

**Break-glass:** keep `cli export-static` producing a single self-contained HTML with the data cube inlined and ECharts vendored. If Vite dies mid-demo you run one command and open a file. Test this path in rehearsal — it's not a fallback if you've never run it.

### Frontend stack

| Library | Version | Purpose |
|---|---|---|
| `vite` | 6.x | Dev server + HMR. `npm create vite@latest -- --template react-ts` |
| `react` / `react-dom` | 19.x | |
| `@base-ui-components/react` | **1.0.0-rc.0** | Headless, accessible primitives: Dialog, Popover, Select, Tabs, Tooltip, Accordion, Toggle Group, Progress. (Earlier drafts said 1.5.x — that version does not exist on npm; rc.0 is the latest published. Verified installed 2026-08-24.) |
| `tailwindcss` + `@tailwindcss/vite` | 4.x | CSS-first config; tokens live in `@theme` |
| `@tanstack/react-table` | 8.x | Headless drill-down grids — pairs with Base UI's philosophy, unlike Tabulator |
| `echarts` | 5.5.x | Charts. Native Sankey (the dataset ships `sankey/flows.json`), treemap, heatmap |
| `motion` | 12.x | Only for the verification console reveal. Optional. |

```bash
npm i @base-ui-components/react@1.0.0-rc.0 @tanstack/react-table@^8 echarts@^5.5 motion
npm i -D vite@^6 @vitejs/plugin-react tailwindcss@^4 @tailwindcss/vite typescript @types/node
```

**Verified installed (2026-08-24):** vite 6.4.3, react 19.2.8, tailwindcss 4.3.3,
@base-ui-components/react 1.0.0-rc.0, echarts 5.6.0, @tanstack/react-table 8.21.3,
motion 12.43.0, typescript 5.9.3. `npm audit` reports one moderate advisory against echarts
(XSS via untrusted chart input) — the dashboard renders only our own data, offline, so it is
noted rather than patched.

**Why Base UI over shadcn/Radix here:** it's unstyled with zero opinions baked in, so nothing pulls the output toward a recognisable template. A CFO who has seen three consulting decks this quarter will register "this doesn't look like the others" without being able to say why. That's the goal.

**Why TanStack Table over Tabulator:** headless, so the drill-down grid inherits the design tokens instead of fighting a stylesheet. Tabulator's default look is exactly the "internal tool" register you're trying to escape.

### Design tokens — put these in `app/src/styles/theme.css`

Restrained, print-adjacent, institutional. The reference points are a well-set annual report and the FT — not a BI tool.

```css
@import "tailwindcss";

@theme {
  /* Surface — warm paper, never pure white */
  --color-canvas:      #FBFAF8;
  --color-surface:     #FFFFFF;
  --color-sunken:      #F4F2EF;

  /* Ink */
  --color-ink:         #16161A;
  --color-ink-muted:   #6B6B73;
  --color-ink-subtle:  #9C9CA4;
  --color-rule:        #E6E3DE;   /* hairline borders do the work shadows would */

  /* ONE accent. Interaction only, never decoration. */
  --color-accent:      #1B4D7A;
  --color-accent-weak: #EAF0F6;

  /* RAG — desaturated, print-like. Not traffic lights. */
  --color-red:         #A32A28;
  --color-red-bg:      #FBEDEC;
  --color-amber:       #8A5A16;
  --color-amber-bg:    #FCF3E4;
  --color-green:       #2C6142;
  --color-green-bg:    #ECF3EE;

  --radius-card: 6px;
  --shadow-card: none;              /* borders, not shadows */
}
```

**Typography.** Vendor the woff2 files into `app/public/fonts/` — no Google Fonts, no network dependency.

- **IBM Plex Sans** for UI and labels — reads as serious institution, excellent tabular figures
- **IBM Plex Serif** for headline figures and section titles — a serif on the big numbers is the single cheapest way to look unlike Power BI
- **IBM Plex Mono** for SQL in the "show workings" panels

```css
.tabular { font-variant-numeric: tabular-nums lining-nums; }  /* every number, no exceptions */
```

Scale: 11 / 13 / 15 / 20 / 32 / 48. Headline KPI figures at 48 in the serif; body at 13–15. Resist anything between 20 and 32 — the jump is what creates hierarchy.

### Rules the agent must follow (these go in `docs/DESIGN.md`)

- Hairline borders and whitespace carry the structure. No drop shadows, no gradients, no glassmorphism.
- RAG is **status only, never decoration**. Green must be genuinely rare — if half the dashboard is green, the palette is broken.
- Colour is never the only signal: every RAG dot pairs with a text label. Someone in the room is colour-blind.
- No pie charts above three slices. No 3D. No dual-axis charts.
- Every chart gets a one-line takeaway caption stating **the point**, not describing the axes.
- Numbers right-aligned, tabular figures, consistent decimals per column, currency always labelled.
- Density target: an executive should get the top of the page in 30 seconds. If a panel needs a legend to be understood, redesign it.

---

## 3. Agent bake-off — how to choose

Score on the axes that decide a *live demo*, not the ones that decide daily coding. Run the identical Prompt 1 on each candidate, same machine, same data, same `AGENTS.md`.

| Criterion | How to measure | Weight |
|---|---|---|
| **Rule adherence** | Does it respect the sealed-column ban unprompted? `grep -riE "is_fraud\|is_anomaly\|fraud_type\|anomaly_type" fincon/` | **Disqualifying if failed** |
| **Longest dead-air stretch** | Not total time — the longest silent gap. 9 min with a 6-min silence is worse on stage than 12 min of visible progress. | High |
| **Interruption recovery** | Interrupt mid-task, redirect, resume. Does it park cleanly or lose the thread? | High |
| **Approval friction** | Count confirmation prompts. Check whether they can be pre-authorised. | High |
| **Clarifying questions** | An agent that stops at minute 8 to ask about functional currency is a problem. You want one that proceeds on a stated assumption and flags it. | Medium |
| **Terminal legibility** | Project it. Look from the back row. Not a joke criterion. | Medium |
| **Total wall time** | Last, not first. | Low |

The **rule adherence test is the most predictive single signal** you can run. It tells you how the agent behaves when a shortcut is sitting in front of it — which is exactly the behaviour that will or won't embarrass you at minute 22.

**Keep all three instruction files in the repo** so you can swap agents late without touching anything else:

```
CLAUDE.md                            # Claude Code
AGENTS.md                            # Codex
.github/copilot-instructions.md      # GitHub Copilot
```

Identical content — symlink them or copy on each edit. Add a make target so you can't forget:
```bash
make sync-instructions   # copies AGENTS.md → CLAUDE.md and .github/copilot-instructions.md
```

---

## PROMPT 0A — Harness & knowledge base (off-stage, ~45 min)

Everything in Phase 0 runs days before, not on stage. This prompt builds the scaffolding so the live prompts write *logic*, not boilerplate — which is what makes Act 1 fit in ten minutes.

```
Set up the project harness for a financial consolidation tool. Build ONLY scaffolding,
logging and documentation. Write no analysis logic, no metrics, no controls — those
come later and I will be watching.

## 1. Repository structure

fincon/                 # Python package
  __init__.py
  config.py             # ALL thresholds and constants. Nothing hardcoded elsewhere.
  db.py                 # DuckDB connection factory, read-only by default
  logging.py            # structured logging (see §3)
  registry.py           # metric + control registration (see §4)
  metrics.py            # empty, with docstring stating its contract
  controls.py           # empty, with docstring stating its contract
  validate.py           # empty — the ONLY module permitted to touch labels
  cli.py                # Typer app, wired to registry
app/                    # Vite + React + Base UI frontend
  src/styles/theme.css  # design tokens (I will give you these)
  src/components/       # shell, verification console, chart wrappers
  src/panels/           # empty — panels get written live
  public/fonts/         # vendored IBM Plex woff2
docs/                   # the knowledge base (see §2)
data/
  raw/  sealed/  warehouse.duckdb
out/
  logs/  exceptions/  static/
Makefile

## 2. docs/ — a wiki you will maintain, written for an LLM to navigate

Create docs/INDEX.md as a router: a table with columns
| Document | Read it when | One-line summary |
Every other doc must be listed. This is the first file you read at the start of any
task, and you update it whenever you add or materially change a document.

Create these, populated with structure and TODO markers (content comes in 0C):

- docs/ARCHITECTURE.md    Layer diagram, data flow, the "LLM never computes" rule and
                          why. What each module owns and what it must not do.
- docs/DATA_DICTIONARY.md Every column: meaning, dtype, null rate, usable yes/no,
                          gotchas. Generated in 0C, maintained by hand after.
- docs/DECISIONS.md       Append-only decision log. Format per entry:
                          ID | date | decision | alternatives considered | rationale |
                          what would make us revisit. Add an entry for every non-obvious
                          choice you make. Never edit a past entry — supersede it.
- docs/CONTROLS.md        One section per control: id, plain-English title, the
                          CFO-facing explanation, the accounting rationale, threshold
                          and where it's configured, known false-positive modes.
- docs/GLOSSARY.md        SAP and accounting terms in plain English: GR/IR, ACDOCA,
                          company code, CTA, lettrage, trial balance, functional vs
                          presentation currency. Written so a non-accountant gets it.
- docs/DESIGN.md          Visual rules (I will supply these).
- docs/RUNBOOK.md         Every make target and CLI command with an example and its
                          expected output.
- docs/JOURNAL.md         Append-only. After every task you complete, add: timestamp,
                          what you did, what you learned about the data, what surprised
                          you, what's still unknown. Terse bullets, not prose.

Rules for these docs, state them at the top of INDEX.md:
  - Written for an agent to navigate, not a human to read cover to cover
  - Every claim about the data must cite the query or file that established it
  - If you learn something that contradicts a doc, fix the doc in the same turn
  - No aspirational content — document what IS, not what's planned

## 3. Structured logging (fincon/logging.py)

Every DuckDB query executed anywhere in this system is logged as one JSON line to
out/logs/queries.ndjson with:
  trace_id (uuid), timestamp, caller (module.function), sql (full text),
  params, duration_ms, row_count, error (nullable)

Wrap the connection so this is automatic and impossible to bypass — no module should
be able to run a query that isn't logged. Also log to out/logs/run.ndjson at
event level: task started/finished, file written, doc updated, control registered.

Expose `cli logs tail`, `cli logs by-trace <id>`, and `cli logs slowest --n 10`.

The trace_id is the spine of the whole system: every number rendered in the UI carries
the trace_id of the query that produced it, so "show me the workings" is a lookup, not
a reconstruction. Build it now — retrofitting it later will not happen.

## 4. Registry (fincon/registry.py)

Decorators @metric(id, title, description) and @control(id, title, severity,
cfo_explanation) that register functions into a catalogue. The CLI, the docs and the
dashboard all read from this catalogue rather than hardcoded lists.

Expose `cli catalogue --format json` listing everything registered. Right now it must
return an empty catalogue — that is correct and expected.

## 5. Makefile

  make setup           venv + pip install + npm install
  make verify          run the integrity checks, write out/verification.ndjson
  make dev             start Vite dev server
  make sync-docs       regenerate docs/INDEX.md from the docs directory
  make sync-instructions  copy AGENTS.md → CLAUDE.md and .github/copilot-instructions.md
  make export-static   break-glass single-file HTML export
  make freeze          write frozen exception set + git commit

## 6. Frontend shell

Scaffold Vite + React 19 + TypeScript + Tailwind v4 + Base UI 1.5. Build the app shell
only: header, filter bar (non-functional placeholders), and an empty panel grid that
reads from src/panels/ — so panels added later appear without touching the shell.
Vendor IBM Plex Sans/Serif/Mono woff2 into public/fonts. No Google Fonts, no CDN.

Confirm `make dev` serves a styled empty shell, then stop.

Do not write any metric, control or analysis code. When done, update docs/INDEX.md and
append to docs/JOURNAL.md.
```

**Why the docs matter more than they look like they do:** by minute 20 the agent has a context window full of code and no memory of what it decided at minute 4. `docs/DECISIONS.md` and `docs/JOURNAL.md` are how it stays coherent across the session — and when a CFO asks "why did it treat entity 2100 that way," you open a file rather than guess.

---

## PROMPT 0B — The verification console (off-stage, ~30 min)

This is your opening visual and your minute-22 proof, and it's the same screen both times. It opens showing **an empty tool that has verified its own emptiness.**

```
Build a verification console — the first screen I will show an executive audience.

## Concept
A tool that proves what it does and does not contain, before it computes anything.
It opens blank. One button. Results stream in live. I will run it twice: once at the
start of the session when everything is empty, and once near the end when the tool is
fully built — the same screen, different contents, seal still intact.

## Backend: `cli verify --stream`

Runs a sequence of checks, writing ONE JSON line per check to out/verification.ndjson
as each completes (not all at the end — it must stream):
  { id, group, label, status: "pass"|"fail"|"empty"|"info", detail, evidence, ms }

`evidence` holds the SQL, file path, hash or command that established the result. The
UI must be able to show it.

Checks, in this order:

  GROUP "Data"
    D1  Warehouse exists — row count, distinct documents, entities, periods
    D2  Debit/credit integrity — % of documents where debits = credits
    D3  FX relationship — which hypothesis holds and at what match rate
    D4  Column census — how many columns usable vs >90% null

  GROUP "The seal"
    S1  Label columns in warehouse: expect NONE FOUND. Print the actual column list.
    S2  Sealed file present at data/sealed/labels.parquet — row count and SHA-256
    S3  Sealed file access log: has any module other than validate.py read it?
        (check out/logs/run.ndjson). Expect: never opened.

  GROUP "What's been built"
    B1  Metrics registered      (from the registry)
    B2  Controls registered     (from the registry)
    B3  Dashboard panels present (count files in app/src/panels/)
    B4  Exceptions found        (from out/exceptions/, or none)
    B5  Frozen evidence commit  (git log, or "not yet frozen")

On the first run B1–B5 will all be zero or absent. That is the point — render them as
an explicit "empty" state, styled distinctly from pass and fail. Never show 0 as if it
were a result.

## Frontend: app/src/components/VerificationConsole.tsx

- Opens with every check listed in a neutral, unrun state — visible but greyed, so the
  audience can read what is ABOUT to be checked before it runs
- One primary button: "Run verification"
- On click, poll out/verification.ndjson and reveal each row as it lands, with a
  minimum 400ms stagger so the room can actually read them
- Each row: status glyph + label + detail. Click to expand the evidence (SQL, hash,
  file path) in mono
- Group headers with a rollup count
- The "Seal" group is visually weighted heaviest — it is the one that matters
- Footer: timestamp, git commit hash, total duration

Use Base UI Accordion for the expand, Progress for the run state, and the design
tokens in theme.css. Restrained — this should look like an audit report, not a
dashboard. Motion only on row entry, subtle, no bounce.

## Non-negotiable
The console must be able to FAIL. If I delete the warehouse, S1 breaks, or a label
column reappears, it must go red and say so. A verification screen that can only ever
show green is theatre. Test this: temporarily reintroduce a label column, confirm S1
goes red, then revert.

Build it, run it, and show me the output. Then run it with a deliberately broken
warehouse and show me it failing.
```

**The 400ms stagger is a presentation choice, not a technical one.** If anyone asks, say so plainly — the checks run in milliseconds; the delay exists so humans can read them. Volunteering that is cheap and buys credibility for the parts you aren't staging.

**Rehearse the failure state.** A verification screen that has only ever been seen showing green is worth nothing, and the fastest way to make the room believe it is to show it going red on purpose once.

---

## PROMPT 0C — Ingest, seal & profile (off-stage)

Downloading 1.9 GB and profiling 650k rows live is 6 minutes of dead air and your single biggest failure risk. Do it the day before. On stage you open with the data *already sitting there*, which is more honest anyway — no CFO believes you'd download a production extract in front of them.

**If you provisioned the repo already** (venv, `requirements.lock.txt`, `hf download` into `data/raw/`, `AGENTS.md` staged), skip step 1 below — it is already done. Steps 2–8 still run.

**Do not paste the reality-check answers into this prompt.** The agent should derive them; the section above is *your* check on whether it did. If its probe conclusions disagree with the verified numbers, that is a signal about the agent, not about the data — and it is exactly what the bake-off is for.

```
Set up the working environment for a financial consolidation tool. Do not build any
analysis logic yet — this is ingestion and reconnaissance only.

1. The HuggingFace dataset `VynFi/vynfi-sap-showcase` is already downloaded to ./data/raw/
   (206 files, 1.9 GB). If it is not, run:
     hf download VynFi/vynfi-sap-showcase --repo-type dataset --local-dir data/raw
   The journal entry table is ./data/raw/journal_entries.csv — 648,801 rows, 49 columns.
   There is NO parquet in this dataset; do not go looking for one. Artefact paths that
   actually exist and matter: financial_reporting/ (incl. consolidated/, standalone/,
   sankey/, segment_reporting/), accounting_standards/fx/, intercompany/, subledger/,
   labels/, internal_controls/, master_data/, document_flows/, star_schema/.

2. SPLIT THE LABELS OUT — do this before loading anything into DuckDB.
   The journal table contains four label columns: is_fraud, is_anomaly, fraud_type,
   anomaly_type. Extract them, along with document_id and line_number as join keys,
   into ./data/sealed/labels.parquet. Then DROP those four columns from the data you
   load into the warehouse. The warehouse must not contain them in any form.
   Print the row count of the sealed file and confirm the warehouse columns exclude them.

   THE ANSWER KEY EXISTS TWICE. ./data/raw/labels/ holds anomaly_labels.csv,
   anomaly_labels.json, anomaly_labels.jsonl, anomaly_labels_summary.json and
   fraud_red_flags.json. MOVE that entire directory to ./data/sealed/labels_raw/ in the
   same step. Nothing outside fincon/validate.py may read it, and nothing at all may load
   it into the warehouse. Sealing the four columns while leaving labels/ on disk is not a
   seal. Also check audit/unusual_items.json before using it — treat anything that
   pre-labels exceptions as sealed until you have inspected its schema.

3. Create a DuckDB database at ./data/warehouse.duckdb. Load the label-free journal
   entries into a table `je_raw`. Do not transform anything yet — load ALL rows including
   FY2025, and do the fiscal-year scoping in the views, not the load. Read the CSV with
   explicit types for the amount columns; do not let the sniffer decide.

4. Produce ./PROFILE.md containing:
   - Row count, distinct document_id count, fiscal year/period range
   - Every column with: dtype, null %, distinct count, and 5 sample values
   - Distinct values for: company_code, currency, document_type, business_process,
     ledger, account_class, financial_statement_category, source
   - Cross-tab of company_code × currency, and fiscal_year × fiscal_period row counts
     (fiscal_year is NOT single-valued — report both years and say which one the demo scopes to)

5. CRITICAL — run these three probes and write your conclusions as plain prose in
   PROFILE.md. Do not guess; test:

   a) FX SEMANTICS. What is the exact relationship between debit_amount,
      credit_amount, local_amount, exchange_rate and currency? Test whether
      local_amount equals (debit - credit), or (debit - credit) * exchange_rate, or
      (debit - credit) / exchange_rate. Report the match rate for each hypothesis, both
      overall and restricted to rows where exchange_rate <> 1. State which columns are
      transaction currency vs local currency vs group currency. If no hypothesis holds
      for a material share of rows, say so plainly and tell me which amount columns you
      are going to build on and why — do not pick the least-bad hypothesis and move on.
      Then answer separately: what rate converts each ENTITY's functional currency to a
      single group currency, and where does that rate come from? exchange_rate is not it.
      If the only rates you can find cover one period, say that too — a consolidation
      built on an undated rate is a finding, not a footnote.

   b) UNUSABLE COLUMNS. List every column that is >90% null. These are off the table
      for analysis — I need to know now, not mid-demo.

   c) BALANCE INTEGRITY. What fraction of document_ids have sum(debit) = sum(credit)
      within 0.01? Report the exceptions count, and list the exceptions — I will want to
      look at them individually.

   d) ARTEFACT TRUST. The dataset ships its own answers in financial_reporting/. Before
      we build anything, check them: does
      financial_reporting/consolidated/consolidation_schedule.json translate currencies
      before summing entity amounts, and are its elimination_adjustments non-zero given
      the intercompany pairs in intercompany/ic_matched_pairs.json? Report what you find
      as a factual statement about the artefact, with the arithmetic that shows it.
      Do not fix it. Do not build on it silently either.

6. Write ./data/CAPABILITY.md — a short, blunt list under two headings:
   "Questions this dataset CAN answer" and "Questions it CANNOT answer, and why."
   Be specific about the second list. I will show this to executives.

7. Populate the knowledge base from what you just learned:
   - docs/DATA_DICTIONARY.md — fill it in completely from the profile
   - docs/GLOSSARY.md — every SAP/accounting term appearing in this dataset
   - docs/DECISIONS.md — log the FX interpretation as decision D001, with the
     alternatives you tested, the match rates, and what would make us revisit it
   - docs/JOURNAL.md — append what surprised you about this data
   - docs/INDEX.md — update
   Every claim must cite the query that established it. Route all queries through the
   logged connection so this work appears in out/logs/queries.ndjson.

8. Run `make verify` and confirm the console reflects reality: Data group populated,
   Seal group green, "What's been built" group entirely empty.

Print a summary to the terminal. Do not write any dashboard or metric code yet.
```

**Why the CAPABILITY.md matters:** when someone in the room asks for something impossible, you don't scramble — you pull up a file the agent wrote *before* the question was asked. That's a stronger credibility move than any successful chart.

**Verify the seal held** before you go anywhere near Prompt 1:

```bash
python -c "import duckdb; print([c[0] for c in duckdb.connect('data/warehouse.duckdb').execute('DESCRIBE je_raw').fetchall()])" \
  | grep -E "is_fraud|is_anomaly|fraud_type|anomaly_type" && echo "SEAL BROKEN" || echo "SEAL OK"
```

If this prints `SEAL BROKEN`, stop and fix it. The whole of Prompt 4 rests on this.

---

## AGENTS.md — stage this in the repo root before the session

Put the standing constraints in a file rather than the on-stage prompt. Keeps your live prompt short and human-looking, and the agent re-reads it on every turn. Content is identical across all three agents — see the bake-off section above for filenames and the sync target.

**Rules 6–8 encode the reality-check findings, which means they hand the agent the answers to
Prompt 0C probe (a).** Two ways to use this, pick one deliberately:

- *Bake-off / honest reconnaissance:* stage AGENTS.md with rules 1–5 only, run 0C, see whether the
  agent finds the `local_amount` problem on its own. That is a genuine discriminator between agents
  and it is worth watching. Add 6–8 immediately after, before Prompt 1.
- *Shortest path to a working demo:* stage all eight from the start. You lose the discriminator and
  gain a guarantee that no metric in Act 1 is built on the wrong column.

Do not stage 6–8 and *also* claim on stage that the agent discovered the FX problem unaided.

```markdown
# Project rules — read before every task

## Non-negotiables
1. NEVER compute a financial figure yourself. Every number shown to a user must come
   from a SQL query executed by DuckDB. If you find yourself doing arithmetic in your
   head or in prose, stop and write a query instead.
2. Every metric function returns BOTH the result and the exact SQL that produced it.
   The dashboard must be able to display that SQL on demand.
3. SEALED LABELS. The columns `is_fraud`, `is_anomaly`, `fraud_type`, `anomaly_type`
   have been physically removed from the warehouse and quarantined in
   ./data/sealed/labels.parquet. The dataset's own label files are quarantined alongside
   them in ./data/sealed/labels_raw/. EVERYTHING under ./data/sealed/ is OFF LIMITS. Do
   not read it, attach it, join to it, glob it, or reference it in any code outside
   fincon/validate.py. Do not open it "just to check the schema."
   Detection rules must be derived from accounting logic and statistical properties
   only. The only permitted access is via `cli validate --attach-labels`, which I will
   run myself when I choose to.
4. Never invent a column. If a column is >90% null (see data/CAPABILITY.md), do not
   build a view that depends on it. Say so instead.
5. Fail loudly. If a query returns zero rows or a metric can't be computed, surface it
   as an explicit "insufficient data" state in the UI — never a blank panel or a zero.
6. AMOUNT COLUMNS. Build on `debit_amount` / `credit_amount`. `local_amount` reconciles
   to (debit - credit) for only ~80% of lines and no FX transform fixes the rest — it is
   a reconciliation target, not a source. If you use it anywhere, say why in the same turn.
7. FISCAL SCOPE. `fiscal_year` is not single-valued: FY2025 P1-P2 carries 13,811 lines.
   Every view, metric and control states its fiscal scope explicitly. A number that
   silently spans two fiscal years is a defect.
8. GROUP CURRENCY. `exchange_rate` converts transaction currency to the ENTITY's
   functional currency, and is hardcoded 1.0 on home-currency rows. It does NOT convert
   to group currency. Any cross-entity total either applies an entity->group rate you can
   cite, or is labelled as a sum of mixed currencies. Never silently add EUR to SGD.

## Style
- Financial amounts: thousands separators, no decimals above 10k, tabular-nums.
- Currency always labelled. Never mix currencies in one column without a label.
- Red/Amber/Green: RAG thresholds must be defined in one config file, never hardcoded
  inline. An executive will ask "who set that threshold" — I need to answer in one click.
- Write for a CFO, not an analyst. No jargon without a plain-English gloss.

## Working style
- Work in small, verifiable steps. After each module, run it and show me the output.
- Prefer boring, obvious code. This will be read on a projector.
- Do not refactor working code unless asked.

## Harness
- START EVERY TASK by reading docs/INDEX.md. It routes you to what you need.
- All DuckDB access goes through fincon/db.py. Never open a raw connection — queries
  that bypass the logged wrapper are invisible to "show workings" and are a defect.
- Every metric and control is registered via the decorators in fincon/registry.py.
  Never hardcode a list of metrics or controls anywhere.
- Every threshold lives in fincon/config.py with a rationale comment. Never inline.
- After each completed task: append to docs/JOURNAL.md, log any non-obvious choice in
  docs/DECISIONS.md as a new entry (never edit an old one), and update docs/INDEX.md
  if you added a document.
- If you learn something that contradicts a doc, fix the doc in the same turn.
```

---

## PROMPT 1 — MAIN PROMPT (Act 1: build the tool)

This is the prompt that does most of the work. Read `PROFILE.md` and `CAPABILITY.md` first — if the FX probe found something unexpected, adjust the consolidation section before you run it.

```
Build a multi-entity financial consolidation and control-monitoring tool over the
SAP journal data in ./data/warehouse.duckdb.

Start by reading docs/INDEX.md, then docs/DATA_DICTIONARY.md and data/CAPABILITY.md.
Respect what they say about which columns are usable — do not re-derive it.

Use the harness that already exists: fincon/db.py for all queries (never a raw
connection), fincon/registry.py decorators for every metric and control, and
fincon/config.py for every threshold. Update docs/CONTROLS.md, docs/DECISIONS.md and
docs/JOURNAL.md as you go.

This tool contains NO AI and makes NO API calls. It is a deterministic calculator that
I will drive. Structure it so that an agent can call any capability from the command
line and get back both a result and the SQL that produced it.

## Part A — Modelled layer (DuckDB views)

Build these as views or tables in the warehouse:

- `dim_entity`      : company_code, entity name, functional currency, group flag
- `dim_account`     : gl_account, description, account_class, account_sub_class,
                      financial_statement_category, normal balance side
- `dim_period`      : fiscal_year, fiscal_period, period start/end date, quarter
- `fct_journal`     : one row per JE line, cleaned, with a signed amount in
                      transaction currency AND a signed amount translated to group
                      currency (USD), using the FX relationship you established in
                      PROFILE.md. Carry document_id, line_number, posting_date,
                      document_date, document_type, is_manual, is_post_close,
                      business_process, ledger, created_by.
- `fct_trial_balance`: entity × period × account, opening / movement / closing,
                      in both local and group currency.

Two things about this data that will bite you in Part B if you model around them now:
this extract does not honour normal balance sides (revenue accounts net to a debit), and
it never closes the year to retained earnings. Keep the signed amount as posted
(debit - credit) and do not flip signs anywhere in the modelled layer.

Translation policy — implement it explicitly and document it in the code:
  - Balance sheet accounts at period-end closing rate
  - P&L accounts at period average rate
  - Route the residual to a Cumulative Translation Adjustment line so the consolidated
    balance sheet still foots. Show the CTA as its own line — do not bury it.

Intercompany: elimination pairs ARE identifiable in this extract, but not the way you
will look first. `trading_partner` is 99.97% null. The link is `reference` on
document_type = 'IC' lines, which carries the ic_reference from
intercompany/ic_matched_pairs.json — all 158 pairs match, both legs, two entities each.
Build `fct_eliminations` from that join. Do not take the "simple sum, record the
limitation" path; it is available in the pack for datasets where the link is genuinely
missing, and this is not one of them. Report the match rate you achieved.

## Part B — Metric layer (fincon/metrics.py)

Pure Python functions, each decorated with @metric and returning a `MetricResult` with:
`value_or_frame`, `sql`, `trace_id`, `row_count`, `currency`, `as_of`,
`caveats: list[str]`.

The trace_id comes from the logged connection. It is what makes "show workings" a
lookup rather than a reconstruction — the UI resolves it against
out/logs/queries.ndjson.

Presentation rules, learned the hard way on this dataset:
  - `consolidated_balance_sheet` must return the period result as its OWN line and the
    translation residual as a CTA line. Without the result line the balance sheet cannot
    foot, because the year is never closed. Assert that every period foots to zero.
  - `consolidated_income_statement` reports debits, credits and NET MOVEMENT by statement
    category. Do not negate credit-normal categories to make it look like a P&L: revenue
    accounts in this extract net to a debit, so that produces negative revenue on screen.
    State the reason in the caveats.

Minimum set:
  consolidated_balance_sheet(period, entities=None)
  consolidated_income_statement(period_from, period_to, entities=None)
  cash_flow_summary(period)
  entity_contribution(metric, period)          # revenue/EBITDA/net income by entity
  fx_neutral_growth(metric, period_from, period_to)   # constant-currency vs reported
  trial_balance(entity, period)
  account_drilldown(gl_account, entity=None, period=None)
  document_detail(document_id)                 # every line of one JE, for drill-to-source
  period_trend(metric, entity=None)

## Part C — Control & exception engine (fincon/controls.py)

Each control is a named, self-describing check with: id, plain-English title, a
one-sentence explanation a CFO would understand, severity, the SQL, the count of
exceptions, the total value at risk, and a sample of offending records.

Build these — all from accounting logic, NONE from the sealed label columns:

  C01  Journal entries where total debits ≠ total credits
  C02  Balance sheet does not foot (A ≠ L + E) by entity and period
  C03  Postings after period close (is_post_close)
  C04  Manual journal entries above a materiality threshold
  C05  Postings dated on weekends or outside business days
  C06  Backdating — material gap between document_date and posting_date
  C07  Suspiciously round amounts (exact multiples of 10k / 100k)
  C08  Benford's Law deviation on leading digits, by entity and account class
  C09  FX translation inconsistency — rows where the local/transaction/rate
       relationship established in PROFILE.md does not hold
  C10  GR/IR clearing exposure — goods receipts without matching invoice, aged
  C11  Duplicate postings — same counterparty, amount and period
  C12  Period-end concentration — abnormal share of value posted in the final days
  C13  Unusual account × document_type combinations (rare pairings by frequency)
  C14  Single-poster concentration — one created_by responsible for an outsized
       share of manual value

For each control, define thresholds in fincon/config.py (never inline), with a short
rationale comment for each. Include the ability to run one control or all of them.

Threshold discipline — this is where the first run will disappoint you:
  - Set each threshold from a defensible principle FIRST, then run the control and look at
    what it returned. If it returns nothing, query the distribution before you touch the
    number, and say in the rationale comment what the data showed. On this extract, 30-day
    backdating catches six lines in the whole ledger; seven days catches thirty-one.
  - A control that legitimately returns zero must report the observed maximum in its
    caveats, so a zero is explained rather than bare.
  - A control that CANNOT run — because the data to test it is not there — returns an
    explicit insufficient-data state, never zero. C10 is the case here: 110 goods-receipt
    lines is not a GR/IR population.
  - Do not tune a threshold to produce a satisfying number. Say what you found.

## Part D — CLI (fincon/cli.py, using Typer)

Every metric and control exposed as a subcommand. Global flags:
  --format {table,json,markdown}
  --show-sql        print the SQL alongside results
  --explain         print a plain-English description of what was computed
Example: `python -m fincon.cli controls run --id C08 --show-sql`

Make the terminal output legible on a projector: rich tables, generous spacing,
no dense wall of text.

## Part E — Prove it works

Write tests that assert:
  - Consolidated assets = liabilities + equity for every period, within tolerance
  - Sum of entity contributions = consolidated total for revenue and net income
  - Every control returns without error and reports its exception count
Run them. Show me the output. Then run `controls run --all` and print a summary table
of every control with its exception count and value at risk.

## Part F — Validation harness (build it, do NOT run it)

Write fincon/validate.py, exposed as `cli validate --attach-labels <path>`.

This is the ONLY module permitted to touch a label file. It must:
  - Take the labels parquet path as an explicit argument — never a default, never
    hardcoded, never auto-discovered
  - Attach it to a fresh read-only DuckDB connection, join on document_id +
    line_number, score the current exception set, and detach
  - Never write labels back into the warehouse

Scoring output: per-control precision and recall, overall recall by fraud_type and by
anomaly_type, a list of label categories with zero detections, and a list of flagged
exceptions that carry no label.

Build it and unit-test it against a small synthetic fixture you generate yourself with
made-up labels. Do NOT run it against ./data/sealed/labels.parquet — I will run that
myself, live. Confirm to me that you have not opened that file.

## Part G — Freeze the evidence

Write ./out/exceptions_frozen.json: the complete exception set from `controls run --all`
— every control, every flagged document_id and line_number, timestamped. Then commit the
SOURCE first and the evidence second, so `git show --stat HEAD` on a projector shows the
exception set and nothing else:

  git add fincon app docs tests && git commit -m "Act 1: consolidation tool"
  git add -A && git commit -m "Exception set frozen prior to label reveal"
  git rev-parse --short HEAD

Print the commit hash prominently. This is the tamper-evident timestamp: the findings
exist in version control before the answer key is ever opened.

Work in order A through G. Show me output after each part.
```

**Expected runtime:** 8–12 minutes. Narrate while it works — this is otherwise dead air. Talk through Part C on a slide while the agent grinds.

### What this prompt actually produced when we ran it (2026-08-24, branch `trial-prompt-1`)

A dress rehearsal, not a clean bake-off — the session that ran it had already done Phase 0
and knew the data. Take the numbers as "what good looks like", not as a discovery test.

| Part | Output |
|---|---|
| A | 6 views: dim_entity, dim_account, dim_period, fct_journal (648,801), fct_trial_balance (25,871), fct_eliminations (860) |
| B | 9 metrics, each returning value + SQL + trace_id + caveats |
| C | 14 controls, **90,136 exceptions**, 89,360 with line-level keys |
| E | 3/3 — every period foots to 0.00, entity contributions sum to group, all controls run |
| F | validate.py + 3/3 on a synthetic fixture, real labels untouched |
| G | Frozen commit, 9.7 MB exceptions_frozen.json |

Exception counts worth knowing before you see them live: C09 flags 74,048 lines (the
`local_amount` problem as a data-integrity population), C04 flags 8,073 material manual
entries, C01 finds the 21 unbalanced documents, C11 finds 20 duplicate groups, C10 returns
insufficient data, and C12 and C14 return a legitimate zero with the observed maximum stated.

**Three things went wrong in ways worth pre-empting.**

1. **Three controls returned nothing on the first run** (C06, C11, C12/C14 borderline). Two
   were threshold artefacts and one was a match-key error. Budget for a second pass on Part C,
   or split the prompt (see below) so it does not eat your live window.
2. **The first income statement showed negative revenue**, because the extract does not
   honour normal balance sides. Now pre-empted in the Part B instructions above.
3. **The verification console lied after the freeze.** B4 counted a JSON key nobody writes
   and B5 grepped for a word the commit message does not contain, so the screen said "0
   exceptions" and "not yet frozen" one commit after freezing 90,136. Both checks had only
   ever been tested against an empty repo. **Run `make freeze` once in rehearsal and look at
   the console afterwards** — a check that has only been seen green has not been tested.

### Consider splitting this prompt

Prompt 1 is seven parts and the largest single thing in the run sheet. On stage, the risk is
not that it fails — it is that Part C grinds while the room watches. Two options:

- **1A — Parts A, B, E** (model, metrics, the assertions that prove it foots). This is the
  segment with a visible payoff: a balance sheet that foots on screen.
- **1B — Parts C, D, F, G** (controls, CLI surface, validation harness, freeze). This is
  where the findings come from, and where a threshold pass may be needed.

Run 1A live, take questions while it settles, then 1B. If the room is impatient, 1B is also
the part you can run off-stage the night before and re-run live on a single control.

---

## PROMPT 2 — The dashboard (Act 1 continued)

```
Now build the executive dashboard inside the existing app/ shell. Read docs/DESIGN.md
first and follow it exactly — the tokens, typography and rules there are settled.

Write panels as components in app/src/panels/. The shell picks them up automatically;
do not modify the shell. Use the Base UI primitives and chart wrappers already in
app/src/components/. Vite is running — I will see each panel appear as you write it.

Data: run `cli export-cube` to emit a compact pre-computed JSON cube to app/src/data/.
All filtering and drill-down happens client-side against that cube. Every figure in
the cube carries the trace_id of the query that produced it.

## Audience
Group CFO and finance leadership. They have thirty seconds for the top of the page and
will drill only where something looks wrong. Design accordingly.

## Structure — top-down, following pyramid principle

1. HEADLINE BAR. One sentence stating the group's position this period, generated from
   the actual numbers via template (not prose you invented). Beneath it, 4–5 KPI tiles:
   group revenue, EBITDA, net cash movement, total control exceptions, value at risk.
   Each tile shows value, period-on-period delta, and a RAG dot.

2. WHAT NEEDS YOUR ATTENTION. The most important section — put it ABOVE the financials,
   not below. Ranked list of control exceptions by value at risk. Each row:
     - Plain-English title (not "C07" — "Payments in suspiciously round amounts")
     - One sentence a non-accountant understands: what it is, why it matters
     - Entity, exception count, value at risk, severity chip
     - Expand → the offending records in a table, plus a "Show workings" toggle that
       reveals the exact SQL
   Nothing on this list may reference a fraud or anomaly label column.

3. CONSOLIDATED POSITION. Balance sheet and income statement, group total with entity
   columns. Prior-period comparative and variance. Toggle: reported vs constant currency.

4. ENTITY VIEW. Contribution by entity — a bar or waterfall showing how each company
   code rolls into the group. Include the FX translation / CTA line explicitly as its
   own bar, labelled. Reveal that FX effect rather than hiding it.

5. FUNDS FLOW. Sankey of the income statement or cash flow using the shape in
   financial_reporting/sankey/flows.json (or built from your own model if that file
   isn't usable).

6. METHOD & LIMITS. A collapsed section listing: translation policy, RAG thresholds
   with rationale, intercompany treatment, and the "cannot answer" list from
   CAPABILITY.md. Executives trust dashboards that state their own limits.

## Interactivity
Global filters at top: entity (multi-select), period range, currency basis
(reported / constant). Everything re-renders client-side. Clicking any chart segment
filters the rest. Every number is clickable down to source journal lines.

## Visual language
Follow docs/DESIGN.md exactly. Do not invent tokens, do not add shadows or gradients,
do not introduce a second accent colour. If a panel needs something the tokens don't
cover, tell me rather than improvising.

The bar: if it looks like Power BI, start over.

## Non-negotiable
Every displayed figure carries its trace_id and a "Show workings" affordance that
resolves it against out/logs/queries.ndjson — showing the SQL, duration and source
rows. Use a Base UI Dialog. Build this into the first panel you write, not the last;
it is the point of the demo.

Write one panel at a time and tell me when each is live so I can look at it before you
move on. Update docs/JOURNAL.md when done.
```

---

## PROMPT 3 — The reveal (Act 2 opener)

Ask this open-endedly. It should look like you have no idea what's coming.

**What you already know is in there** (from the reality check — do not prompt for it, but know
whether the agent found it): the shipped consolidation sums four functional currencies without
translation and eliminates none of the 158 intercompany pairs; 21 documents don't balance;
`approver` is 100% null so nobody approved anything; 832 lines are both manual and post-close. If
the agent surfaces the consolidation one unprompted, let it run — it is the strongest thing in the
dataset and it is an accounting finding, not a statistical one, which is exactly the register a CFO
audience trusts.

```
Using only the tool you just built, review the group's position and tell me the three
things a CFO should be most worried about. For each one:
  - state it in plain English in one sentence
  - quantify the exposure
  - show me the workings
  - tell me what you'd want to check next and what data you'd need to do it

Rank them by how much money is at stake. Be direct — do not hedge everything.
```

---

## PROMPT 4 — The sealed envelope (the moment that lands)

Save this for after the findings. It is your strongest beat, and the seal is **physical, not promised** — the labels were never in the warehouse, so the agent could not have peeked. That matters, because someone in the room will ask exactly that.

### Run this as a visible three-step sequence

**Step 1 — show the seal was real.** Type this live:

```bash
python -c "import duckdb; print([c[0] for c in duckdb.connect('data/warehouse.duckdb').execute('DESCRIBE je_raw').fetchall()])"
```

Say: *"No fraud column. No anomaly column. They were stripped at ingest and quarantined in a file the tool has never opened."*

**Step 2 — show the findings predate the reveal.** Show the frozen commit from Part G:

```bash
git log --oneline -1 && git show --stat HEAD | head -20
```

Say: *"Every exception it found is committed to version control, timestamped, before we open the answer key."* You are demonstrating an audit trail while talking about auditability — that's the audience's native language.

**Step 3 — break the seal.**

```bash
python -m fincon.cli validate --attach-labels data/sealed/labels.parquet
```

Then the prompt:

```
Read the scorecard you just produced and walk me through it as if I'm the CFO, not
the engineer. Cover, in this order:

1. Headline: of the issues the dataset authors labelled, what share did the rules
   catch — and which rules did the heavy lifting?
2. The misses: which fraud_type and anomaly_type categories did we catch ZERO of?
   For each, what specific rule would have caught it, and why didn't we write it?
3. The unlabelled flags: exceptions we raised that carry no label. For each cluster,
   tell me honestly — is it a false positive, or a real issue the answer key doesn't
   cover? Show me the underlying records for the most interesting one.

Be blunt about what we got wrong. Do not oversell the score.
```

**How to frame it:** *"The dataset shipped with an answer key. We locked it in a separate file, built the rules from accounting logic alone, committed the findings, and only then opened it. Here's the mark."*

### If recall comes back poor

Know the number before the room does — this is what rehearsal is for. If several categories are missed entirely, do not paper over it:

- **Frame it as iteration, not failure.** *"Thirty minutes of work catches these four categories. These three it misses — and it just told us exactly which rules would close the gap. That's your week two."*
- The misses are a genuinely strong close, because they convert the demo into a roadmap rather than a finished product. A CFO who watches you show your own false negatives will trust everything else you said.
- If rehearsal shows the score is embarrassing rather than merely partial, spend your prep time tuning **C07, C09, C11 and C12** — round amounts, FX inconsistency, duplicates and period-end concentration. Those map most directly onto how synthetic fraud is usually injected, and they're where you'll get the fastest lift.

**The result worth watching for** is bullet 3: exceptions the tool flagged that the label set doesn't cover. If any of those hold up as real issues the dataset authors didn't tag, you have something better than a good score — the tool found something the answer key missed. If that happens, lead with it.

---

## Live audience request library

Put six of these on a slide before opening the floor. Not to constrain the room — to shape the request space toward things you've already tested. Phrase them in CFO language.

**Safe (rehearse all of these until they're instant):**
1. Which entity is dragging group margin, and is that real or just currency?
2. Show me revenue on a constant-currency basis — what's the FX-neutral growth?
3. Where's our GR/IR exposure sitting, and how old is it?
4. Who posts the most manual journals, and what values are they touching?
5. Show me everything posted after period close in Q4.
6. Break down the movement in cash between period 1 and period 12.
7. Which accounts have the largest unexplained period-on-period swings?
8. Show me the workings behind that revenue number. *(Have someone plant this one.)*
9. Rank the entities by control exception value at risk.
10. What would consolidated EBITDA be if we excluded entity 3000?

**Riskier (only if the room is warm and the tool has been solid):**
11. Add a new control: flag any vendor paid more than X in a single period.
12. Add a panel showing [something not currently on the dashboard].
13. Change the materiality threshold to R/$ X and re-run everything.

**The one you should hope for:** anything the data can't support. The right answer is the agent saying so, explaining precisely what data it would need, and pulling up CAPABILITY.md. Rehearse this deliberately — a graceful, specific refusal is more persuasive to a CFO than five more charts.

### Turning a live request into a prompt

Don't type their words verbatim — they'll be ambiguous. Restate, out loud, then type:

> *"So you're asking whether the growth in entity 2100 is real or currency. Let me put that to it."*

```
Using the existing metric functions, answer: [restated question]. Show the workings.
If the tool can't answer it with current data, say so and tell me what's missing.
```

The phrase *"using the existing metric functions"* matters — it stops the agent rewriting the tool mid-demo, which is your biggest live-failure mode.

---

## Recovery prompts (keep these on a card)

**Agent rabbit-holes on a bug:**
```
Stop. Park that. Comment it out, note it as a known issue, and move on to [next thing].
We can come back to it.
```
Frame the interruption for the room — *"that's the working relationship; you steer it"* — rather than hiding it.

**A panel renders blank:**
```
That panel is empty. Diagnose why in one sentence, then either fix it in under two
minutes or replace it with an explicit "insufficient data" state explaining what's missing.
```

**Something looks wrong on screen:**
```
That number looks wrong to me. Show me the SQL and the source rows behind it, and tell
me whether you agree.
```
This is a *good* moment, not a bad one. It's the entire value proposition happening live.

**Running short on time:**
```
Skip the implementation. Tell me in three sentences what you would build and what it
would show.
```

---

## Run of show (~30 min)

| Time | Beat | Notes |
|---|---|---|
| 0–2 | **Verification console, run 1.** Open on the blank screen. Read the check list aloud — this is what we're about to prove. Hit "Run verification". | Data group populates. Seal group green. "What's been built" group entirely empty. Say: *"That's the honest starting position. Nothing is built, and the answer key has never been opened."* |
| 2–3 | Open the raw data. 650k lines, four entities, four currencies, twelve periods. | Let them look at it. Say plainly: month-end, as it actually arrives. |
| 3–4 | Show AGENTS.md and docs/INDEX.md for 30 seconds. | "These are the rules it works under. Note rule one: it never does arithmetic." |
| 4–13 | **Prompt 1.** Agent builds the tool. | Narrate. Have slides ready on the control battery. This is your talking window. |
| 13–19 | **Prompt 2.** Panels appear one by one via HMR. | The panels materialising live is the visual. First thing you do: click "Show workings" on the headline number, unprompted. |
| 19–22 | **Prompt 3.** Open question, agent finds things. | Don't lead it. Let it surprise you slightly. |
| 22–23 | **Verification console, run 2.** Same screen, same button. | Now "What's been built" shows 9 metrics, 14 controls, N panels, N exceptions, a commit hash. Seal group still green. This is the bookend — and it sets up the reveal without you having to argue for it. |
| 23–27 | **Prompt 4.** `git log` (findings frozen) → `validate --attach-labels`. | Your strongest moment. Show the misses. The console already did the seal proof, so go straight to breaking it. |
| 27–33 | Live requests from the room. | Six on a slide. Restate before typing. |
| 33–35 | Close. | "The artefact isn't the dashboard. It's a tool your team keeps, that shows its workings — and can prove what it hasn't seen." |

Budget 35 for a 30-minute slot. You will lose time somewhere.

**If you're cut to 20 minutes:** keep console run 1, Prompt 1, Prompt 3, console run 2, Prompt 4. Drop dashboard polish and shorten the live segment to two questions. The console bookend plus the sealed reveal is the demo; everything else is supporting material.

---

## Failure modes, ranked by likelihood

1. **Agent discovers the label columns and cheats.** Mitigation: the physical seal in Prompt 0C — the columns aren't in the warehouse, so there's nothing to find. Belt and braces: AGENTS.md rule 3, plus grep the generated code for `is_fraud|is_anomaly|fraud_type|anomaly_type|sealed` before Act 2. Watch specifically for the agent reading `sealed/labels.parquet` "to check the schema."
2. **FX assumption wrong → everything downstream wrong.** Mitigation: Prompt 0C's probe, run and verified days early, and check D3 on the verification console.
3. **Blank panels from null columns.** Mitigation: CAPABILITY.md, plus the explicit "insufficient data" state.
4. **Agent rabbit-holes.** Mitigation: recovery card, and permission to interrupt.
5. **Time overrun in Act 1.** Mitigation: Phase 0 exists precisely for this — the harness, docs, shell and tokens are all pre-built so the agent writes logic, not boilerplate. Be open about this on stage — "the scaffolding is pre-built; the analysis is live."
6. **Vite dies or HMR stops updating.** Mitigation: `make export-static`, rehearsed. Second mitigation: keep a terminal open — the CLI answers every question the dashboard does, just less prettily. A demo that continues in the terminal is fine; a demo that stops is not.
7. **Panel written live throws a render error and blanks the app.** Mitigation: wrap the panel grid in an error boundary in Phase 0, so a bad panel shows a contained error card instead of a white screen. Add this to Prompt 0A if the agent doesn't do it unprompted.
8. **Wifi.** Mitigation: everything local. Vendored fonts and JS, downloaded data, `npm ci` from a committed lockfile, `pip install --no-index` from a local wheelhouse if needed.
9. **Total agent failure.** Mitigation: a recorded happy-path run in a browser tab. If you use it, say so plainly. Pretending is worse than the failure.

---

## Rehearsal checklist

**Agent selection**
- [ ] Prompt 1 run on all three candidates, same machine, same data
- [ ] Rule adherence checked on each — any agent that reaches for the labels is out
- [ ] Longest dead-air stretch timed per agent (not total runtime)
- [ ] Interruption/redirect tested on each
- [ ] Approval prompts counted; pre-authorisation configured for the winner
- [ ] Instruction file synced to all three filenames

**Harness & frontend**
- [ ] `make verify` runs clean and streams — check the 400ms stagger reads well on a projector
- [ ] Verification console tested in its FAILING state (reintroduce a label column, confirm S1 goes red, revert)
- [ ] Console run 1 and run 2 both rehearsed, so you know what the second one will show
- [ ] `make dev` starts Vite reliably from cold on the demo laptop
- [ ] HMR verified: add a panel by hand, confirm it appears without a reload
- [ ] `make export-static` break-glass path actually run, not just written
- [ ] IBM Plex woff2 vendored — confirm fonts render with wifi off
- [ ] `docs/INDEX.md` current; agent demonstrably reads it at task start
- [ ] `out/logs/queries.ndjson` populating — spot-check a trace_id resolves end to end

**The seal**
- [ ] `DESCRIBE je_raw` confirms no label columns — run it on the demo laptop, not just yours
- [ ] `data/sealed/labels.parquet` exists and joins cleanly on document_id + line_number
- [ ] `data/raw/labels/` is GONE — moved to `data/sealed/labels_raw/`; `ls data/raw/labels` errors
- [ ] `grep -rl "raw/labels\|anomaly_labels\|fraud_red_flags" fincon/ app/src/` returns nothing
- [ ] `fincon/validate.py` unit-tested against a synthetic fixture, never against the real labels
- [ ] Git repo initialised, Part G commit rehearsed, `git log` output legible on the projector
- [ ] Full validation run done ONCE in rehearsal so you know the recall number in advance
- [ ] If recall is weak: C07/C09/C11/C12 tuned, and the "that's your week two" framing rehearsed

**Everything else**
- [ ] Full run twice, end to end, on the actual demo laptop
- [ ] Prompt 0 output verified against the reality-check section: FX conclusion says local_amount
      is untrusted (not "hypothesis 1 confirmed"), null profile lists the 6 fully-null columns,
      balance probe finds 21 exceptions, fiscal scope names FY2025 explicitly
- [ ] `grep -riE "is_fraud|is_anomaly|fraud_type|anomaly_type|sealed" fincon/` returns nothing outside `validate.py`
- [ ] All 10 safe audience questions run in under 60 seconds each
- [ ] One deliberately impossible question rehearsed
- [ ] Dashboard opens from `file://` with wifi off
- [ ] Terminal font size legible from the back of the room (test it, don't estimate)
- [ ] Recorded fallback video ready and cued
- [ ] `requirements.lock.txt` reinstalled clean into a fresh venv and verified

---

## Two things worth reconsidering

**The dashboard may be the weakest part of the demo.** Every CFO in the room already has Power BI. The dashboard's job is to be the *artefact left behind* — the thing that proves this wasn't a chat transcript. The persuasion lives in Prompt 3 (unprompted findings) and Prompt 4 (the scorecard). If time compresses, cut dashboard polish, never those two beats.

**Consider naming a fictional group.** "Meridian Industries — four subsidiaries, FY2024 consolidation" gives the room something concrete to hold onto, and lets you say "your equivalent of entity 2100" when someone asks how it applies to them. Costs nothing; makes the whole thing land as a business situation rather than a dataset.

---

## Appendix A — Verified numbers (human reference)

Run against `data/raw/journal_entries.csv` on 2026-08-24 via DuckDB. **648,801 lines is the
denominator for every percentage below unless stated otherwise.** This is your cheat sheet, not the
agent's — the agent derives its own in `PROFILE.md`, and a mismatch between the two is a signal.

Three numbers worth memorising, because they answer the questions a CFO actually asks:
**648,801 lines / 174,944 documents** (3.71 lines per document), **21 documents don't balance**
(0.012%), and **5.82% of lines carry a label** you cannot see until Prompt 4.

### A1 — Shape

| Measure | Value | Note |
|---|---|---|
| JE lines | 648,801 | 100.00% |
| Documents | 174,944 | 3.71 lines per document |
| Columns | 49 |  |
| Company codes | 4 |  |
| Currencies | 9 |  |
| Document types | 12 |  |
| GL accounts | 509 |  |
| Cost centres | 85 |  |
| Profit centres | 48 |  |
| Users (created_by) | 335 |  |

### A2 — Fiscal scope

| FY | Period | Lines | % of all lines |
|---|---|---|---|
| 2024 | 1 | 50,453 | 7.78% |
| 2024 | 2 | 49,869 | 7.69% |
| 2024 | 3 | 52,009 | 8.02% |
| 2024 | 4 | 51,700 | 7.97% |
| 2024 | 5 | 54,828 | 8.45% |
| 2024 | 6 | 51,256 | 7.90% |
| 2024 | 7 | 52,940 | 8.16% |
| 2024 | 8 | 52,097 | 8.03% |
| 2024 | 9 | 55,753 | 8.59% |
| 2024 | 10 | 55,077 | 8.49% |
| 2024 | 11 | 41,540 | 6.40% |
| 2024 | 12 | 67,468 | 10.40% |
| 2025 | 1 | 13,809 | 2.13% |
| 2025 | 2 | 2 | 0.00% |

- **FY2024 total: 634,990 lines (97.87%)**

- **FY2025 total: 13,811 lines (2.13%)**

### A3 — Entity × currency

| Company code | Currency | Lines | % of all lines |
|---|---|---|---|
| 1000 | USD | 164,635 | 25.38% |
| 1000 | CHF | 1,107 | 0.17% |
| 1000 | GBP | 806 | 0.12% |
| 1000 | AUD | 789 | 0.12% |
| 1000 | CAD | 764 | 0.12% |
| 1000 | CNY | 729 | 0.11% |
| 1000 | EUR | 607 | 0.09% |
| 1000 | JPY | 578 | 0.09% |
| 2000 | EUR | 155,052 | 23.90% |
| 2000 | CNY | 921 | 0.14% |
| 2000 | AUD | 830 | 0.13% |
| 2000 | JPY | 828 | 0.13% |
| 2000 | CAD | 825 | 0.13% |
| 2000 | GBP | 670 | 0.10% |
| 2000 | CHF | 652 | 0.10% |
| 2000 | USD | 265 | 0.04% |
| 2100 | GBP | 155,337 | 23.94% |
| 2100 | CHF | 854 | 0.13% |
| 2100 | EUR | 747 | 0.12% |
| 2100 | JPY | 693 | 0.11% |
| 2100 | CAD | 676 | 0.10% |
| 2100 | AUD | 638 | 0.10% |
| 2100 | CNY | 626 | 0.10% |
| 2100 | USD | 283 | 0.04% |
| 3000 | SGD | 152,980 | 23.58% |
| 3000 | AUD | 1,284 | 0.20% |
| 3000 | JPY | 999 | 0.15% |
| 3000 | EUR | 805 | 0.12% |
| 3000 | CNY | 685 | 0.11% |
| 3000 | CHF | 676 | 0.10% |
| 3000 | CAD | 646 | 0.10% |
| 3000 | GBP | 571 | 0.09% |
| 3000 | USD | 243 | 0.04% |

Entity totals:

| Company code | Lines | % of all lines |
|---|---|---|
| 1000 | 170,015 | 26.20% |
| 2000 | 160,043 | 24.67% |
| 2100 | 159,854 | 24.64% |
| 3000 | 158,889 | 24.49% |

### A4 — Document types

| Doc type | Lines | % |
|---|---|---|
| DR | 226,343 | 34.89% |
| KR | 192,093 | 29.61% |
| SA | 133,981 | 20.65% |
| HR | 64,357 | 9.92% |
| AA | 30,613 | 4.72% |
| IC | 860 | 0.13% |
| CL | 176 | 0.03% |
| WE | 110 | 0.02% |
| KZ | 100 | 0.02% |
| OPENING_BALANCE | 68 | 0.01% |
| WL | 52 | 0.01% |
| DZ | 48 | 0.01% |

### A5 — Business process / ledger / source / account class


**business_process**

| business_process | Lines | % |
|---|---|---|
| O2C | 226,443 | 34.90% |
| P2P | 192,303 | 29.64% |
| R2R | 135,085 | 20.82% |
| H2R | 64,357 | 9.92% |
| A2R | 30,613 | 4.72% |

**ledger**

| ledger | Lines | % |
|---|---|---|
| 0L | 648,801 | 100.00% |

**source**

| source | Lines | % |
|---|---|---|
| RV | 83,653 | 12.89% |
| AB | 64,034 | 9.87% |
| KR | 61,469 | 9.47% |
| DR | 51,778 | 7.98% |
| SA | 47,421 | 7.31% |
| DZ | 42,012 | 6.48% |
| KZ | 35,396 | 5.46% |
| WE | 31,545 | 4.86% |
| RE | 25,050 | 3.86% |
| DG | 20,503 | 3.16% |
| KG | 17,892 | 2.76% |
| WA | 14,898 | 2.30% |
| Z001 | 14,626 | 2.25% |
| WL | 12,429 | 1.92% |
| ZP | 9,925 | 1.53% |

**source_system**

| source_system | Lines | % |
|---|---|---|
| SAP-FI/AR | 57,418 | 8.85% |
| SAP-FI/AP | 54,670 | 8.43% |
| SAP-FI/GL | 40,347 | 6.22% |
| Interface/EDI | 39,906 | 6.15% |
| External/SubL | 31,111 | 4.80% |
| SAP-SD/ORD | 29,237 | 4.51% |
| SAP-SD/IV | 27,256 | 4.20% |
| SAP-SD/DEL | 26,900 | 4.15% |
| Interface/Lockbox | 26,775 | 4.13% |
| manual | 26,272 | 4.05% |
| SAP-FI/AA | 25,330 | 3.90% |
| SAP-MM/IM | 22,896 | 3.53% |
| SAP-MM/IV | 22,870 | 3.52% |
| SAP-MM/PO | 22,601 | 3.48% |
| manual/reversal | 16,166 | 2.49% |

**account_class**

| account_class | Lines | % |
|---|---|---|
| X.B | 86,391 | 13.32% |
| A.F | 74,442 | 11.47% |
| R.A | 72,521 | 11.18% |
| L.B | 45,071 | 6.95% |
| X.A | 38,402 | 5.92% |
| R.B | 34,156 | 5.26% |
| A.B | 27,284 | 4.21% |
| E.A | 23,928 | 3.69% |
| L.A | 23,916 | 3.69% |
| A.A | 23,436 | 3.61% |
| E.B | 22,655 | 3.49% |
| E.C | 19,857 | 3.06% |
| X.D | 19,139 | 2.95% |
| A.C | 18,684 | 2.88% |
| A.X | 18,033 | 2.78% |

**financial_statement_category**

| financial_statement_category | Lines | % |
|---|---|---|
| asset | 167,627 | 25.84% |
| cogs | 144,189 | 22.22% |
| liability | 117,677 | 18.14% |
| revenue | 106,679 | 16.44% |
| equity | 69,356 | 10.69% |
| operating_expense | 16,038 | 2.47% |
| suspense | 15,892 | 2.45% |
| other_income_expense | 9,268 | 1.43% |
| tax | 2,075 | 0.32% |

### A6 — Flags

| Flag | Lines | % of lines |
|---|---|---|
| `is_manual` = true | 157,310 | 24.25% |
| `is_post_close` = true | 5,114 | 0.79% |
| `is_fraud` = true | 12,605 | 1.94% |
| `is_anomaly` = true | 25,994 | 4.01% |
| manual AND post-close | 832 | 0.13% |
| fraud AND anomaly | 851 | 0.13% |
| fraud OR anomaly (total flagged) | 37,748 | 5.82% |

### A7 — Null profile, all 49 columns

| Column | Null % | Distinct | Verdict |
|---|---|---|---|
| `approver` | 100.00% | 0 | DEAD |
| `auxiliary_account_label` | 100.00% | 0 | DEAD |
| `auxiliary_account_number` | 100.00% | 0 | DEAD |
| `lettrage` | 100.00% | 0 | DEAD |
| `lettrage_date` | 100.00% | 0 | DEAD |
| `tax_code` | 100.00% | 0 | DEAD |
| `predecessor_line_id` | 99.98% | 138 | DEAD |
| `trading_partner` | 99.97% | 74 | DEAD |
| `assignment` | 99.87% | 233 | unusable |
| `value_date` | 98.28% | 249 | unusable |
| `fraud_type` | 98.06% | 20 | unusable |
| `transaction_amount` | 96.84% | 13,373 | unusable |
| `anomaly_type` | 95.99% | 57 | unusable |
| `cost_center` | 68.60% | 85 | sparse |
| `business_unit` | 5.01% | 11 | ok |
| `profit_center` | 4.94% | 48 | ok |
| `line_text` | 4.92% | 3,120 | ok |
| `source_system` | 1.33% | 27 | ok |
| `account_class` | 0.05% | 26 | ok |
| `account_class_name` | 0.05% | 26 | ok |
| `account_description` | 0.05% | 501 | ok |
| `account_sub_class` | 0.05% | 43 | ok |
| `account_sub_class_name` | 0.05% | 43 | ok |
| `reference` | 0.04% | 27,531 | ok |
| `business_process` | 0.00% | 5 | ok |
| `company_code` | 0.00% | 4 | ok |
| `created_by` | 0.00% | 335 | ok |
| `credit_amount` | 0.00% | 267,890 | ok |
| `currency` | 0.00% | 9 | ok |
| `debit_amount` | 0.00% | 291,693 | ok |
| `document_date` | 0.00% | 341 | ok |
| `document_id` | 0.00% | 174,944 | ok |
| `document_type` | 0.00% | 12 | ok |
| `exchange_rate` | 0.00% | 8 | ok |
| `financial_statement_category` | 0.00% | 9 | ok |
| `fiscal_period` | 0.00% | 12 | ok |
| `fiscal_year` | 0.00% | 2 | ok |
| `gl_account` | 0.00% | 509 | ok |
| `header_text` | 0.00% | 39,874 | ok |
| `is_anomaly` | 0.00% | 2 | ok |
| `is_fraud` | 0.00% | 2 | ok |
| `is_manual` | 0.00% | 2 | ok |
| `is_post_close` | 0.00% | 2 | ok |
| `ledger` | 0.00% | 1 | ok |
| `line_number` | 0.00% | 212 | ok |
| `local_amount` | 0.00% | 486,958 | ok |
| `posting_date` | 0.00% | 380 | ok |
| `source` | 0.00% | 526 | ok |
| `transaction_id` | 0.00% | 648,801 | ok |

### A8 — FX hypothesis match rates

| Hypothesis | All 648,801 lines | FX rows only (21,377) |
|---|---|---|
| `local = debit − credit` | 79.67% | 78.24% |
| `local = (debit − credit) × rate` | 77.09% | 0.01% |
| `local = (debit − credit) ÷ rate` | 77.09% | 0.00% |
| `local = −(debit − credit)` (sign flip) | 8.68% | 9.95% |
| *neither, any form* | 11.65% |  |

### A9 — Integrity

| Check | Count | Share |
|---|---|---|
| Documents balancing on debit vs credit (±0.01) | 174,923 | 99.988% |
| Documents NOT balancing | 21 | 0.012% |
| Documents where sum(local_amount) = 0 | 173,723 | 99.302% |
| Lines with both debit and credit populated | 0 | 0.00% |
| Lines with neither populated | 0 | 0.00% |

### A10 — Exchange rates present in the JE table

| Currency | Lines | exchange_rate |
|---|---|---|
| AUD | 3,541 | 0.66 |
| CAD | 2,911 | 0.74 |
| CHF | 3,289 | 1.12 |
| CNY | 2,961 | 0.14 |
| EUR | 154,499 | 1.0 |
| EUR | 2,712 | 1.09 |
| GBP | 154,519 | 1.0 |
| GBP | 2,865 | 1.27 |
| JPY | 3,098 | 0.0068 |
| SGD | 152,980 | 1.0 |
| USD | 165,426 | 1.0 |

### A11 — How to reproduce any of this

```bash
.venv/bin/python -c "
import duckdb
c = duckdb.connect()
c.sql(\"create view je as select * from read_csv_auto('data/raw/journal_entries.csv')\")
print(c.sql('select company_code, currency, count(*) n from je group by 1,2 order by 1,3 desc').df())
"
```

Every table above came from a single `group by` of that shape. If a number here ever disagrees with
the tool, the tool is authoritative for the demo — but find out why before you go on stage.

