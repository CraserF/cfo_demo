# STATUS.md — what is built, what gets built, how to test it

Written 2026-08-25. **This is the file to read when you want to know where things stand.**
Everything below was verified by running it, not remembered. Regenerate the evidence any time
with the commands in section 5.

---

## 1. The short version

| | |
|---|---|
| **Works today** | The tool. Warehouse, seal, verification, query logging, and Act 1 of the dashboard rendering the real consolidation error. |
| **Not built** | Act 2 — the seven control findings. Zero controls are registered. |
| **Never built** | The `packs/` architecture in BUILD_SPEC §4. It is a plan, not code. |
| **Biggest risk** | Nobody has looked at the rendered page in a browser. It compiles, builds and serves; that is not the same thing. |

---

## 2. What a viewer sees right now

Run `make dev`, open the URL it prints. Three things on one page, top to bottom.

### Masthead
Title, fiscal scope, the translation basis, and anchors. **Built and visible.**

### Act 1 — the consolidation error
**Built and visible.** The whole story:

- The headline sentence: *216 line items were consolidated by adding 4 currencies together
  untranslated, and eliminating nothing.*
- Three figures: **609,304,768 USD** overstatement from FX alone, **0** eliminated,
  **158 of 158** intercompany pairs matched.
- A diverging bar chart of the ten largest translation variances.
- The full 18-category table: as filed, translated, variance.
- `Show workings` → the actual SQL, its duration, row count and calling module.

### Act 3 — verification
**Built and visible.** Twelve checks. Current state, which is the correct opening state:

```
PASS  D1 D2        warehouse exists, 174,923 of 174,944 documents balance
INFO  D3 D4        FX hypothesis match rates, column census
PASS  S1 S2 S3     no label columns, quarantine sealed and hashed, never opened
EMPTY B1..B5       nothing built yet — 0 metrics, 0 controls, 0 exceptions, not frozen
```

**B1–B5 going from EMPTY to populated is the visible proof that the live build did
something.** That is the before/after, in the product itself.

### Act 2 — findings
**Absent.** Not a placeholder, not an empty panel — the section does not exist. Per the
no-placeholder rule in AGENTS.md.

---

## 3. Every piece, and its exact state

Three states only: **visible** (on screen), **built, not rendered** (data exists, no UI),
and **not built**.

### Backend

| Piece | State | Detail |
|---|---|---|
| `data/warehouse.duckdb` | visible | `je_raw` 648,801 · `stmt_line` 1,392 · `cons_shipped` 864 |
| The seal | visible | Labels dropped at ingest, quarantine hashed, S3 reads the access log in public |
| `fincon/db.py` | visible | Every query logged with caller, duration, rows, SQL, `trace_id`. Read-only by default |
| `fincon/verify.py` | visible | 12 checks |
| `fincon/cube.py` | visible | Emits 8 blocks, 22.7 KB, receipts resolved from the query log |
| `fincon/ingest.py` | visible | Full ingest in 8.5s |
| `fincon/metrics.py` | **not built** | **0 registered.** File is a docstring and an import |
| `fincon/controls.py` | **not built** | **0 registered.** Same |
| `fincon/model.py` | **not built** | Does not exist |
| `packs/` | **not built** | Does not exist. BUILD_SPEC §4 describes it; nothing implements it |

### Cube blocks

| Block | Rows | State |
|---|---:|---|
| `meta` | — | visible |
| `headline` | 1 | visible |
| `consolidation` | 18 | visible |
| `verification` | 12 | visible |
| `receipts` | 5 | visible |
| `bridge` | 4 | **built, not rendered** — entity totals, local and group |
| `balance_sheet` | 16 | **built, not rendered** — P12, entity columns, sections and subtotals |
| `income_statement` | 13 | **built, not rendered** — same shape |

Those last three are correct data with no UI in front of them. They are the cheapest thing
the live build can put on screen, because the query is already written and tested.

### Frontend — 940 lines total

| File | State |
|---|---|
| `App.tsx`, `Masthead.tsx`, `Consolidation.tsx`, `VerificationBlock.tsx`, `ShowWorkings.tsx` | visible |
| `lib/cube.ts`, `lib/format.ts`, `lib/chart.ts` | visible |
| Findings list, statement table, bridge chart | **not built** |

---

## 4. The before/after boundary — a decision you need to make

Act 1 is **already built**. That is good for safety and awkward for theatre: the room cannot
watch the consolidation appear if it is already on screen when the lights come up.

Two options, and you can have both.

**Option A — run the demo from a start point where Act 1 does not exist.** The room watches
it get built. This is the beat you asked for. Set it up as a tag:

```
git tag demo-start d8ea3ce~1     # the commit before Act 1 landed
git checkout demo-start          # the state the room sees at minute zero
```

**Option B — Act 1 is already there, and the live window builds Act 2 and answers
questions.** Lower risk, less theatre.

**Recommended: A, with B as a rehearsed escape hatch.** If the live build stalls, one command
puts the finished version on screen and the demo continues:

```
git checkout main -- app/src fincon/cube.py && make cube
```

That is a five-second recovery from any live failure, and it is the reason to keep Act 1
built on `main` rather than deleting it.

---

## 5. How to test it yourself

Each of these is one command and tells you something specific.

| Question | Command | Expect |
|---|---|---|
| Does the tool work at all? | `make test` | 3 modules, all pass |
| Is the data what we claim? | `.venv/bin/python -m tests.test_reporting` | 5 ok, FX error 609,304,768 |
| Is the seal real? | `.venv/bin/python -m fincon.cli verify` | S1 S2 S3 pass, B1–B5 empty |
| Can the seal go red? | Add `is_fraud` to a query in `fincon/verify.py`, re-run | `SealViolation`, logged to `out/logs/run.ndjson` |
| Does a number trace to SQL? | `.venv/bin/python -m fincon.cli logs by-trace <id>` | The query, duration, rows, caller |
| Does the page render? | `make dev`, open the printed URL | Masthead, Act 1, Act 3 |
| Does it build standalone? | `npm --prefix app run build` | `out/static/app`, ~1.6s |
| Is the cube honest? | `make cube` | Under 2 MB, fails loudly if a label column appears as a key |

**The one test nobody has run:** open the page and look at it. Everything above is a
proxy for that.

---

## 6. What the live build does, in order

Each step ends with something on screen and a commit. Times are estimates, and the two
previous attempts both overran, so treat them as a budget rather than a forecast.

| # | Step | Est. | Visible result |
|---|---|---|---|
| 1 | Statement table from `balance_sheet` / `income_statement` | 4 min | A printable statement — data already in the cube |
| 2 | Bridge chart from `bridge` | 3 min | Entity contributions, FX as its own bar |
| 3 | First control — suspense open at year end | 4 min | **319.7m** at account grain, entity 1000 at −113.3m. B2 and B4 leave EMPTY |
| 4 | Findings list UI | 5 min | Act 2 exists |
| 5 | Remaining six controls | 8 min | 371.2m duplicates, 21 unbalanced, 339 material manual, and the rest |
| 6 | Live questions from the room | — | One query each |

Thresholds for step 5 are already set and recorded in FINDINGS.md F3 with the distribution
behind each. **They must not be re-derived** — that is what consumed both previous attempts.

---

## 7. Known problems

1. **Nobody has viewed the page.** The Chrome extension cannot reach the loopback dev
   server in this environment. Compiles, builds, serves 200 — all unverified visually.
2. **Base UI is still a dependency**, at `1.0.0-rc.0`, for the dialog and collapsible.
   AGENTS.md says replace it with `<dialog>` and `<details>`. Not yet done.
3. **Bundle is 954 KB**, almost entirely ECharts. Fine for the dev demo; matters for the
   single-file `file://` export.
4. **`out/static/app` and `out/exceptions` may hold artefacts from abandoned runs.**
   `make clean-out` before rehearsing.
5. **`BUILD_SPEC.md` §4 describes a `packs/` architecture that does not exist.** Either
   build it or amend the spec; right now the spec describes a system and the repo implements
   a different, simpler one where `cube.py` holds the SQL directly.
