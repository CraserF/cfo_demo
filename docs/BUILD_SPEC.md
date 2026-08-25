# BUILD_SPEC.md — how this is built

**Describes the system as it exists**, not a system someone intends to build. An earlier
version specified a `packs/` architecture that was never implemented; the repo does
something simpler and this file now matches it.

Read `docs/STATUS.md` for what is done and what is not. Read `docs/FINDINGS.md` for every
verified number. Read `AGENTS.md` for the rules, especially the Simplicity budget.

MUST / MUST NOT / SHOULD / MAY are RFC 2119.

---

## 1. What the demo proves

A group CFO's consolidation is wrong in two ways their own system will never tell them:

1. It **adds four currencies together without translating them** — SGD plus EUR plus GBP
   plus USD, labelled USD.
2. It **eliminates nothing** — 216 line items, every `elimination_adjustments` zero, while
   158 matched intercompany pairs sit in their own ledger.

The FX error alone is **609,304,768 USD**. Then the same tool, over 648,801 journal lines,
found 319.7m parked in suspense, 371.2m of duplicate postings, and 21 documents that do not
balance — without ever seeing a label.

Every figure is one click from the SQL that produced it.

## 2. The one rule

**Nothing computes a number except DuckDB.** Every figure is produced by SQL, executed
through `fincon/db.py`, logged with a `trace_id`, and reproducible from that `trace_id`
alone. The frontend formats and lays out; it **MUST NOT** sum, divide or derive a
percentage.

## 3. Data flow

```
data/raw/                      the extract, read-only
   |
   |  fincon/ingest.py          labels split out and sealed FIRST, then load
   v
data/warehouse.duckdb
   |    je_raw        648,801   controls and drill-down receipts ONLY
   |    stmt_line       1,392   statements — 4 entities x 12 periods, local currency
   |    cons_shipped      864   the shipped group consolidation, 216 items x 4 entities
   |
   |  fincon/cube.py            consolidation, bridge, statements, headline
   |  fincon/findings.py        the eight controls
   v
app/src/data/cube.json          one static file, 92 KB, every figure with its trace_id
   |
   v
app/src/                        React. Reads the cube. Computes nothing.
```

There is **no API**, no server-side rendering and no Python process behind the browser.

**Statements MUST NOT be derived from `je_raw`.** Its category signs are incoherent per
entity — assets net negative for two of four. See FINDINGS F1.

## 4. Where the SQL lives

Directly in two modules. This is the whole architecture.

| File | Holds |
|---|---|
| `fincon/cube.py` | The consolidation, bridge, statement and headline queries, plus the cube writer |
| `fincon/findings.py` | `CONTROLS`, a list of eight dicts — id, title, severity, plain-English explanation, and one SQL statement each |
| `fincon/config.py` | Every threshold, with the distribution that set it in a comment beside it |
| `fincon/validate.py` | The only module allowed to read `data/sealed/`. Scores the frozen set. Nothing else may import it |

Adding a finding is **one entry in `CONTROLS`**. Nothing registers, nothing is decorated,
no dispatch layer. Adding a figure is one function in `cube.py` returning `_block(...)`.

**MUST NOT** hardcode a threshold outside `config.py`. **MUST NOT** open a DuckDB connection
outside `fincon/db.py`.

## 5. The cube contract

- Every figure the page shows **MUST** already be in the cube.
- Every block **MUST** carry the `trace_id` that produced it. `receipts` resolves those out
  of `out/logs/queries.ndjson`, so "show workings" is the same lookup `cli logs by-trace`
  performs — the screen and the command line cannot disagree.
- Cube **MUST** stay under 2 MB. `export-cube` fails loudly above it. Currently 92 KB.
- No label column may appear **as a key**. Asserted on every export. (Checking the
  serialised text instead gives a false positive: verification check S1 quotes those names
  in order to state they are absent.)
- Controls inline their top 50 rows; full sets go to `out/exceptions/<id>.json`.

## 6. The page — one route, three acts

Anchors, not routes. Max width 1180px. Tokens from `theme.css`, unchanged.

**Act 1 — the consolidation error.** Headline sentence, three figures, a diverging bar chart
of the ten largest translation variances, and the 18-category as-filed / translated /
variance table.

**Act 2 — what else it found.** Eight findings, high severity first then by value at risk.
Plain-English titles, never an id. Each expands to a sample table and its SQL. A control that
finds nothing **MUST** say so explicitly — never a zero, never a blank panel.

`value_at_risk` is the money the population touches. The UI **MUST NOT** call it a loss.

**Act 3 — how we know.** Twelve checks, grouped Data / Seal / Built. A check **MUST** be able
to render red; no code path suppresses a failure.

## 7. Stack

`react`, `react-dom`, `vite`, `echarts`, `tailwindcss`. Nothing else without asking.
Base UI, TanStack Table and `motion` were removed: a native `<dialog>`, `<details>` and one
CSS keyframe do the same work with no dependency.
Fonts vendored — **no external request may appear in the Network panel.**

Vite **MUST NOT** pin a port. `strictPort` turns "port busy" into a crash, which is the one
failure that must never happen live.

## 8. The reveal

`cli freeze` writes every exception with its line-level keys and commits them. Only then may
`cli validate --attach-labels <path>` open the quarantine and score. Freezing first is what
makes the score mean anything — a number computed against a set that could still change
proves nothing. The scorer reads the keys back out of the committed file, so what gets scored
is provably the frozen set and not something recomputed on the spot.

Report lift, not precision alone: 1.94% of lines carry `is_fraud`, so a control flagging 5%
of the ledger at random looks roughly 2% "precise".

## 9. Definition of done

- [ ] `make lint`, `make test`, `make verify` clean.
- [ ] No `duckdb.connect(` outside `fincon/db.py`. No threshold outside `config.py`.
- [ ] No arithmetic on a displayed figure in TypeScript.
- [ ] Every cube figure resolves via `cli logs by-trace <id>`. Cube under 2 MB.
- [ ] No statement figure derived from `je_raw`.
- [ ] Every consolidated figure states the rate basis; every query states its fiscal scope.
- [ ] Screenshots at 1440x900 and 1280x800. Top of page reads in 30 seconds.
- [ ] Green appears at most twice. Every RAG dot has a text label.
- [ ] `grep -rn "shadow-\|gradient" app/src/` returns nothing. Zero external requests.
- [ ] A deliberately broken check renders red — break one, screenshot, revert.
