# BUILD_SPEC.md — build the consolidation dashboard

**Normative.** Read `docs/FINDINGS.md` first — every number you need is there and none of it
may be re-derived. Then read `AGENTS.md`, especially the Simplicity budget.

MUST / MUST NOT / SHOULD / MAY are RFC 2119.

This replaces an earlier 965-line version that put the analysis in the build. The analysis is
now done and committed. **This file describes assembly.**

---

## 1. What the demo proves

A group CFO's consolidation is wrong in two ways their own system will never tell them:

1. It **adds four currencies together without translating them** — SGD plus EUR plus GBP
   plus USD, labelled USD.
2. It **eliminates nothing** — 216 line items, every `elimination_adjustments` is zero,
   while 158 matched intercompany pairs sit in their own ledger.

The FX error alone is **609,304,768 USD** (FINDINGS F2). The dashboard shows the shipped
consolidation, the corrected one, and the bridge between them — the work a BI team quotes
six weeks for.

Then, as the supporting act: the same tool ran seven controls over 648,801 journal lines and
found 319.7m sitting in suspense, 371.2m of duplicate postings, and 21 documents that do not
balance (FINDINGS F3). Broken controls are a **feature of the story** — they are what the
CFO can act on.

Every figure is one click from the SQL that produced it.

## 2. Preconditions

Already true on `main`. Verify, do not rebuild.

```
make lint && make test                    # clean, all modules pass
.venv/bin/python -m fincon.cli verify     # 12 checks, D1-D4 / S1-S3 pass
```

The warehouse holds three tables, loaded by `make ingest` (8.5 seconds):

| Table | Rows | Use |
|---|---|---|
| `je_raw` | 648,801 | Controls and drill-down receipts **only** — never statements (F1) |
| `stmt_line` | 1,392 | Balance sheet and income statement, 4 entities x 12 periods, local currency, with `section` / `sort_order` / `indent_level` / `is_total` / `amount_prior` |
| `cons_shipped` | 864 | The shipped group consolidation, 216 line items x 4 entities |

## 3. Stack — four npm packages

`react`, `react-dom`, `vite`, `echarts`. Python adds `pyyaml`.

**MUST NOT** add a dependency without asking. Tailwind, Base UI, TanStack Table and motion
were removed deliberately: a `<dialog>` is a dialog, and `theme.css` is already plain CSS.

Fonts are vendored in `app/public/fonts/`. **No external request may appear in the Network
panel.** The demo runs with wifi off and that will be demonstrated.

## 4. Architecture — SQL is data, not code

Each figure is a `.sql` file with YAML frontmatter. Python runs packs; the frontend renders
blocks. **Adding a panel is one file and zero frontend code** — which is what makes the live
question in section 6 possible.

```
fincon/    db.py  pack.py  cube.py  verify.py  ingest.py  cli.py     ~800 lines
packs/     thresholds.yml
           consolidation/*.sql      the hero: shipped, corrected, bridge
           statements/*.sql         balance sheet, income statement
           controls/*.sql           7 files, thresholds already set in FINDINGS F3
app/src/   render/                  Section Kpi Statement Bridge Finding Workings
           data/cube.json           generated, gitignored
```

Frontmatter carries `id`, `title`, `kind`, `explanation`, `severity`, `caveats`. The runner
executes the SQL through `fincon/db.py`, attaches the `trace_id`, and writes the cube.

**Rules.** The frontend **MUST NOT** sum, divide or derive a percentage — it formats and
lays out, nothing more. Every cube figure **MUST** carry a resolvable `trace_id`. The cube
**MUST** stay under 2 MB and `export-cube` **MUST** fail loudly above it. No key in the cube
may match `config.LABEL_COLUMNS`; assert it.

## 5. The page — one route, three acts

Anchors, not routes. Max width 1180px. Tokens from `app/src/styles/theme.css`, unchanged.

**Act 1 — The consolidation.** The hero.
- Headline: the group position, and the size of the correction.
- Side by side: **as shipped** vs **as corrected**. Same line items, two columns, variance.
- The **bridge**: entity, entity, entity, entity, then **FX translation** and
  **eliminations** as their own labelled bars, then group total. Those two bars are the
  point of the chart — if they are not visually distinct, it has failed.
- The statements themselves, rendered from `stmt_line` with its own sections, subtotals,
  indents and prior-period column. This is where the page earns "looks like an annual
  report" — the presentation metadata is in the data, so use it.

**Act 2 — What needs your attention.** The seven findings from FINDINGS F3, ranked by value
at risk, severity first. Plain-English titles — never `C04`. Each row states its denominator
(`21 of 174,944`), carries a severity chip **and** a text label, and expands to a sample
table, its caveats and its SQL. Sample is top 50; full set stays in `out/exceptions/`.

`value_at_risk` is the money the population touches. The UI **MUST NOT** call it a loss.

**Act 3 — How we know.** The 12 verification checks grouped Data / Seal / Built, each
expanding to its evidence. Then a collapsed Method and limits block: translation basis, the
thresholds with what the distribution showed, and the cannot-answer list from FINDINGS F5
verbatim. A check **MUST** be able to render red; no code path suppresses a failure.

## 6. What happens live

Nothing is built from scratch on stage. The harness, warehouse, renderer and design system
are pre-built — nobody counts installing Excel as part of building the model.

The live window authors **the consolidation logic itself**, and then answers questions from
the room: one `.sql` pack per question, `make dev` regenerates the cube on save, HMR updates
the page. No command typed, no page refresh. If a question fails, move to the next one —
packs are independent by construction.

## 7. Build order

Each step ends with something on screen and **a commit**. Do not proceed past a step you
have not looked at in a browser.

1. `packs/consolidation/shipped.sql` + the runner + `Workings` dialog. One number on screen
   with its SQL behind it. **This is a demo-able slice on its own.**
2. `corrected.sql` and the shipped-vs-corrected comparison. The 609m appears.
3. The bridge chart, with FX and eliminations as their own bars.
4. The statements from `stmt_line`.
5. The seven control packs. Thresholds are in FINDINGS F3 — **do not re-derive them.**
6. Act 2, the ranked findings list.
7. Act 3, verification and limits.
8. `make dashboard`, opened from `file://` with wifi off.

## 8. Definition of done

- [ ] `make lint`, `make test`, `make verify` all clean.
- [ ] No `duckdb.connect(` outside `fincon/db.py`. No threshold literal outside `thresholds.yml`.
- [ ] No arithmetic on a displayed figure in TypeScript.
- [ ] Every cube figure resolves via `cli logs by-trace <id>`. Cube under 2 MB.
- [ ] No statement figure derived from `je_raw` (F1).
- [ ] Every consolidated figure states the rate basis; every view states its fiscal scope.
- [ ] Screenshots at 1440x900 and 1280x800. Top of page reads in 30 seconds.
- [ ] Green appears at most twice. Every RAG dot has a text label.
- [ ] `grep -rn "shadow-\|gradient" app/src/` returns nothing. Network panel shows zero
      external requests.
- [ ] A deliberately broken check renders red — break one, screenshot, revert. **A check
      that has only ever been seen green has not been tested.**
