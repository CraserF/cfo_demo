# STATUS.md — what is built, what is not, how to test it

Updated 2026-08-25 after Act 2. **Read this first.** Everything below was verified by
running it. Regenerate the evidence with the commands in section 5.

---

## 1. The short version

| | |
|---|---|
| **Working** | The whole demo path. Warehouse, seal, verification, query logging, and both acts of the dashboard rendering real numbers. |
| **Built, not on screen** | Nothing. Every cube block renders. |
| **Not built** | Nothing the demo needs. |
| **Biggest risk** | `cli validate` has never been run against the real labels — by design. It is tested against a synthetic fixture, so the mechanism works, but the actual scores are unknown until the day. |

---

## 2. What a viewer sees

`make dev`, open the printed URL. Four things top to bottom.

**Masthead** — title, fiscal scope, translation basis, anchors.

**Act 1 — the consolidation error.**
- *216 line items were consolidated by adding 4 currencies together untranslated, and
  eliminating nothing.*
- **609,304,768 USD** overstatement from FX alone · **0** eliminated · **158 of 158** pairs matched.
- Diverging bar chart, ten largest translation variances.
- The 18-category table: as filed, translated, variance. `Show workings` → the SQL.

**Act 2 — what else it found.** Seven controls, high severity first, then by value at risk:

| Severity | Finding | Rows | Value at risk (USD) |
|---|---|---:|---:|
| high | Large entries typed in by hand | 339 | 9,337,436,305 |
| high | The same amount posted twice | 539 | 371,228,241 |
| high | Money parked in suspense at year end | 20 | 319,674,431 |
| high | Journal entries that do not balance | 21 | 467,305 |
| medium | Value concentrated in the last days of the period | 3 | 4,848,641,541 |
| medium | Entries booked after the period was closed | 24 | 399,182,488 |
| medium | Suspiciously round amounts | 743 | 296,966,000 |

Each row expands to its records and its SQL.

**Act 3 — verification.** Twelve checks:

```
PASS  D1 D2        warehouse exists, 174,923 of 174,944 documents balance
INFO  D3 D4        FX hypothesis match rates, column census
PASS  S1 S2 S3     no label columns, quarantine sealed and hashed, never opened
PASS  B1 B2 B3 B4  9 cube blocks, 7 controls, 5 panels, exceptions written
EMPTY B5           not frozen — correct, freezing happens on the day
```

---

## 3. Every piece, and its state

### Backend — 2,914 lines

| Piece | State | Detail |
|---|---|---|
| `data/warehouse.duckdb` | working | `je_raw` 648,801 · `stmt_line` 1,392 · `cons_shipped` 864 |
| The seal | working | Labels dropped at ingest, quarantine hashed, S3 reads the access log on screen |
| `db.py` | working | Every query logged with caller, duration, rows, SQL, `trace_id`. Read-only by default |
| `ingest.py` | working | Full ingest 8.5s |
| `verify.py` | working | 12 checks. B1–B4 pass, B5 correctly empty |
| `cube.py` | working | 9 blocks, 92 KB, receipts resolved from the query log |
| `findings.py` | working | Seven controls, one SQL each |
| `config.py` | working | Every threshold with the distribution that set it |
| `findings.py` | working | Seven controls, one SQL each, plus a keys query so all seven can be scored |
| `validate.py` | working | Scores the frozen set against the sealed labels. Tested on a synthetic fixture only |

### Cube — 9 blocks

| Block | Rows | State |
|---|---:|---|
| `meta`, `headline`, `consolidation`, `findings`, `verification`, `receipts` | — | on screen |
| `bridge`, `balance_sheet`, `income_statement` | 4 / 16 / 13 | on screen |

### Frontend — 1,097 lines, 5 components

All seven render: `Masthead`, `Consolidation`, `Bridge`, `Statements`, `Findings`,
`VerificationBlock`, `ShowWorkings`. No dead files.

Dependencies: **`react`, `react-dom`, `echarts`** (plus Tailwind and Vite at build time).
Base UI, TanStack Table and `motion` are gone — a native `<dialog>`, `<details>` and one CSS
keyframe replaced all three.

---

## 4. Restore points

Three tags. Any can be checked out if something breaks.

| Tag | Commit | State |
|---|---|---|
| `demo-start` | `c3c55a6` | Tool works, dashboard empty, B1–B5 all EMPTY |
| `act1-complete` | `d8ea3ce` | The consolidation error on screen |
| `act2-complete` | HEAD | Full dashboard |

**Recovery, five seconds, from anywhere:**

```bash
git checkout act2-complete -- app/src fincon && make cube
```

**If the dev server will not start at all**, there is a second escape hatch that needs no
server:

```bash
make dashboard          # folder bundle — open out/static/app/index.html
make single             # ONE file — out/fincon-dashboard.html, 1.2 MB, emailable
```

`make single` inlines the script, the stylesheet and all six fonts as data: URIs. The
markup ends up with zero external references — verified on every build, which fails loudly
if one survives. It opens from a Downloads folder or an email attachment, offline, on a
machine with no Python.

### The before/after decision

Act 1 and 2 are both built, so the room cannot watch them appear. Two options:

- **Run from `demo-start`** and build live. The room watches it happen, `B1`–`B5` flip from
  EMPTY to PASS in front of them, and `act2-complete` is the escape hatch.
- **Run from `act2-complete`** and spend the window on questions. Lower risk, less theatre.

**Recommended: start from `demo-start`, with the recovery command on a card.**

---

## 5. How to test it

| Question | Command | Expect |
|---|---|---|
| Does it work? | `make test` | 4 modules pass |
| Are the numbers real? | `.venv/bin/python -m tests.test_reporting` | FX error 609,304,768 |
| Is the seal real? | `make verify` | S1 S2 S3 pass |
| Can the seal go red? | Name a label column in a query in `fincon/verify.py`, re-run | `SealViolation`, logged to `out/logs/run.ndjson` |
| Does a number trace to SQL? | `.venv/bin/python -m fincon.cli logs by-trace <id>` | Query, duration, rows, caller |
| Does the page render? | `make dev` | Masthead, Act 1, Act 2, Act 3 |
| Does it work offline? | `make single`, open `out/fincon-dashboard.html`, wifi off | Identical page |
| Is it really self-contained? | `make single` | Fails loudly if any external reference survives |
| Is the cube honest? | `make cube` | Under 2 MB; fails loudly if a label column appears as a key |

**The one test nobody has run: open the page and look at it.** Everything else is a proxy.

---

## 6. What is left

Nothing the demo requires.

| Item | Est. | Why |
|---|---|---|
| An eighth control on inconsistent account descriptions | 15 min | Seven GL accounts carry more than one description; `199999` has at least six. A real finding, not built |
| Run `cli freeze` on the day | 1 min | Populates B5 and timestamps the exception set before the labels open |

---

## 7. Known problems

1. **`cli validate` has never run against the real labels.** Deliberate — running it would
   make the seal a story rather than a fact. `tests/test_validate.py` proves the scorer works
   using a synthetic fixture. The real scores are unknown until someone opens the envelope.
2. **Four of the seven controls aggregate**, so their line-level keys come from a second
   query rather than the displayed rows. That is stated in the scorecard, not hidden.
3. **Bundle is 736 KB**, essentially all ECharts core. Only matters for the emailed file,
   which is 1.1 MB total.
