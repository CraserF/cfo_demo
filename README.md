# fincon

A CFO consolidation dashboard built by an agent against a SAP-shaped ledger it had never
seen: 648,801 journal lines, four legal entities, three functional currencies.

It found that the group's own consolidation **adds four currencies together without
translating them** and **eliminates nothing** — a 609,304,768 USD overstatement from FX
alone, before eliminations. Then it found 319.7m parked in suspense and 371.2m of duplicate
postings, without ever seeing an answer key.

Every number on the screen is one click from the SQL that produced it.

---

## Run it

```bash
make setup      # venv, pip, npm, vendored fonts. Once.
make ingest     # seal the labels, build the warehouse. ~9s.
make verify     # 12 integrity checks
make cube       # export app/src/data/cube.json
make dev        # start the dashboard — it prints the URL
```

`make dev` picks its own port. If one is busy it moves to the next and tells you which.

Already set up? `make cube && make dev` is the whole loop.

## The five commands that matter

| Command | Does |
|---|---|
| `make dev` | Dashboard with hot reload. Prints its URL |
| `make cube` | Re-export the data the dashboard reads. Run after changing any SQL |
| `make verify` | The 12 checks, including the three that prove the seal |
| `make test` | Every test module |
| `make dashboard` | Static bundle in `out/static/app/`, opens from `file://` |
| `make single` | **One HTML file you can email** — `out/fincon-dashboard.html`, 1.2 MB |

`make help` lists all of them.

## What you'll see

One page, three acts:

1. **The consolidation error** — the headline, the 609m, a chart of the ten largest
   translation variances, and the full 18-category table.
2. **What else it found** — eight controls over the journal, ranked by the money they
   touch. Each expands to the offending records and the SQL behind them.
3. **How we know** — twelve verification checks. Three of them prove the model never saw
   the answer key.

## The sealed labels

The dataset ships with fraud and anomaly labels. They were **removed before the warehouse
existed** and quarantined in `data/sealed/`, along with the dataset's own copy of them.

Nothing in the ledger says an entry is suspicious. `fincon/db.py` refuses any query naming
the quarantine and logs the attempt; verification check S3 reads that log back on screen.
Every finding came from accounting logic alone — which is what makes it meaningful to open
the envelope afterwards and score it.

**Do not read anything under `data/sealed/`.** The only permitted access is
`cli validate --attach-labels`, run deliberately, and only after `cli freeze` has committed
the exception set. It has never been run against the real labels — the scorer is tested
against a synthetic fixture instead.

## Restore points

Three tags. Any of them can be checked out if something breaks.

| Tag | State |
|---|---|
| `demo-start` | Tool works, dashboard empty, B1–B5 all EMPTY |
| `act1-complete` | The consolidation error on screen |
| `act2-complete` | Full dashboard — both acts and verification |

```bash
git checkout act2-complete -- app/src fincon && make cube   # 5-second recovery
```

If no server will start at all, `make single` produces
`out/fincon-dashboard.html` — one file, fonts and all, no network. Open it or send it.

## Where things are

```
fincon/        db.py logging.py config.py ingest.py verify.py cube.py findings.py cli.py
docs/          STATUS.md first, then FINDINGS.md, BUILD_SPEC.md
data/          raw/ (read-only)  warehouse.duckdb  sealed/ (off limits)
app/src/       React. Reads cube.json. Computes nothing.
out/           logs/ exceptions/ verification.ndjson  (all generated)
```

## Reading order

| Read | For |
|---|---|
| **[docs/STATUS.md](docs/STATUS.md)** | **Start here.** What is built, what is not, how to test each part |
| [docs/FINDINGS.md](docs/FINDINGS.md) | Every verified number. Never re-derive these |
| [docs/BUILD_SPEC.md](docs/BUILD_SPEC.md) | How the system is put together |
| [AGENTS.md](AGENTS.md) | The rules, including the simplicity budget |
| [docs/RUNBOOK.md](docs/RUNBOOK.md) | Every command with its expected output |
| [docs/INDEX.md](docs/INDEX.md) | Router to everything else |

## Rules that are not negotiable

1. **No number is computed anywhere but DuckDB.** Not in Python, not in TypeScript, not in
   prose. If arithmetic is needed, it goes in a query.
2. **Statements never come from the journal.** Its category signs are incoherent per entity.
   Use `stmt_line`. See FINDINGS F1.
3. **Nothing reads `data/sealed/`** except `fincon/validate.py`.
4. **Every threshold lives in `fincon/config.py`** with the distribution that set it.
5. **A control returning zero rows is a bug** until proven otherwise.
